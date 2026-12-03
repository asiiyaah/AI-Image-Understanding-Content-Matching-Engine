import hashlib
import math
import os
from typing import Protocol


class EmbeddingService(Protocol):
    def embed(self, text: str) -> list[float]:
        ...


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
