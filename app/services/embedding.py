from collections.abc import Sequence
from dataclasses import dataclass
import hashlib
import math
import os
import re
from typing import Any, Protocol

import httpx

from app.core.config import get_settings
from app.schemas.image import ImageMetadataOutput


IMAGE_EMBEDDING_PREFIX = "search_document:"
POST_EMBEDDING_PREFIX = "search_query:"

_BOILERPLATE_ATTRIBUTES: frozenset[str] = frozenset(
    {
        "black fur",
        "blurred background",
        "bokeh",
        "bright daylight",
        "brown fur",
        "close up",
        "close up portrait",
        "close up shot",
        "dark background",
        "daylight",
        "detailed fur texture",
        "eye contact with camera",
        "focused gaze",
        "full body shot",
        "fur texture",
        "furry",
        "golden fur",
        "golden light",
        "gray and brown fur",
        "gray fur",
        "grey and brown fur",
        "grey fur",
        "high resolution",
        "intense eyes",
        "intense gaze",
        "large ears",
        "large size",
        "looking at camera",
        "looking at viewer",
        "looking directly at the camera",
        "medium shot",
        "natural light",
        "natural lighting",
        "natural outdoor setting",
        "orange fur",
        "outdoor setting",
        "outdoors",
        "portrait shot",
        "red fur",
        "shallow depth of field",
        "sharp focus",
        "small size",
        "soft lighting",
        "sunny day",
        "tan fur",
        "warm lighting",
        "white fur",
        "wide shot",
        "yellow eyes",
    }
)
_NON_MEANINGFUL_VALUES: frozenset[str] = frozenset(
    {"", "none", "n a", "na", "null", "unknown"}
)


def _clean_text(value: str) -> str:
    return " ".join(value.split())


def _normalize_attribute_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _is_meaningful_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = _clean_text(value)
    if not cleaned:
        return None
    if _normalize_attribute_key(cleaned) in _NON_MEANINGFUL_VALUES:
        return None
    return cleaned


def filter_embedding_attributes(attributes: Sequence[str]) -> list[str]:
    """Filter generic camera, lighting, and physical-appearance boilerplate attributes."""
    filtered: list[str] = []
    seen: set[str] = set()
    for raw in attributes:
        cleaned = _clean_text(raw)
        if not cleaned:
            continue
        key = _normalize_attribute_key(cleaned)
        if not key or key in _BOILERPLATE_ATTRIBUTES or key in seen:
            continue
        seen.add(key)
        filtered.append(cleaned)
    return filtered


def _dedupe_meaningful_items(items: Sequence[str]) -> list[str]:
    cleaned_items: list[str] = []
    seen: set[str] = set()
    for raw in items:
        meaningful = _is_meaningful_text(raw)
        if meaningful is None:
            continue
        key = _normalize_attribute_key(meaningful)
        if not key or key in seen:
            continue
        seen.add(key)
        cleaned_items.append(meaningful)
    return cleaned_items


def build_image_embedding_text(
    metadata: ImageMetadataOutput,
    *,
    include_prefix: bool = True,
) -> str:
    """Build a labeled natural-language document string for image embedding."""
    subject = _clean_text(metadata.subject)
    category = _clean_text(metadata.category)
    caption = _clean_text(metadata.caption)
    if not subject or not category or not caption:
        raise ValueError("Image subject, category, and caption must not be empty")

    activity = _is_meaningful_text(metadata.activity)
    interactions = _dedupe_meaningful_items(metadata.interactions)
    environment = _is_meaningful_text(metadata.environment)
    attributes = filter_embedding_attributes(metadata.attributes)

    lines = [
        f"Subject: {subject}",
        f"Category: {category}",
    ]
    if activity is not None:
        lines.append(f"Activity: {activity}")
    if interactions:
        lines.append(f"Interactions: {', '.join(interactions)}")
    if environment is not None:
        lines.append(f"Environment: {environment}")
    if attributes:
        lines.append(f"Visual attributes: {', '.join(attributes)}")
    lines.append(f"Caption: {caption}")
    body = "\n".join(lines)
    if include_prefix:
        return f"{IMAGE_EMBEDDING_PREFIX} {body}"
    return body


def build_post_embedding_text(
    title: str,
    content: str,
    *,
    include_prefix: bool = True,
) -> str:
    """Build a labeled query string for post embedding."""
    clean_title = _clean_text(title)
    clean_content = _clean_text(content)
    if not clean_title and not clean_content:
        raise ValueError("Post title and content must not both be empty")

    lines: list[str] = []
    if clean_title:
        lines.append(f"Title: {clean_title}")
    if clean_content:
        lines.append(f"Content: {clean_content}")
    body = "\n".join(lines)
    if include_prefix:
        return f"{POST_EMBEDDING_PREFIX} {body}"
    return body


class EmbeddingServiceError(RuntimeError):
    pass


@dataclass(frozen=True)
class EmbeddingResult:
    vector: list[float]
    model: str
    usage: dict[str, int]


class EmbeddingService(Protocol):
    def embed(self, text: str) -> list[float]:
        ...


class OllamaEmbeddingService:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        dimension: int | None = None,
        timeout_seconds: float | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.embedding_model
        self.dimension = dimension or settings.embedding_dimension
        self._client = client or httpx.Client(
            timeout=timeout_seconds or settings.ai_timeout_seconds
        )
        self._owns_client = client is None

    def embed(self, text: str) -> list[float]:
        return self.embed_with_usage(text).vector

    def embed_with_usage(self, text: str) -> EmbeddingResult:
        if not text.strip():
            raise ValueError("Text to embed must not be empty")

        try:
            response = self._client.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model, "input": text},
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise EmbeddingServiceError("Embedding request timed out") from exc
        except httpx.HTTPStatusError as exc:
            raise EmbeddingServiceError(
                f"Embedding model returned HTTP {exc.response.status_code}"
            ) from exc
        except httpx.RequestError as exc:
            raise EmbeddingServiceError("Embedding model could not be reached") from exc

        try:
            result: Any = response.json()
        except ValueError as exc:
            raise EmbeddingServiceError("Embedding model returned invalid JSON") from exc

        vectors = result.get("embeddings") if isinstance(result, dict) else None
        if not isinstance(vectors, list) or not vectors:
            raise EmbeddingServiceError("Embedding model response did not contain a vector")
        vector = vectors[0]
        if (
            not isinstance(vector, list)
            or len(vector) != self.dimension
            or any(
                not isinstance(value, (int, float)) or not math.isfinite(value)
                for value in vector
            )
        ):
            raise EmbeddingServiceError(
                "Embedding model returned an invalid vector; "
                f"expected {self.dimension} finite values"
            )

        prompt_tokens = result.get("prompt_eval_count")
        usage = (
            {"prompt_tokens": prompt_tokens}
            if isinstance(prompt_tokens, int) and prompt_tokens >= 0
            else {}
        )
        return EmbeddingResult(
            vector=[float(value) for value in vector],
            model=str(result.get("model") or self.model),
            usage=usage,
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "OllamaEmbeddingService":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()


class LocalHashEmbeddingService:
    def __init__(self, dimension: int | None = None) -> None:
        self.dimension = dimension or int(
            os.getenv("EMBEDDING_DIMENSION", "768")
        )

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        normalized = " ".join(text.lower().split())
        if not normalized:
            return vector

        for index, token in enumerate(normalized.split()):
            digest = hashlib.sha256(f"{index}:{token}".encode("utf-8")).digest()
            for offset in range(0, min(len(digest), 8)):
                coordinate = (
                    int.from_bytes(digest[offset:offset + 1], "big") % 1000
                ) / 1000.0
                position = (offset * 97 + int.from_bytes(digest, "little")) % self.dimension
                vector[position] += 1.0 if coordinate >= 0.5 else -1.0

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]
