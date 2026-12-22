from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models.image import Image
from app.schemas import (
    ImageMetadataOutput,
    ImageResponse,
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


def test_vision_metadata_defaults_optional_facets_for_legacy_records() -> None:
    metadata = ImageMetadataOutput.model_validate(
        {
            "subject": "Brown Bear",
            "category": "Wildlife",
            "attributes": ["Eating berries", "Forest setting"],
            "caption": "A brown bear is eating berries in a forest.",
            "confidence": 0.95,
        }
    )

    assert metadata.activity is None
    assert metadata.environment is None
    assert metadata.interactions == []


def test_vision_metadata_normalizes_optional_facets_and_interactions() -> None:
    metadata = ImageMetadataOutput(
        subject="gray wolf",
        category="animal",
        activity="  sitting   near burrow ",
        environment="   ",
        interactions=[" Adult wolf with pups ", "adult wolf with pups", "  "],
        attributes=["gray fur", "three pups"],
        caption="A gray wolf lies with three pups outside a burrow.",
        confidence=0.95,
    )

    assert metadata.activity == "sitting near burrow"
    assert metadata.environment is None
    assert metadata.interactions == ["Adult wolf with pups"]


def test_vision_metadata_accepts_null_interactions_and_rejects_non_list() -> None:
    null_interactions = ImageMetadataOutput.model_validate(
        {
            "subject": "red fox",
            "category": "animal",
            "activity": None,
            "environment": "grassy field",
            "interactions": None,
            "attributes": ["red fur"],
            "caption": "A red fox stands in grass.",
            "confidence": 0.94,
        }
    )
    assert null_interactions.interactions == []

    with pytest.raises(ValidationError):
        ImageMetadataOutput.model_validate(
            {
                "subject": "red fox",
                "category": "animal",
                "interactions": "solitary",
                "attributes": ["red fur"],
                "caption": "A red fox stands in grass.",
                "confidence": 0.94,
            }
        )


def test_image_response_serializes_structured_and_legacy_null_facets() -> None:
    now = datetime.now(timezone.utc)
    enriched = Image(
        id=uuid4(),
        filename="wolf-03.jpg",
        storage_path="seed_data/images/wolf-03.jpg",
        processing_status="completed",
        subject="gray wolf and pups",
        category="animal",
        activity="lying outside burrow",
        environment="earthen burrow",
        interactions=["adult wolf with three pups"],
        attributes=["three pups"],
        caption="A gray wolf lies with three pups outside a burrow.",
        confidence=0.95,
        created_at=now,
        updated_at=now,
    )
    legacy = Image(
        id=uuid4(),
        filename="bear-01.jpg",
        storage_path="seed_data/images/bear-01.jpg",
        processing_status="completed",
        subject="Brown Bear",
        category="Wildlife",
        activity=None,
        environment=None,
        interactions=None,
        attributes=["Eating berries"],
        caption="A brown bear is shown eating berries from a bush.",
        confidence=0.95,
        created_at=now,
        updated_at=now,
    )

    enriched_response = ImageResponse.model_validate(enriched)
    legacy_response = ImageResponse.model_validate(legacy)

    assert enriched_response.activity == "lying outside burrow"
    assert enriched_response.environment == "earthen burrow"
    assert enriched_response.interactions == ["adult wolf with three pups"]
    assert legacy_response.activity is None
    assert legacy_response.environment is None
    assert legacy_response.interactions is None
