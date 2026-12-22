from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_optional_text(value: object) -> object:
    if isinstance(value, str):
        cleaned = " ".join(value.split())
        return cleaned or None
    return value


def _clean_string_list(value: object) -> object:
    if value is None:
        return []
    if not isinstance(value, list):
        return value
    cleaned_items: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            return value
        cleaned = " ".join(item.split())
        if not cleaned:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned_items.append(cleaned)
    return cleaned_items


class ImageMetadataOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=64)
    activity: str | None = Field(default=None, max_length=255)
    environment: str | None = Field(default=None, max_length=255)
    interactions: list[str] = Field(default_factory=list)
    attributes: list[str] = Field(min_length=1)
    caption: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("activity", "environment", mode="before")
    @classmethod
    def normalize_optional_facet(cls, value: object) -> object:
        return _clean_optional_text(value)

    @field_validator("interactions", mode="before")
    @classmethod
    def normalize_interactions(cls, value: object) -> object:
        return _clean_string_list(value)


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
    activity: str | None = None
    environment: str | None = None
    interactions: list[str] | None = None
    attributes: list[str] | None = None
    caption: str | None = None
    confidence: float | None = None
    processing_error: str | None = None
    created_at: datetime
    updated_at: datetime
