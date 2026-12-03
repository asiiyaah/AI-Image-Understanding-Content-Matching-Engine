import json

import httpx
import pytest

from app.services.embedding import EmbeddingServiceError, OllamaEmbeddingService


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
