from celery import Celery

from app.workers.celery_app import create_celery_app
from app.workers.tasks import ping


def test_celery_uses_configured_redis(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")
    monkeypatch.setenv("JWT_SECRET_KEY", "celery-test-secret-with-at-least-32-characters")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6380/3")

    from app.core.config import get_settings

    get_settings.cache_clear()
    celery_app = create_celery_app()

    assert celery_app.conf.broker_url == "redis://localhost:6380/3"
    assert celery_app.conf.result_backend == "redis://localhost:6380/3"
    assert celery_app.conf.task_acks_late is True
    assert celery_app.conf.worker_prefetch_multiplier == 1


def test_celery_ping_task_runs_eagerly(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")
    monkeypatch.setenv("JWT_SECRET_KEY", "celery-test-secret-with-at-least-32-characters")
    from app.core.config import get_settings

    get_settings.cache_clear()
    celery_app = create_celery_app()
    celery_app.conf.task_always_eager = True

    result = ping.apply()

    assert isinstance(celery_app, Celery)
    assert result.get() == "pong"
