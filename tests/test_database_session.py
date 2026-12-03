import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import Base, get_db, get_engine


def test_database_engine_uses_configured_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")
    get_settings.cache_clear()
    get_engine.cache_clear()

    engine = get_engine()

    assert isinstance(engine, Engine)
    assert engine.url.database == "test"
    assert engine.url.username == "test"

    engine.dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


def test_database_session_context_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")
    get_settings.cache_clear()
    get_engine.cache_clear()

    session_generator = get_db()
    db = next(session_generator)

    assert isinstance(db, Session)
    assert db.bind is get_engine()
    assert hasattr(Base, "metadata")

    with pytest.raises(StopIteration):
        next(session_generator)
