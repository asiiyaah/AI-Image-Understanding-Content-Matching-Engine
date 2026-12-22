from uuid import uuid4

import pytest

from celery.exceptions import TimeoutError as CeleryTimeoutError
from kombu.exceptions import OperationalError as KombuOperationalError

from app.models.ai_usage import AIUsage
from app.models.image import Image
from app.models.post import Post
from app.services.embedding import EmbeddingResult, EmbeddingServiceError
from scripts.process_seed import (
    embed_missing_seed_posts,
    load_evaluation_posts,
    load_seed_manifest,
    queue_pending_seed_images,
    wait_for_image_tasks,
)


class StubSession:
    def __init__(self) -> None:
        self.added: list[object] = []
        self.commit_count = 0

    def add(self, instance: object) -> None:
        self.added.append(instance)

    def commit(self) -> None:
        self.commit_count += 1


class StubEmbeddingService:
    model = "nomic-embed-text:test"

    def __init__(
        self,
        result: EmbeddingResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.calls: list[str] = []

    def embed_with_usage(self, text: str) -> EmbeddingResult:
        self.calls.append(text)
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


class StubAsyncResult:
    def __init__(
        self,
        state: str,
        result: object = None,
        error: Exception | None = None,
    ) -> None:
        self.state = state
        self.result = error if error is not None else result
        self.error = error

    def get(self, timeout: float, propagate: bool) -> object:
        if self.error is not None:
            if isinstance(self.error, CeleryTimeoutError) or propagate:
                raise self.error
            return self.error
        return self.result

    def successful(self) -> bool:
        return self.state == "SUCCESS"

    def failed(self) -> bool:
        return self.state == "FAILURE"


def _embedding_result() -> EmbeddingResult:
    return EmbeddingResult(
        vector=[1.0] + [0.0] * 767,
        model="nomic-embed-text:test",
        usage={"prompt_tokens": 4},
    )


def test_seed_manifest_and_evaluation_data_are_complete() -> None:
    mime_types, filenames = load_seed_manifest()
    evaluation = load_evaluation_posts()

    assert len(mime_types) == 40
    assert len(filenames) == 40
    assert len(evaluation) == 10
    assert all(item["correct_image"] in filenames for item in evaluation)


def test_seed_post_embedding_skips_existing_vectors_and_records_usage() -> None:
    db = StubSession()
    existing = Post(
        id=uuid4(),
        title="Existing post",
        content="Already embedded",
        embedding=[0.1],
    )
    pending = Post(
        id=uuid4(),
        title="Red fox behavior",
        content="The behavior of red foxes",
    )
    embedding_service = StubEmbeddingService(result=_embedding_result())

    embedded_count = embed_missing_seed_posts(
        db,
        [existing, pending],
        embedding_service,
    )

    assert embedded_count == 1
    assert len(embedding_service.calls) == 1
    assert embedding_service.calls[0] == (
        "search_query: Title: Red fox behavior\n"
        "Content: The behavior of red foxes"
    )
    assert pending.embedding == _embedding_result().vector
    assert db.commit_count == 1
    usage = db.added[0]
    assert isinstance(usage, AIUsage)
    assert usage.success is True
    assert usage.usage["post_id"] == str(pending.id)

    assert embed_missing_seed_posts(
        db,
        [existing, pending],
        embedding_service,
    ) == 0
    assert len(embedding_service.calls) == 1


def test_seed_post_embedding_records_failed_call_before_raising() -> None:
    db = StubSession()
    pending = Post(
        id=uuid4(),
        title="Red fox behavior",
        content="The behavior of red foxes",
    )
    embedding_service = StubEmbeddingService(
        error=EmbeddingServiceError("embedding model could not be reached")
    )

    with pytest.raises(EmbeddingServiceError, match="could not be reached"):
        embed_missing_seed_posts(db, [pending], embedding_service)

    assert pending.embedding is None
    assert db.commit_count == 1
    usage = db.added[0]
    assert isinstance(usage, AIUsage)
    assert usage.success is False
    assert usage.usage["post_id"] == str(pending.id)


def test_seed_image_queue_skips_completed_and_marks_missing_files_failed(
    tmp_path,
) -> None:
    db = StubSession()
    queued_path = tmp_path / "queued.jpg"
    queued_path.write_bytes(b"image")
    completed = Image(
        id=uuid4(),
        filename="completed.jpg",
        storage_path=str(tmp_path / "missing-completed.jpg"),
        processing_status="completed",
    )
    queued = Image(
        id=uuid4(),
        filename="queued.jpg",
        storage_path=str(queued_path),
        processing_status="queued",
    )
    missing = Image(
        id=uuid4(),
        filename="missing.jpg",
        storage_path=str(tmp_path / "missing.jpg"),
        processing_status="queued",
    )
    dispatched: list[tuple[str, str]] = []
    task_result = StubAsyncResult("PENDING")

    def enqueue(image_id: str, mime_type: str) -> StubAsyncResult:
        dispatched.append((image_id, mime_type))
        return task_result

    jobs, skipped, failures = queue_pending_seed_images(
        db,
        [completed, queued, missing],
        {
            completed.id: "image/jpeg",
            queued.id: "image/jpeg",
            missing.id: "image/png",
        },
        enqueue=enqueue,
    )

    assert jobs == [(queued.id, task_result)]
    assert skipped == 1
    assert failures == [missing.id]
    assert dispatched == [(str(queued.id), "image/jpeg")]
    assert missing.processing_status == "failed"
    assert "file is missing" in missing.processing_error
    assert db.commit_count == 1


def test_seed_image_queue_failure_is_persisted(
    tmp_path,
) -> None:
    db = StubSession()
    image_path = tmp_path / "queued.jpg"
    image_path.write_bytes(b"image")
    image = Image(
        id=uuid4(),
        filename="queued.jpg",
        storage_path=str(image_path),
        processing_status="queued",
    )

    def fail_enqueue(image_id: str, mime_type: str) -> StubAsyncResult:
        raise KombuOperationalError("broker unavailable")

    jobs, skipped, failures = queue_pending_seed_images(
        db,
        [image],
        {image.id: "image/jpeg"},
        enqueue=fail_enqueue,
    )

    assert jobs == []
    assert skipped == 0
    assert failures == [image.id]
    assert image.processing_status == "failed"
    assert image.processing_error == "Task enqueue failed: OperationalError"
    assert db.commit_count == 1


def test_wait_for_seed_image_tasks_reports_success_failure_and_pending() -> None:
    succeeded_id = uuid4()
    failed_id = uuid4()
    pending_id = uuid4()
    jobs = [
        (succeeded_id, StubAsyncResult("SUCCESS", result="done")),
        (
            failed_id,
            StubAsyncResult("FAILURE", error=RuntimeError("worker failed")),
        ),
        (
            pending_id,
            StubAsyncResult("PENDING", error=CeleryTimeoutError("timed out")),
        ),
    ]

    succeeded, failed, pending = wait_for_image_tasks(jobs, timeout_seconds=1)

    assert succeeded == [succeeded_id]
    assert failed == [(failed_id, "worker failed")]
    assert pending == [pending_id]
