import pytest
from pydantic import ValidationError

from app.schemas import (
    ImageMetadataOutput,
    PostCreate,
    RegisterRequest,
)


def test_valid_vision_metadata() -> None:
    metadata = ImageMetadataOutput(
        subject="red fox",
        category="animal",
        attributes=["orange fur", "wild", "forest"],
        caption="A red fox standing in a forest",
        confidence=0.94,
    )

    assert metadata.subject == "red fox"
    assert metadata.confidence == 0.94


@pytest.mark.parametrize(
    "payload",
    [
        {"subject": "red fox", "category": "animal", "attributes": [], "caption": "Fox", "confidence": 0.9},
        {"subject": "red fox", "category": "animal", "attributes": ["orange"], "caption": "", "confidence": 0.9},
        {"subject": "red fox", "category": "animal", "attributes": ["orange"], "caption": "Fox", "confidence": 1.1},
        {"subject": "red fox", "category": "animal", "attributes": ["orange"], "caption": "Fox", "confidence": 0.9, "unexpected": True},
    ],
)
def test_invalid_vision_metadata_is_rejected(payload: dict) -> None:
    with pytest.raises(ValidationError):
        ImageMetadataOutput.model_validate(payload)


def test_request_schemas_reject_blank_required_text() -> None:
    with pytest.raises(ValidationError):
        PostCreate(title="", content="A red fox")
    with pytest.raises(ValidationError):
        RegisterRequest(email="test@example.com", password="short")


def test_request_schemas_reject_extra_fields() -> None:
    with pytest.raises(ValidationError):
        PostCreate(title="Fox behavior", content="Foxes live in forests", extra="blocked")
