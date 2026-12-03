from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.suggestion import Suggestion
from app.models.user import User
from app.schemas.review import ReviewActionResponse
from app.schemas.suggestion import SuggestionResponse


router = APIRouter(prefix="/suggestions", tags=["suggestions"])
REVIEW_ROLES = ("admin", "reviewer")
READ_ROLES = (*REVIEW_ROLES, "user")


def _find_suggestion(db: Session, suggestion_id: UUID) -> Suggestion:
    suggestion = db.scalar(
        select(Suggestion).where(Suggestion.id == suggestion_id)
    )
    if suggestion is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Suggestion not found",
        )
    return suggestion


@router.get("/{suggestion_id}", response_model=SuggestionResponse)
def inspect_suggestion(
    suggestion_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*READ_ROLES)),
) -> Suggestion:
    return _find_suggestion(db, suggestion_id)


def _review_suggestion(
    suggestion_id: UUID,
    review_status: str,
    db: Session,
    reviewer: User,
) -> ReviewActionResponse:
    suggestion = _find_suggestion(db, suggestion_id)
    if suggestion.review_status != "pending":
        if suggestion.review_status == review_status:
            return ReviewActionResponse(
                id=suggestion.id,
                review_status=suggestion.review_status,
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Suggestion has already been reviewed",
        )

    suggestion.review_status = review_status
    suggestion.reviewed_by = reviewer.id
    suggestion.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(suggestion)
    return ReviewActionResponse(id=suggestion.id, review_status=suggestion.review_status)


@router.post("/{suggestion_id}/approve", response_model=ReviewActionResponse)
def approve_suggestion(
    suggestion_id: UUID,
    db: Session = Depends(get_db),
    reviewer: User = Depends(require_roles(*REVIEW_ROLES)),
) -> ReviewActionResponse:
    return _review_suggestion(suggestion_id, "approved", db, reviewer)


@router.post("/{suggestion_id}/reject", response_model=ReviewActionResponse)
def reject_suggestion(
    suggestion_id: UUID,
    db: Session = Depends(get_db),
    reviewer: User = Depends(require_roles(*REVIEW_ROLES)),
) -> ReviewActionResponse:
    return _review_suggestion(suggestion_id, "rejected", db, reviewer)
