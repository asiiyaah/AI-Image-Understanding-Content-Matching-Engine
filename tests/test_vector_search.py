from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings
from app.models.image import Image
from app.services.vector_search import VectorSearchService


def test_search_uses_cosine_similarity_and_completed_images(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")
    monkeypatch.setenv("JWT_SECRET_KEY", "vector-search-test-secret-with-32-characters")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "3")
    get_settings.cache_clear()

    image = Image(
        id=uuid4(),
        filename="fox.jpg",
        storage_path="uploads/fox.jpg",
        processing_status="completed",
    )
    db = Mock()
    db.execute.return_value.all.return_value = [(image, 0.91)]

    ranked = VectorSearchService().search_images(db, [0.1, 0.2, 0.3], limit=5)

    statement = db.execute.call_args.args[0]
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert " <=> " in sql
    assert "processing_status" in sql
    assert ranked[0].image is image
    assert ranked[0].similarity_score == 0.91
    assert statement._limit_clause.value == 5


@pytest.mark.parametrize(
    ("embedding", "limit", "message"),
    [
        ([0.1, 0.2], 5, "exactly 3"),
        ([0.1, float("inf"), 0.3], 5, "finite"),
        ([0.1, 0.2, 0.3], 0, "greater than zero"),
    ],
)
def test_search_rejects_invalid_query(
    monkeypatch,
    embedding: list[float],
    limit: int,
    message: str,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")
    monkeypatch.setenv("JWT_SECRET_KEY", "vector-search-test-secret-with-32-characters")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "3")
    get_settings.cache_clear()

    with pytest.raises(ValueError, match=message):
        VectorSearchService().search_images(Mock(), embedding, limit)
