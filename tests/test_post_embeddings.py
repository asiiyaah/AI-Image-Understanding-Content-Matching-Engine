from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.api.v1 import posts as post_routes
from app.models.ai_usage import AIUsage
from app.models.post import Post
from app.schemas.post import PostCreate
from app.services.embedding import EmbeddingResult, EmbeddingServiceError


class StubSession:
    def __init__(self) -> None:
        self.added: list[object] = []
        self.commit_count = 0

    def add(self, instance: object) -> None:
        self.added.append(instance)

    def commit(self) -> None:
        self.commit_count += 1

    def refresh(self, instance: object) -> None:
        return None


class StubEmbeddingService:
    model = "nomic-embed-text:test"

    def __init__(
        self,
        result: EmbeddingResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.text: str | None = None

    def __enter__(self) -> "StubEmbeddingService":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        return None

    def embed_with_usage(self, text: str) -> EmbeddingResult:
        self.text = text
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


def _embedding_result() -> EmbeddingResult:
    return EmbeddingResult(
        vector=[1.0] + [0.0] * 767,
        model="nomic-embed-text:test",
        usage={"prompt_tokens": 9},
    )


def test_post_creation_uses_ollama_embedding_and_records_usage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = StubSession()
    embedding_service = StubEmbeddingService(result=_embedding_result())
    monkeypatch.setattr(
        post_routes,
        "OllamaEmbeddingService",
        lambda: embedding_service,
    )
    payload = PostCreate(
        title="Red fox behavior",
        content="The behavior of red foxes",
    )

    post = post_routes.create_post(payload, db, None)

    assert embedding_service.text == (
        "search_query: Title: Red fox behavior\n"
        "Content: The behavior of red foxes"
    )
    assert post.embedding == _embedding_result().vector
    assert db.commit_count == 1
    created_post = next(item for item in db.added if isinstance(item, Post))
    usage = next(item for item in db.added if isinstance(item, AIUsage))
    assert usage.operation == "post_embedding"
    assert usage.model == "nomic-embed-text:test"
    assert usage.usage == {
        "prompt_tokens": 9,
        "post_id": str(post.id),
    }
    assert usage.estimated_cost == Decimal("0")
    assert usage.success is True
    assert created_post is post


def test_post_creation_records_embedding_failure_and_returns_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = StubSession()
    embedding_service = StubEmbeddingService(
        error=EmbeddingServiceError("embedding model could not be reached")
    )
    monkeypatch.setattr(
        post_routes,
        "OllamaEmbeddingService",
        lambda: embedding_service,
    )

    with pytest.raises(HTTPException) as error:
        post_routes.create_post(
            PostCreate(title="Red fox behavior", content="Foxes hunt at dusk"),
            db,
            None,
        )

    assert error.value.status_code == 503
    assert db.commit_count == 1
    assert len(db.added) == 1
    usage = db.added[0]
    assert isinstance(usage, AIUsage)
    assert usage.success is False
    assert "could not be reached" in usage.usage["error"]
    assert usage.usage["post_id"]


def test_post_creation_rejects_all_whitespace_text_before_ai_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = StubSession()
    embedding_service = StubEmbeddingService(result=_embedding_result())
    monkeypatch.setattr(
        post_routes,
        "OllamaEmbeddingService",
        lambda: embedding_service,
    )

    with pytest.raises(HTTPException) as error:
        post_routes.create_post(
            PostCreate(title=" ", content="  "),
            db,
            None,
        )

    assert error.value.status_code == 422
    assert embedding_service.text is None
    assert db.added == []
