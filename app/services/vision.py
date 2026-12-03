import base64
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings


_SUPPORTED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_VISION_PROMPT = (
    "Analyze the image and return only a JSON object with exactly these fields: "
    "subject (specific primary subject), category (short broad category), "
    "attributes (array of concise visual facts), caption (one factual sentence), "
    "confidence (number from 0 to 1 reflecting visual certainty). "
    "Do not infer details that are not visible."
)


class VisionServiceError(RuntimeError):
    pass


@dataclass(frozen=True)
class VisionModelResult:
    response_text: str
    model: str
    usage: dict[str, int]


class OllamaVisionService:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ai_model
        self._client = client or httpx.Client(
            timeout=timeout_seconds or settings.ai_timeout_seconds
        )
        self._owns_client = client is None

    def analyze_image(self, image_bytes: bytes, mime_type: str) -> VisionModelResult:
        if not image_bytes:
            raise ValueError("Image content must not be empty")
        if mime_type not in _SUPPORTED_IMAGE_TYPES:
            raise ValueError(f"Unsupported image media type: {mime_type}")

        payload = {
            "model": self.model,
            "prompt": _VISION_PROMPT,
            "images": [base64.b64encode(image_bytes).decode("ascii")],
            "format": "json",
            "stream": False,
            "options": {"temperature": 0},
        }

        try:
            response = self._client.post(
                f"{self.base_url}/api/generate",
                json=payload,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise VisionServiceError("Vision model request timed out") from exc
        except httpx.HTTPStatusError as exc:
            raise VisionServiceError(
                f"Vision model returned HTTP {exc.response.status_code}"
            ) from exc
        except httpx.RequestError as exc:
            raise VisionServiceError("Vision model could not be reached") from exc

        try:
            result: Any = response.json()
        except ValueError as exc:
            raise VisionServiceError("Vision model returned invalid JSON") from exc

        if not isinstance(result, dict):
            raise VisionServiceError("Vision model returned an invalid response envelope")
        response_text = result.get("response")
        if not isinstance(response_text, str) or not response_text.strip():
            raise VisionServiceError("Vision model response did not contain generated content")

        usage = {
            key: value
            for key, value in (
                ("prompt_tokens", result.get("prompt_eval_count")),
                ("completion_tokens", result.get("eval_count")),
            )
            if isinstance(value, int) and value >= 0
        }
        return VisionModelResult(
            response_text=response_text,
            model=str(result.get("model") or self.model),
            usage=usage,
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "OllamaVisionService":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()
