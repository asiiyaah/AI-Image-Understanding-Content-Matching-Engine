from types import SimpleNamespace
from uuid import uuid4

from app.models.image import Image
from app.models.post import Post
from app.models.suggestion import Suggestion
from app.services.mismatch_guard import GuardDecision
from scripts.evaluate import evaluate_labeled_posts, summarize_evaluation
from scripts.seed import seeded_post_id


class StubMatcher:
    def __init__(self, results: dict) -> None:
        self.results = results
        self.calls: list[tuple[object, int, bool]] = []

    def match_post(
        self,
        db,
        post: Post,
        limit: int = 20,
        persist_suggestions: bool = True,
    ):
        self.calls.append((post.id, limit, persist_suggestions))
        return self.results[post.id]


def _suggestion(
    post_id,
    image: Image,
    decision: GuardDecision,
    similarity: float,
) -> Suggestion:
    return Suggestion(
        id=uuid4(),
        post_id=post_id,
        image_id=image.id,
        similarity_score=similarity,
        guard_decision=decision.value,
        guard_reason="test decision",
        review_status="pending",
    )


def test_evaluation_counts_guarded_and_vector_top1_results() -> None:
    examples = [
        {"key": "fox", "correct_image": "fox.jpg"},
        {"key": "wolf", "correct_image": "wolf.jpg"},
        {"key": "dog", "correct_image": "dog.jpg"},
        {"key": "bear", "correct_image": "bear.jpg"},
    ]
    images = {
        "fox.jpg": Image(id=uuid4(), filename="fox.jpg"),
        "wolf.jpg": Image(id=uuid4(), filename="wolf.jpg"),
        "dog.jpg": Image(id=uuid4(), filename="dog.jpg"),
        "bear.jpg": Image(id=uuid4(), filename="bear.jpg"),
    }
    posts = {
        seeded_post_id(item["key"]): Post(
            id=seeded_post_id(item["key"]),
            title=item["key"],
            content="test content",
            embedding=[0.1] * 768,
        )
        for item in examples
    }
    fox_id = seeded_post_id("fox")
    wolf_id = seeded_post_id("wolf")
    dog_id = seeded_post_id("dog")
    bear_id = seeded_post_id("bear")
    matcher = StubMatcher(
        {
            fox_id: SimpleNamespace(
                decision=GuardDecision.ACCEPTED,
                reason="Fox passed the mismatch guard",
                suggestions=[
                    _suggestion(
                        fox_id,
                        images["wolf.jpg"],
                        GuardDecision.REJECTED,
                        0.96,
                    ),
                    _suggestion(
                        fox_id,
                        images["fox.jpg"],
                        GuardDecision.ACCEPTED,
                        0.90,
                    ),
                ],
            ),
            wolf_id: SimpleNamespace(
                decision=GuardDecision.REJECTED,
                reason="Animal category mismatch: expected wolf, detected fox",
                suggestions=[
                    _suggestion(
                        wolf_id,
                        images["fox.jpg"],
                        GuardDecision.REJECTED,
                        0.93,
                    )
                ],
            ),
            dog_id: SimpleNamespace(
                decision=GuardDecision.NO_CONFIDENT_MATCH,
                reason="Image confidence was below threshold",
                suggestions=[
                    _suggestion(
                        dog_id,
                        images["dog.jpg"],
                        GuardDecision.NO_CONFIDENT_MATCH,
                        0.89,
                    )
                ],
            ),
            bear_id: SimpleNamespace(
                decision=GuardDecision.ACCEPTED,
                reason="A candidate passed the guard",
                suggestions=[
                    _suggestion(
                        bear_id,
                        images["dog.jpg"],
                        GuardDecision.ACCEPTED,
                        0.91,
                    )
                ],
            ),
        }
    )

    rows = evaluate_labeled_posts(
        db=object(),
        evaluation=examples,
        posts_by_id=posts,
        images_by_filename=images,
        matching_service=matcher,
    )
    summary = summarize_evaluation(rows)

    assert rows[0].vector_top_image == "wolf.jpg"
    assert rows[0].selected_image == "fox.jpg"
    assert rows[0].correct_top1 is True
    assert rows[0].vector_top_correct is False
    assert matcher.calls == [(post_id, 4, False) for post_id in posts]
    assert summary.total_examples == 4
    assert summary.correct_top1_matches == 1
    assert summary.vector_top1_correct == 1
    assert summary.accepted_matches == 2
    assert summary.rejected_candidates == 2
    assert summary.rejected_results == 1
    assert summary.no_confident_match_results == 1
    assert summary.top1_accuracy == 0.25
    assert summary.accepted_precision == 0.5
    assert summary.failure_reasons == {
        "Accepted candidate did not match the label: expected bear.jpg, selected dog.jpg": 1,
        "Animal category mismatch: expected wolf, detected fox": 1,
        "Image confidence was below threshold": 1,
    }


def test_evaluation_precision_is_undefined_without_accepted_matches() -> None:
    image = Image(id=uuid4(), filename="fox.jpg")
    post_id = seeded_post_id("fox")
    post = Post(id=post_id, title="Fox", content="Foxes", embedding=[0.1] * 768)
    matcher = StubMatcher(
        {
            post_id: SimpleNamespace(
                decision=GuardDecision.NO_CONFIDENT_MATCH,
                reason="No candidate images",
                suggestions=[],
            )
        }
    )

    rows = evaluate_labeled_posts(
        db=object(),
        evaluation=[{"key": "fox", "correct_image": "fox.jpg"}],
        posts_by_id={post_id: post},
        images_by_filename={"fox.jpg": image},
        matching_service=matcher,
    )
    summary = summarize_evaluation(rows)

    assert summary.top1_accuracy == 0.0
    assert summary.accepted_precision is None
    assert summary.no_confident_match_results == 1
