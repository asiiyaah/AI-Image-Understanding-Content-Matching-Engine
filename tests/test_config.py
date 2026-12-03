from pydantic import ValidationError
import pytest

from app.core.config import Settings


def test_settings_load_environment_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test/db")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")
    monkeypatch.setenv("SIMILARITY_THRESHOLD", "0.82")
    monkeypatch.setenv("VISION_MODEL", "gemma3:4b")
    monkeypatch.setenv("VISION_TIMEOUT_SECONDS", "480")

    settings = Settings()

    assert settings.database_url == "postgresql+psycopg://test/db"
    assert settings.jwt_secret_key == "test-secret"
    assert settings.similarity_threshold == 0.82
    assert settings.vision_model == "gemma3:4b"
    assert settings.vision_timeout_seconds == 480


def test_settings_default_vision_model_is_gemma3(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test/db")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")
    monkeypatch.delenv("VISION_MODEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.vision_model == "gemma3:4b"


def test_settings_default_vision_timeout_is_suitable_for_local_inference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test/db")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")
    monkeypatch.delenv("VISION_TIMEOUT_SECONDS", raising=False)

    settings = Settings(_env_file=None)

    assert settings.vision_timeout_seconds == 600


def test_settings_require_database_and_jwt_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("similarity_threshold", "-0.1"),
        ("confidence_threshold", "1.1"),
        ("access_token_expire_minutes", "0"),
    ],
)
def test_settings_reject_out_of_range_values(
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    value: str,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test/db")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")
    monkeypatch.setenv(field.upper(), value)

    with pytest.raises(ValidationError):
        Settings()
