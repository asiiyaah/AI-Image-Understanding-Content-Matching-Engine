from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.v1.suggestions import (
    approve_suggestion,
    inspect_suggestion,
    reject_suggestion,
)
from app.models.suggestion import Suggestion
from app.models.user import User


class FakeSession:
    def __init__(self, suggestion: Suggestion | None) -> None:
        self.suggestion = suggestion
        self.commits = 0

    def scalar(self, statement):
        return self.suggestion

    def commit(self) -> None:
        self.commits += 1

    def refresh(self, instance) -> None:
        return None


def _suggestion() -> Suggestion:
    return Suggestion(
        id=uuid4(),
        post_id=uuid4(),
        image_id=uuid4(),
        similarity_score=0.91,
        guard_decision="accepted",
        guard_reason="Strong semantic match and compatible subject/category",
        review_status="pending",
    )


def _reviewer() -> User:
    return User(
        id=uuid4(),
        email="reviewer@example.com",
        password_hash="unused",
        role="reviewer",
    )


def test_inspect_suggestion_exposes_decision_reason() -> None:
    suggestion = _suggestion()
    db = FakeSession(suggestion)

    response = inspect_suggestion(suggestion.id, db=db, _=_reviewer())

    assert response.guard_decision == "accepted"
    assert response.guard_reason == "Strong semantic match and compatible subject/category"


def test_approve_suggestion_records_reviewer_and_time() -> None:
    suggestion = _suggestion()
    reviewer = _reviewer()
    db = FakeSession(suggestion)

    response = approve_suggestion(suggestion.id, db=db, reviewer=reviewer)

    assert response.review_status == "approved"
    assert suggestion.reviewed_by == reviewer.id
    assert isinstance(suggestion.reviewed_at, datetime)
    assert suggestion.reviewed_at.tzinfo == timezone.utc
    assert db.commits == 1


def test_reject_suggestion_and_same_action_are_idempotent() -> None:
    suggestion = _suggestion()
    db = FakeSession(suggestion)

    first = reject_suggestion(suggestion.id, db=db, reviewer=_reviewer())
    second = reject_suggestion(suggestion.id, db=db, reviewer=_reviewer())

    assert first.review_status == "rejected"
    assert second.review_status == "rejected"
    assert db.commits == 1


def test_review_conflict_and_missing_suggestion_errors() -> None:
    suggestion = _suggestion()
    suggestion.review_status = "approved"
    db = FakeSession(suggestion)

    with pytest.raises(HTTPException) as conflict:
        reject_suggestion(suggestion.id, db=db, reviewer=_reviewer())
    assert conflict.value.status_code == 409

    with pytest.raises(HTTPException) as missing:
        inspect_suggestion(uuid4(), db=FakeSession(None), _=_reviewer())
    assert missing.value.status_code == 404
