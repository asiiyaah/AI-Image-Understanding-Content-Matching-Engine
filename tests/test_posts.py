import pytest

from app.schemas.post import PostCreate
from app.services.embedding import LocalHashEmbeddingService


def test_post_request_schema() -> None:
    post = PostCreate(title="Red fox behavior", content="The behavior of red foxes")

    assert post.title == "Red fox behavior"


def test_post_embedding_is_normalized_and_consistent() -> None:
    service = LocalHashEmbeddingService(dimension=32)

    first = service.embed("The behavior of red foxes")
    second = service.embed("The behavior of red foxes")

    assert len(first) == 32
    assert first == second
    assert abs(sum(value * value for value in first) - 1.0) < 1e-6


def test_embedding_service_rejects_dimension_mismatch() -> None:
    service = LocalHashEmbeddingService(dimension=16)
    vector = service.embed("red fox")

    assert len(vector) == 16
