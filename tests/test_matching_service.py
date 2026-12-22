from datetime import datetime, timezone
from uuid import uuid4

from app.models.image import Image
from app.models.post import Post
from app.models.suggestion import Suggestion
from app.services.matching import MatchingService
from app.services.mismatch_guard import GuardDecision, MismatchGuard
from app.services.vector_search import RankedImage


class FixedVectorSearch:
    def __init__(self, candidates: list[RankedImage]) -> None:
        self.candidates = candidates

    def search_images(self, db, query_embedding: list[float], limit: int):
        return self.candidates[:limit]


class FakeSession:
    def __init__(self) -> None:
        self.suggestions: dict[tuple, Suggestion] = {}
        self.pending: list[Suggestion] = []
        self.commits = 0

    def scalar(self, statement):
        filters = {
            expression.left.key: expression.right.value
            for expression in statement._where_criteria
        }
        if "post_id" in filters and "image_id" in filters:
            return self.suggestions.get((filters["post_id"], filters["image_id"]))
        if "id" in filters:
            return next(
                (suggestion for suggestion in self.suggestions.values() if suggestion.id == filters["id"]),
                None,
            )
        return None

    def add(self, suggestion: Suggestion) -> None:
        suggestion.id = suggestion.id or uuid4()
        suggestion.created_at = suggestion.created_at or datetime.now(timezone.utc)
        self.pending.append(suggestion)

    def commit(self) -> None:
        for suggestion in self.pending:
            self.suggestions[(suggestion.post_id, suggestion.image_id)] = suggestion
        self.pending.clear()
        self.commits += 1

    def refresh(self, suggestion: Suggestion) -> None:
        return None


def _image(subject: str) -> Image:
    return Image(
        id=uuid4(),
        filename=f"{subject}.jpg",
        storage_path=f"uploads/{subject}.jpg",
        processing_status="completed",
        subject=subject,
        category="animal",
        attributes=["wild", "forest"],
        caption=f"A {subject} in the forest",
        confidence=0.94,
        embedding=[1.0] * 768,
    )


def _post() -> Post:
    return Post(
        id=uuid4(),
        title="The behavior of red foxes",
        content="Red foxes live in varied habitats.",
        embedding=[1.0] * 768,
    )


def test_matching_service_persists_guard_decision_and_reason() -> None:
    post = _post()
    wolf = _image("gray wolf")
    db = FakeSession()
    service = MatchingService(
        vector_search=FixedVectorSearch([RankedImage(wolf, 0.96)]),
        mismatch_guard=MismatchGuard(0.75, 0.70),
    )

    result = service.match_post(db, post)

    assert result.decision is GuardDecision.REJECTED
    assert result.reason == "Animal category mismatch: expected fox, detected wolf"
    suggestion = result.suggestions[0]
    assert suggestion.guard_decision == "rejected"
    assert suggestion.guard_reason == result.reason
    assert suggestion.rejection_reason == result.reason
    assert suggestion.review_status == "pending"


def test_matching_service_is_idempotent_for_post_image_pair() -> None:
    post = _post()
    fox = _image("red fox")
    db = FakeSession()
    service = MatchingService(
        vector_search=FixedVectorSearch([RankedImage(fox, 0.91)]),
        mismatch_guard=MismatchGuard(0.75, 0.70),
    )

    first = service.match_post(db, post)
    second = service.match_post(db, post)

    assert first.decision is GuardDecision.ACCEPTED
    assert second.decision is GuardDecision.ACCEPTED
    assert len(db.suggestions) == 1
    assert db.commits == 2


def test_matching_service_can_match_without_persisting_suggestions() -> None:
    post = _post()
    fox = _image("red fox")
    db = FakeSession()
    service = MatchingService(
        vector_search=FixedVectorSearch([RankedImage(fox, 0.91)]),
        mismatch_guard=MismatchGuard(0.75, 0.70),
    )

    result = service.match_post(db, post, persist_suggestions=False)

    assert result.decision is GuardDecision.ACCEPTED
    assert result.suggestions[0].image_id == fox.id
    assert db.suggestions == {}
    assert db.pending == []
    assert db.commits == 0


def test_matching_service_returns_no_match_without_embedding() -> None:
    post = _post()
    post.embedding = None
    db = FakeSession()

    result = MatchingService().match_post(db, post)

    assert result.decision is GuardDecision.NO_CONFIDENT_MATCH
    assert result.reason == "Post embedding is not available"
    assert result.suggestions == []
    assert db.commits == 0


def test_matching_service_reconstructs_structured_and_legacy_facets() -> None:
    post = _post()
    enriched = _image("red fox")
    enriched.activity = "standing alert"
    enriched.environment = "mossy forest"
    enriched.interactions = ["looking toward camera"]

    legacy = _image("red fox")
    legacy.activity = None
    legacy.environment = None
    legacy.interactions = None

    captured = []

    class SpyGuard(MismatchGuard):
        def evaluate(self, post_text, image_metadata, similarity_score):
            captured.append(image_metadata)
            return super().evaluate(post_text, image_metadata, similarity_score)

    db = FakeSession()
    service = MatchingService(
        vector_search=FixedVectorSearch(
            [RankedImage(enriched, 0.91), RankedImage(legacy, 0.89)]
        ),
        mismatch_guard=SpyGuard(0.75, 0.70),
    )

    result = service.match_post(db, post)

    assert result.decision is GuardDecision.ACCEPTED
    assert len(captured) == 2
    assert captured[0].activity == "standing alert"
    assert captured[0].environment == "mossy forest"
    assert captured[0].interactions == ["looking toward camera"]
    assert captured[1].activity is None
    assert captured[1].environment is None
    assert captured[1].interactions == []
