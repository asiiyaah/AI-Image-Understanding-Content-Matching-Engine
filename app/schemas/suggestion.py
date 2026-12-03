from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SuggestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    post_id: UUID
    image_id: UUID
    similarity_score: float
    guard_decision: str
    reason: str | None = Field(default=None, validation_alias="guard_reason")
    rejection_reason: str | None = None
    review_status: str
    reviewed_by: UUID | None = None
    reviewed_at: datetime | None = None
    created_at: datetime
