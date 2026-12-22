from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.image import Image
from app.models.post import Post
from app.models.suggestion import Suggestion
from app.schemas.image import ImageMetadataOutput
from app.services.mismatch_guard import GuardDecision, MismatchGuard
from app.services.vector_search import RankedImage, VectorSearchService


@dataclass(frozen=True)
class PostMatchResult:
    decision: GuardDecision
    reason: str
    suggestions: list[Suggestion]


class MatchingService:
    def __init__(
        self,
        vector_search: VectorSearchService | None = None,
        mismatch_guard: MismatchGuard | None = None,
    ) -> None:
        self.vector_search = vector_search or VectorSearchService()
        self.mismatch_guard = mismatch_guard or MismatchGuard()

    def match_post(
        self,
        db: Session,
        post: Post,
        limit: int = 20,
        persist_suggestions: bool = True,
    ) -> PostMatchResult:
        if post.embedding is None:
            return PostMatchResult(
                decision=GuardDecision.NO_CONFIDENT_MATCH,
                reason="Post embedding is not available",
                suggestions=[],
            )

        candidates = self.vector_search.search_images(db, post.embedding, limit)
        if not candidates:
            return PostMatchResult(
                decision=GuardDecision.NO_CONFIDENT_MATCH,
                reason="No candidate images have completed processing",
                suggestions=[],
            )

        suggestions: list[Suggestion] = []
        for candidate in candidates:
            decision, reason = self._evaluate_candidate(post, candidate)
            suggestion = (
                db.scalar(
                    select(Suggestion).where(
                        Suggestion.post_id == post.id,
                        Suggestion.image_id == candidate.image.id,
                    )
                )
                if persist_suggestions
                else None
            )
            if suggestion is None:
                suggestion = Suggestion(
                    post_id=post.id,
                    image_id=candidate.image.id,
                    similarity_score=candidate.similarity_score,
                    guard_decision=decision.value,
                    guard_reason=reason,
                    rejection_reason=(
                        reason if decision is GuardDecision.REJECTED else None
                    ),
                    review_status="pending",
                )
                if persist_suggestions:
                    db.add(suggestion)
            elif suggestion.review_status == "pending":
                suggestion.similarity_score = candidate.similarity_score
                suggestion.guard_decision = decision.value
                suggestion.guard_reason = reason
                suggestion.rejection_reason = (
                    reason if decision is GuardDecision.REJECTED else None
                )
            suggestions.append(suggestion)

        if persist_suggestions:
            db.commit()
            for suggestion in suggestions:
                db.refresh(suggestion)

        accepted = next(
            (
                item
                for item in suggestions
                if item.guard_decision == GuardDecision.ACCEPTED.value
            ),
            None,
        )
        if accepted is not None:
            return PostMatchResult(
                decision=GuardDecision.ACCEPTED,
                reason=accepted.guard_reason or "A candidate passed the mismatch guard",
                suggestions=suggestions,
            )

        first = suggestions[0]
        decision = GuardDecision(first.guard_decision)
        return PostMatchResult(
            decision=decision,
            reason=first.guard_reason or "No candidate satisfied the matching requirements",
            suggestions=suggestions,
        )

    def _evaluate_candidate(
        self,
        post: Post,
        candidate: RankedImage,
    ) -> tuple[GuardDecision, str]:
        image: Image = candidate.image
        try:
            metadata = ImageMetadataOutput.model_validate(
                {
                    "subject": image.subject,
                    "category": image.category,
                    "activity": image.activity,
                    "environment": image.environment,
                    "interactions": image.interactions,
                    "attributes": image.attributes,
                    "caption": image.caption,
                    "confidence": image.confidence,
                }
            )
        except ValidationError:
            return GuardDecision.REJECTED, "Candidate image metadata is incomplete or invalid"

        result = self.mismatch_guard.evaluate(
            f"{post.title}\n{post.content}",
            metadata,
            candidate.similarity_score,
        )
        return result.decision, result.reason
