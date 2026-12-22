import json

import httpx
import pytest

from app.schemas.image import ImageMetadataOutput
from app.services.embedding import (
    EmbeddingServiceError,
    OllamaEmbeddingService,
    build_image_embedding_text,
    build_post_embedding_text,
    filter_embedding_attributes,
)


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_ollama_embedding_posts_text_and_returns_vector_and_usage() -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": "nomic-embed-text",
                "embeddings": [[0.1, 0.2, 0.3]],
                "prompt_eval_count": 7,
            },
        )

    with OllamaEmbeddingService(
        base_url="http://ollama.test/",
        model="nomic-embed-text",
        dimension=3,
        client=_client(handler),
    ) as service:
        result = service.embed_with_usage("The behavior of red foxes")

    assert seen["url"] == "http://ollama.test/api/embed"
    assert seen["payload"] == {
        "model": "nomic-embed-text",
        "input": "The behavior of red foxes",
    }
    assert result.vector == [0.1, 0.2, 0.3]
    assert result.model == "nomic-embed-text"
    assert result.usage == {"prompt_tokens": 7}


@pytest.mark.parametrize(
    "response_data",
    [
        {},
        {"embeddings": []},
        {"embeddings": [[0.1, 0.2]]},
        {"embeddings": [[0.1, float("nan"), 0.3]]},
        {"embeddings": [["not-a-number", 0.2, 0.3]]},
    ],
)
def test_embedding_rejects_missing_or_invalid_vectors(response_data: dict) -> None:
    client = _client(
        lambda request: httpx.Response(
            200,
            content=json.dumps(response_data, allow_nan=True).encode(),
            headers={"content-type": "application/json"},
        )
    )
    with OllamaEmbeddingService(
        base_url="http://ollama.test",
        model="nomic-embed-text",
        dimension=3,
        client=client,
    ) as service:
        with pytest.raises(EmbeddingServiceError, match="invalid vector|did not contain"):
            service.embed("red fox")


def test_embedding_rejects_blank_text() -> None:
    with OllamaEmbeddingService(
        base_url="http://ollama.test",
        model="nomic-embed-text",
        dimension=3,
        client=_client(lambda request: httpx.Response(200, json={})),
    ) as service:
        with pytest.raises(ValueError, match="must not be empty"):
            service.embed("   ")


def test_embedding_reports_http_error() -> None:
    client = _client(lambda request: httpx.Response(503))
    with OllamaEmbeddingService(
        base_url="http://ollama.test",
        model="nomic-embed-text",
        dimension=3,
        client=client,
    ) as service:
        with pytest.raises(EmbeddingServiceError, match="HTTP 503"):
            service.embed("red fox")


def test_filter_embedding_attributes_removes_boilerplate_and_duplicates() -> None:
    raw = [
        "Eating berries",
        "Close-up shot",
        "Natural lighting",
        "Forest background",
        "forest background",
        "Detailed fur texture",
        "Outdoor setting",
        "Brown fur",
        "  ",
    ]

    assert filter_embedding_attributes(raw) == [
        "Eating berries",
        "Forest background",
    ]


def test_build_image_embedding_text_formats_labeled_document_with_prefix() -> None:
    metadata = ImageMetadataOutput(
        subject="  Wolf and pups ",
        category="Wildlife",
        attributes=[
            "Adult gray wolf",
            "Several wolf pups",
            "Burrow setting",
            "Natural lighting",
            "Close-up shot",
        ],
        caption="A gray wolf sits protectively with her pups in a natural burrow.",
        confidence=0.95,
    )

    text = build_image_embedding_text(metadata)

    assert text == (
        "search_document: Subject: Wolf and pups\n"
        "Category: Wildlife\n"
        "Visual attributes: Adult gray wolf, Several wolf pups, Burrow setting\n"
        "Caption: A gray wolf sits protectively with her pups in a natural burrow."
    )


def test_build_image_embedding_text_omits_visual_attributes_if_all_filtered() -> None:
    metadata = ImageMetadataOutput(
        subject="Fox",
        category="Wildlife",
        attributes=["Close-up portrait", "Natural light"],
        caption="A red fox looks toward the camera.",
        confidence=0.95,
    )

    assert build_image_embedding_text(metadata, include_prefix=False) == (
        "Subject: Fox\n"
        "Category: Wildlife\n"
        "Caption: A red fox looks toward the camera."
    )


def test_build_post_embedding_text_formats_labeled_query_with_prefix() -> None:
    text = build_post_embedding_text(
        " How wolves raise their pups ",
        "Wolf pack members\n help protect and feed growing pups.",
    )

    assert text == (
        "search_query: Title: How wolves raise their pups\n"
        "Content: Wolf pack members help protect and feed growing pups."
    )


def test_build_post_embedding_text_rejects_blank_inputs() -> None:
    with pytest.raises(ValueError, match="must not both be empty"):
        build_post_embedding_text("  ", "\n\t ")


def test_filter_embedding_attributes_handles_empty_and_punctuation_variants() -> None:
    assert filter_embedding_attributes([]) == []
    assert filter_embedding_attributes([""]) == []
    assert filter_embedding_attributes(
        [
            "Close-Up Shot",
            "forest-background",
            "forest background",
            "Eating Berries",
        ]
    ) == ["forest-background", "Eating Berries"]


def test_build_image_embedding_text_handles_empty_or_whitespace_attributes() -> None:
    empty_attrs = ImageMetadataOutput.model_construct(
        subject="Fox",
        category="Wildlife",
        attributes=[],
        caption="A red fox standing in grass.",
        confidence=0.95,
    )
    blank_attrs = ImageMetadataOutput(
        subject="Fox",
        category="Wildlife",
        attributes=["   "],
        caption="A red fox standing in grass.",
        confidence=0.95,
    )

    expected = (
        "search_document: Subject: Fox\n"
        "Category: Wildlife\n"
        "Caption: A red fox standing in grass."
    )
    assert build_image_embedding_text(empty_attrs) == expected
    assert build_image_embedding_text(blank_attrs) == expected


@pytest.mark.parametrize(
    "overrides",
    [
        {"subject": "   "},
        {"category": "\t\n "},
        {"caption": "  "},
    ],
)
def test_build_image_embedding_text_rejects_whitespace_required_fields(
    overrides: dict[str, str],
) -> None:
    payload: dict[str, object] = {
        "subject": "red fox",
        "category": "wildlife",
        "attributes": ["red fur"],
        "caption": "A red fox in grass.",
        "confidence": 0.95,
        **overrides,
    }
    metadata = ImageMetadataOutput.model_validate(payload)

    with pytest.raises(ValueError, match="must not be empty"):
        build_image_embedding_text(metadata)

    valid = ImageMetadataOutput(
        subject="red fox",
        category="wildlife",
        attributes=["red fur"],
        caption="A red fox in grass.",
        confidence=0.95,
    )
    assert build_image_embedding_text(valid).startswith("search_document: Subject: red fox")


def test_build_post_embedding_text_handles_partial_title_or_content() -> None:
    title_only = build_post_embedding_text("Red fox habitat", "   ")
    content_only = build_post_embedding_text("  ", "Red foxes adapt to woodland habitats.")

    assert title_only == "search_query: Title: Red fox habitat"
    assert content_only == "search_query: Content: Red foxes adapt to woodland habitats."


def test_build_image_embedding_text_includes_structured_facets_when_meaningful() -> None:
    metadata = ImageMetadataOutput(
        subject="red fox",
        category="animal",
        activity="stalking rodent",
        environment="grassy meadow",
        interactions=["fox approaching small rodent", "Fox Approaching Small Rodent"],
        attributes=["Red fur", "raised forepaw", "Natural lighting"],
        caption="A red fox stalks a small rodent in a grassy meadow.",
        confidence=0.95,
    )

    assert build_image_embedding_text(metadata) == (
        "search_document: Subject: red fox\n"
        "Category: animal\n"
        "Activity: stalking rodent\n"
        "Interactions: fox approaching small rodent\n"
        "Environment: grassy meadow\n"
        "Visual attributes: raised forepaw\n"
        "Caption: A red fox stalks a small rodent in a grassy meadow."
    )


def test_build_image_embedding_text_ignores_placeholder_or_null_optional_fields() -> None:
    metadata = ImageMetadataOutput(
        subject="brown bear",
        category="animal",
        activity="none",
        environment="N/A",
        interactions=["unknown", "None", "  "],
        attributes=["Eating berries", "Brown fur", "Close-up shot"],
        caption="A brown bear eats berries from a bush.",
        confidence=0.95,
    )

    assert build_image_embedding_text(metadata) == (
        "search_document: Subject: brown bear\n"
        "Category: animal\n"
        "Visual attributes: Eating berries\n"
        "Caption: A brown bear eats berries from a bush."
    )
