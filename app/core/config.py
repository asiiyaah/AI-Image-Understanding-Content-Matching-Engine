from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    redis_url: str = "redis://localhost:6380/0"

    ai_api_key: str | None = None
    vision_model: str = "gemma3:4b"
    ollama_base_url: str = "http://localhost:11434"
    vision_timeout_seconds: float = Field(default=600.0, gt=0)
    ai_timeout_seconds: float = Field(default=120.0, gt=0)
    embedding_model: str = "nomic-embed-text"
    embedding_dimension: int = Field(default=768, gt=0)

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0)

    similarity_threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    confidence_threshold: float = Field(default=0.70, ge=0.0, le=1.0)

    environment: Literal["development", "test", "production"] = "development"
    upload_dir: str = "uploads"
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)

    @field_validator("jwt_secret_key")
    @classmethod
    def jwt_secret_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("JWT_SECRET_KEY must not be empty")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()