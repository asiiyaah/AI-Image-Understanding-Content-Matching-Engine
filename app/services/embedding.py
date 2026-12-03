import hashlib
import math
import os
from typing import Protocol


from dataclasses import dataclass
import math
from typing import Any, Protocol

import httpx

from app.core.config import get_settings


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
