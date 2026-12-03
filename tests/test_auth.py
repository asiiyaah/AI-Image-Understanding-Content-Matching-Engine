import uuid

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User


class StubSession:
    def __init__(self, user: User | None) -> None:
        self.user = user

    def scalar(self, statement) -> User | None:
        return self.user


def test_password_hash_round_trip() -> None:
    password_hash = hash_password("correct horse battery")

    assert password_hash.startswith("pbkdf2_sha256$")
    assert verify_password("correct horse battery", password_hash)
    assert not verify_password("wrong password", password_hash)


def test_jwt_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "test-auth-secret-with-at-least-32-characters")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")
    get_settings.cache_clear()

    token = create_access_token("user-123", "reviewer")
    payload = decode_access_token(token)

    assert payload["sub"] == "user-123"
    assert payload["role"] == "reviewer"


def test_missing_bearer_credentials_is_unauthorized() -> None:
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=None, db=StubSession(None))

    assert exc_info.value.status_code == 401


def test_role_dependency_rejects_wrong_role() -> None:
    user = User(id=uuid.uuid4(), email="user@example.com", password_hash="unused", role="user")
    dependency = require_roles("admin", "reviewer")

    with pytest.raises(HTTPException) as exc_info:
        dependency(user=user)

    assert exc_info.value.status_code == 403


def test_invalid_jwt_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "test-auth-secret-with-at-least-32-characters")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")
    get_settings.cache_clear()

    with pytest.raises(jwt.PyJWTError):
        decode_access_token("not-a-valid-token")
