from uuid import UUID

from pydantic import BaseModel


class ReviewActionResponse(BaseModel):
    id: UUID
    review_status: str
