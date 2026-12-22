import base64
import json
from types import SimpleNamespace

import httpx
import pytest

from app.services import vision
from app.services.vision import (
    OllamaVisionService,
    VisionOutputValidationError,
    VisionServiceError,
)


VALID_METADATA = {
    "subject": "red fox",
    "category": "animal",
    "attributes": ["orange fur", "wild", "forest"],
    "caption": "A red fox standing in a forest",
    "confidence": 0.94,
}


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_ollama_vision_request_contains_image_and_json_prompt() -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": "gemma3:4b",
                "response": json.dumps(VALID_METADATA),
                "prompt_eval_count": 20,
                "eval_count": 8,
            },
        )

    client = _client(handler)
    with OllamaVisionService(
        base_url="http://ollama.test/",
        model="gemma3:4b",
        client=client,
    ) as service:
        result = service.analyze_image(b"fake-image", "image/jpeg")

    assert seen["url"] == "http://ollama.test/api/generate"
    assert seen["payload"]["model"] == "gemma3:4b"
    assert seen["payload"]["format"] == "json"
    assert seen["payload"]["stream"] is False
    assert seen["payload"]["images"] == [base64.b64encode(b"fake-image").decode("ascii")]
    assert "confidence" in seen["payload"]["prompt"]
    assert result.metadata.subject == "red fox"
    assert result.metadata.caption == "A red fox standing in a forest"
    assert result.low_confidence is False
    assert result.usage == {"prompt_tokens": 20, "completion_tokens": 8}


@pytest.mark.parametrize(
    ("image_bytes", "mime_type"),
    [(b"", "image/jpeg"), (b"data", "image/gif")],
)
def test_vision_service_rejects_empty_or_unsupported_images(
    image_bytes: bytes,
    mime_type: str,
) -> None:
    with OllamaVisionService(
        base_url="http://ollama.test",
        model="gemma3:4b",
        client=_client(lambda request: httpx.Response(200, json={})),
    ) as service:
        with pytest.raises(ValueError):
            service.analyze_image(image_bytes, mime_type)


def test_vision_service_reports_http_failures() -> None:
    client = _client(lambda request: httpx.Response(503))
    with OllamaVisionService(
        base_url="http://ollama.test",
        model="gemma3:4b",
        client=client,
    ) as service:
        with pytest.raises(VisionServiceError, match="HTTP 503"):
            service.analyze_image(b"image", "image/png")


def test_vision_service_rejects_malformed_response_envelope() -> None:
    client = _client(lambda request: httpx.Response(200, json={"model": "gemma3:4b"}))
    with OllamaVisionService(
        base_url="http://ollama.test",
        model="gemma3:4b",
        client=client,
    ) as service:
        with pytest.raises(VisionServiceError, match="generated content"):
            service.analyze_image(b"image", "image/webp")


@pytest.mark.parametrize(
    "generated_content",
    [
        "not json",
        '{"subject":"red fox","category":"animal","attributes":[],"caption":"Fox","confidence":0.9}',
        json.dumps({**VALID_METADATA, "confidence": 1.4}),
        json.dumps({**VALID_METADATA, "unexpected": "field"}),
    ],
)
def test_vision_service_rejects_invalid_structured_metadata(
    generated_content: str,
) -> None:
    client = _client(
        lambda request: httpx.Response(
            200,
            json={"model": "gemma3:4b", "response": generated_content},
        )
    )
    with OllamaVisionService(
        base_url="http://ollama.test",
        model="gemma3:4b",
        client=client,
    ) as service:
        with pytest.raises(VisionOutputValidationError, match="schema validation"):
            service.analyze_image(b"image", "image/jpeg")


def test_vision_service_flags_low_confidence_result() -> None:
    low_confidence_metadata = {**VALID_METADATA, "confidence": 0.49}
    client = _client(
        lambda request: httpx.Response(
            200,
            json={
                "model": "gemma3:4b",
                "response": json.dumps(low_confidence_metadata),
            },
        )
    )
    with OllamaVisionService(
        base_url="http://ollama.test",
        model="gemma3:4b",
        confidence_threshold=0.7,
        client=client,
    ) as service:
        result = service.analyze_image(b"image", "image/jpeg")

    assert result.metadata.confidence == 0.49
    assert result.low_confidence is True


def test_vision_service_reports_connection_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("unreachable", request=request)

    client = _client(handler)
    with OllamaVisionService(
        base_url="http://ollama.test",
        model="gemma3:4b",
        client=client,
    ) as service:
        with pytest.raises(VisionServiceError, match="could not be reached"):
            service.analyze_image(b"image", "image/jpeg")


def test_vision_service_uses_configured_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = SimpleNamespace(
        ollama_base_url="http://ollama.test",
        vision_model="gemma3:4b",
        confidence_threshold=0.7,
        vision_timeout_seconds=600,
    )
    monkeypatch.setattr(vision, "get_settings", lambda: settings)
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": "gemma3:4b",
                "response": json.dumps(VALID_METADATA),
            },
        )

    with OllamaVisionService(client=_client(handler)) as service:
        service.analyze_image(b"fake-image", "image/jpeg")

    assert seen["payload"]["model"] == "gemma3:4b"


@pytest.mark.parametrize(
    ("configured_timeout", "override_timeout", "expected_timeout"),
    [(600, None, 600), (600, 240, 240)],
)
def test_vision_service_uses_configured_or_explicit_timeout(
    monkeypatch: pytest.MonkeyPatch,
    configured_timeout: float,
    override_timeout: float | None,
    expected_timeout: float,
) -> None:
    settings = SimpleNamespace(
        ollama_base_url="http://ollama.test",
        vision_model="gemma3:4b",
        confidence_threshold=0.7,
        vision_timeout_seconds=configured_timeout,
    )
    monkeypatch.setattr(vision, "get_settings", lambda: settings)
    seen: dict[str, float] = {}

    class TimeoutRecordingClient:
        def __init__(self, *, timeout: float) -> None:
            seen["timeout"] = timeout

        def close(self) -> None:
            pass

    monkeypatch.setattr(vision.httpx, "Client", TimeoutRecordingClient)
    with OllamaVisionService(timeout_seconds=override_timeout):
        pass

    assert seen["timeout"] == expected_timeout


def test_vision_prompt_requests_structured_grounded_facets() -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"model": "gemma3:4b", "response": json.dumps(VALID_METADATA)},
        )

    with OllamaVisionService(
        base_url="http://ollama.test",
        model="gemma3:4b",
        client=_client(handler),
    ) as service:
        result = service.analyze_image(b"fake-image", "image/jpeg")

    prompt = seen["payload"]["prompt"]
    for token in (
        "activity",
        "environment",
        "interactions",
        "Never invent or infer",
        "lighting",
    ):
        assert token in prompt
    assert result.metadata.activity is None
    assert result.metadata.environment is None
    assert result.metadata.interactions == []


def test_vision_service_normalizes_subject_category_and_structured_facets() -> None:
    payload = {
        "subject": "  Brown Bear ",
        "category": "Wildlife",
        "activity": "  standing on hind legs  ",
        "environment": " autumn forest ",
        "interactions": ["  foraging near bush ", "Foraging near bush", " "],
        "attributes": ["Brown fur", "brown fur", "  mossy rock "],
        "caption": "  A brown bear stands upright on its hind legs in an autumn forest. ",
        "confidence": 0.95,
    }
    client = _client(
        lambda request: httpx.Response(
            200,
            json={"model": "gemma3:4b", "response": json.dumps(payload)},
        )
    )

    with OllamaVisionService(
        base_url="http://ollama.test",
        model="gemma3:4b",
        client=client,
    ) as service:
        result = service.analyze_image(b"image", "image/jpeg")

    assert result.metadata.subject == "brown bear"
    assert result.metadata.category == "animal"
    assert result.metadata.activity == "standing on hind legs"
    assert result.metadata.environment == "autumn forest"
    assert result.metadata.interactions == ["foraging near bush"]
    assert result.metadata.attributes == ["Brown fur", "mossy rock"]
    assert (
        result.metadata.caption
        == "A brown bear stands upright on its hind legs in an autumn forest."
    )


@pytest.mark.parametrize(
    "bad_fields",
    [
        {"subject": "   "},
        {"category": "   "},
        {"caption": "  "},
        {"attributes": ["   "]},
    ],
)
def test_vision_service_rejects_blank_normalized_fields(
    bad_fields: dict[str, object],
) -> None:
    payload = {**VALID_METADATA, **bad_fields}
    client = _client(
        lambda request: httpx.Response(
            200,
            json={"model": "gemma3:4b", "response": json.dumps(payload)},
        )
    )

    with OllamaVisionService(
        base_url="http://ollama.test",
        model="gemma3:4b",
        client=client,
    ) as service:
        with pytest.raises(VisionOutputValidationError, match="schema validation"):
            service.analyze_image(b"image", "image/jpeg")
