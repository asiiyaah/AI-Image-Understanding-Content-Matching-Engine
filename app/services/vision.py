import base64
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.image import ImageMetadataOutput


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


class VisionOutputValidationError(VisionServiceError):
    pass


@dataclass(frozen=True)
class VisionModelResult:
    response_text: str
    model: str
    usage: dict[str, int]


@dataclass(frozen=True)
class VisionAnalysis:
    metadata: ImageMetadataOutput
    model: str
    usage: dict[str, int]
    low_confidence: bool


class OllamaVisionService:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        confidence_threshold: float | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.vision_model
        self.confidence_threshold = (
            confidence_threshold
            if confidence_threshold is not None
            else settings.confidence_threshold
        )
        self._client = client or httpx.Client(
            timeout=(
                timeout_seconds
                if timeout_seconds is not None
                else settings.vision_timeout_seconds
            )
        )
        self._owns_client = client is None

    def analyze_image(self, image_bytes: bytes, mime_type: str) -> VisionAnalysis:
        result = self._request_image_analysis(image_bytes, mime_type)
        try:
            metadata = ImageMetadataOutput.model_validate_json(result.response_text)
        except ValidationError as exc:
            raise VisionOutputValidationError(
                "Vision model generated metadata that failed schema validation"
            ) from exc

        return VisionAnalysis(
            metadata=metadata,
            model=result.model,
            usage=result.usage,
            low_confidence=metadata.confidence < self.confidence_threshold,
        )

    def _request_image_analysis(self, image_bytes: bytes, mime_type: str) -> VisionModelResult:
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
