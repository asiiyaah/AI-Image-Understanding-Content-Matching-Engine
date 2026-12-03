import base64
import json

import httpx
import pytest

from app.services.vision import OllamaVisionService, VisionServiceError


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
                "model": "llava:7b",
                "response": '{"subject":"red fox"}',
                "prompt_eval_count": 20,
                "eval_count": 8,
            },
        )

    client = _client(handler)
    with OllamaVisionService(
        base_url="http://ollama.test/",
        model="llava:7b",
        client=client,
    ) as service:
        result = service.analyze_image(b"fake-image", "image/jpeg")

    assert seen["url"] == "http://ollama.test/api/generate"
    assert seen["payload"]["model"] == "llava:7b"
    assert seen["payload"]["format"] == "json"
    assert seen["payload"]["stream"] is False
    assert seen["payload"]["images"] == [base64.b64encode(b"fake-image").decode("ascii")]
    assert "confidence" in seen["payload"]["prompt"]
    assert result.response_text == '{"subject":"red fox"}'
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
        model="llava:7b",
        client=_client(lambda request: httpx.Response(200, json={})),
    ) as service:
        with pytest.raises(ValueError):
            service.analyze_image(image_bytes, mime_type)


def test_vision_service_reports_http_failures() -> None:
    client = _client(lambda request: httpx.Response(503))
    with OllamaVisionService(
        base_url="http://ollama.test",
        model="llava:7b",
        client=client,
    ) as service:
        with pytest.raises(VisionServiceError, match="HTTP 503"):
            service.analyze_image(b"image", "image/png")


def test_vision_service_rejects_malformed_response_envelope() -> None:
    client = _client(lambda request: httpx.Response(200, json={"model": "llava:7b"}))
    with OllamaVisionService(
        base_url="http://ollama.test",
        model="llava:7b",
        client=client,
    ) as service:
        with pytest.raises(VisionServiceError, match="generated content"):
            service.analyze_image(b"image", "image/webp")


def test_vision_service_reports_connection_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("unreachable", request=request)

    client = _client(handler)
    with OllamaVisionService(
        base_url="http://ollama.test",
        model="llava:7b",
        client=client,
    ) as service:
        with pytest.raises(VisionServiceError, match="could not be reached"):
            service.analyze_image(b"image", "image/jpeg")
