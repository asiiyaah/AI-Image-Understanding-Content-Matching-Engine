import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings
from app.db.session import SessionLocal, get_engine
from app.models.image import Image
from app.models.post import Post
from app.services.matching import MatchingService, PostMatchResult
from app.services.mismatch_guard import GuardDecision
from scripts.process_seed import load_evaluation_posts, load_seed_manifest
from scripts.seed import (
    DatabaseSeedError,
    MANIFEST_PATH,
    seeded_post_id,
    verify_seed_database,
)


class PostMatcher(Protocol):
    def match_post(
        self,
        db: Session,
        post: Post,
        limit: int = 20,
        persist_suggestions: bool = True,
    ) -> PostMatchResult:
        ...


@dataclass(frozen=True)
class EvaluationRow:
    key: str
    expected_image: str
    vector_top_image: str | None
    selected_image: str | None
    decision: str
    reason: str
    vector_top_similarity: float | None
    selected_similarity: float | None
    correct_top1: bool
    vector_top_correct: bool
    rejected_candidates: int


@dataclass(frozen=True)
class EvaluationSummary:
    total_examples: int
    correct_top1_matches: int
    vector_top1_correct: int
    accepted_matches: int
    rejected_candidates: int
    rejected_results: int
    no_confident_match_results: int
    failure_reasons: dict[str, int]

    @property
    def top1_accuracy(self) -> float | None:
        if not self.total_examples:
            return None
        return self.correct_top1_matches / self.total_examples

    @property
    def accepted_precision(self) -> float | None:
        if not self.accepted_matches:
            return None
        return self.correct_top1_matches / self.accepted_matches

    @property
    def vector_top1_accuracy(self) -> float | None:
        if not self.total_examples:
            return None
        return self.vector_top1_correct / self.total_examples


def evaluate_labeled_posts(
    db: Session,
    evaluation: list[dict[str, Any]],
    posts_by_id: dict[UUID, Post],
    images_by_filename: dict[str, Image],
    matching_service: PostMatcher | None = None,
) -> list[EvaluationRow]:
    matcher = matching_service or MatchingService()
    images_by_id = {image.id: image for image in images_by_filename.values()}
    rows: list[EvaluationRow] = []

    for item in evaluation:
        key = item["key"]
        expected_filename = item["correct_image"]
        post = posts_by_id[seeded_post_id(key)]
        expected_image = images_by_filename[expected_filename]
        result = matcher.match_post(
            db,
            post,
            limit=len(images_by_filename),
            persist_suggestions=False,
        )
        vector_top = result.suggestions[0] if result.suggestions else None
        selected = next(
            (
                suggestion
                for suggestion in result.suggestions
                if suggestion.guard_decision == GuardDecision.ACCEPTED.value
            ),
            None,
        )
        if result.decision is GuardDecision.ACCEPTED and selected is None:
            raise RuntimeError(
                f"Matching returned accepted without an accepted suggestion for {key}"
            )

        vector_top_image = (
            images_by_id[vector_top.image_id].filename
            if vector_top is not None
            else None
        )
        selected_image = (
            images_by_id[selected.image_id].filename
            if selected is not None
            else None
        )
        rows.append(
            EvaluationRow(
                key=key,
                expected_image=expected_filename,
                vector_top_image=vector_top_image,
                selected_image=selected_image,
                decision=result.decision.value,
                reason=result.reason,
                vector_top_similarity=(
                    vector_top.similarity_score if vector_top is not None else None
                ),
                selected_similarity=(
                    selected.similarity_score if selected is not None else None
                ),
                correct_top1=selected_image == expected_filename,
                vector_top_correct=vector_top_image == expected_filename,
                rejected_candidates=sum(
                    suggestion.guard_decision == GuardDecision.REJECTED.value
                    for suggestion in result.suggestions
                ),
            )
        )
    return rows


def summarize_evaluation(rows: list[EvaluationRow]) -> EvaluationSummary:
    failure_reasons: Counter[str] = Counter()
    for row in rows:
        if row.correct_top1:
            continue
        if row.decision == GuardDecision.ACCEPTED.value:
            reason = (
                "Accepted candidate did not match the label: "
                f"expected {row.expected_image}, selected {row.selected_image}"
            )
        else:
            reason = row.reason or row.decision
        failure_reasons[reason] += 1

    return EvaluationSummary(
        total_examples=len(rows),
        correct_top1_matches=sum(row.correct_top1 for row in rows),
        vector_top1_correct=sum(row.vector_top_correct for row in rows),
        accepted_matches=sum(
            row.decision == GuardDecision.ACCEPTED.value for row in rows
        ),
        rejected_candidates=sum(row.rejected_candidates for row in rows),
        rejected_results=sum(
            row.decision == GuardDecision.REJECTED.value for row in rows
        ),
        no_confident_match_results=sum(
            row.decision == GuardDecision.NO_CONFIDENT_MATCH.value for row in rows
        ),
        failure_reasons=dict(failure_reasons),
    )


def _format_rate(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def _format_score(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate semantic retrieval and the mismatch guard on labeled seed posts."
    )
    parser.parse_args()
    settings = get_settings()
    try:
        verify_seed_database(get_engine(), settings.database_url)
        mime_types, manifest_filenames = load_seed_manifest()
        evaluation = load_evaluation_posts()
    except (DatabaseSeedError, OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    if len(evaluation) != 10:
        parser.error("Evaluation data must contain exactly 10 labeled posts")
    if any(item["correct_image"] not in manifest_filenames for item in evaluation):
        parser.error(f"{MANIFEST_PATH} does not contain every expected evaluation image")

    post_ids = [seeded_post_id(item["key"]) for item in evaluation]
    with SessionLocal(bind=get_engine()) as db:
        posts = db.scalars(select(Post).where(Post.id.in_(post_ids))).all()
        posts_by_id = {post.id: post for post in posts}
        missing_posts = set(post_ids) - set(posts_by_id)
        if missing_posts:
            parser.error("Evaluation posts are missing; run `python scripts/seed.py` first.")
        if any(post.embedding is None for post in posts):
            parser.error(
                "Evaluation post embeddings are incomplete; "
                "run `python scripts/process_seed.py` first."
            )

        images = db.scalars(select(Image).where(Image.id.in_(list(mime_types)))).all()
        images_by_filename = {image.filename: image for image in images}
        if set(images_by_filename) != manifest_filenames:
            parser.error("Seed image records do not match the image manifest")
        incomplete_images = [
            image
            for image in images
            if image.processing_status != "completed" or image.embedding is None
        ]
        if incomplete_images:
            parser.error(
                f"{len(incomplete_images)} of {len(mime_types)} seed images are "
                "not completed with embeddings; run `python scripts/process_seed.py` first."
            )

        rows = evaluate_labeled_posts(
            db,
            evaluation,
            posts_by_id,
            images_by_filename,
        )

    summary = summarize_evaluation(rows)
    print(
        f"Models: vision={settings.vision_model}, embedding={settings.embedding_model}; "
        f"similarity_threshold={settings.similarity_threshold:.2f}, "
        f"confidence_threshold={settings.confidence_threshold:.2f}"
    )
    print(f"Total examples: {summary.total_examples}")
    print(
        f"Correct guarded top-1 matches: {summary.correct_top1_matches}/"
        f"{summary.total_examples}"
    )
    print(f"Guarded top-1 accuracy: {_format_rate(summary.top1_accuracy)}")
    print(f"Precision among accepted matches: {_format_rate(summary.accepted_precision)}")
    print(
        f"Raw vector rank-1 accuracy: {summary.vector_top1_correct}/"
        f"{summary.total_examples} ({_format_rate(summary.vector_top1_accuracy)})"
    )
    print(f"Accepted matches: {summary.accepted_matches}")
    print(f"Rejected candidates: {summary.rejected_candidates}")
    print(f"Rejected results: {summary.rejected_results}")
    print(f"No-confident-match results: {summary.no_confident_match_results}")
    print("Per-example results:")
    for row in rows:
        print(
            f"  {row.key}: expected={row.expected_image}, "
            f"vector_top={row.vector_top_image or 'none'}"
            f"({_format_score(row.vector_top_similarity)}), "
            f"guarded={row.selected_image or 'none'}"
            f"({_format_score(row.selected_similarity)}), "
            f"decision={row.decision}, correct={row.correct_top1}; {row.reason}"
        )
    print("Failure reasons:")
    if summary.failure_reasons:
        for reason, count in sorted(summary.failure_reasons.items()):
            print(f"  {reason}: {count}")
    else:
        print("  none")


if __name__ == "__main__":
    main()
