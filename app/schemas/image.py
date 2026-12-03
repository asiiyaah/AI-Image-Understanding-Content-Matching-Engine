from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ImageMetadataOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=64)
    attributes: list[str] = Field(min_length=1)
    caption: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)


class ImageUploadResponse(BaseModel):
    id: UUID
    status: str


class ImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    processing_status: str
    subject: str | None = None
    category: str | None = None
    attributes: list[str] | None = None
    caption: str | None = None
    confidence: float | None = None
    processing_error: str | None = None
    created_at: datetime
    updated_at: datetime
