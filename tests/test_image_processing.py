from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from app.models.ai_usage import AIUsage
from app.models.image import Image
from app.schemas.image import ImageMetadataOutput
from app.services.embedding import EmbeddingResult, EmbeddingServiceError
from app.services.vision import (
    VisionAnalysis,
    VisionOutputValidationError,
)
from app.workers import tasks
from app.workers.tasks import process_image


class StubSession:
    def __init__(self, image: Image, usage_records: list[AIUsage]) -> None:
        self.image = image
        self.usage_records = usage_records

    def __enter__(self) -> "StubSession":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        return None

    def scalar(self, statement) -> Image:
        return self.image

    def add(self, instance: object) -> None:
        if isinstance(instance, AIUsage):
            self.usage_records.append(instance)

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None


class StubVisionService:
    model = "gemma3:4b"

    def __init__(
        self,
        analysis: VisionAnalysis | None = None,
        error: Exception | None = None,
    ) -> None:
        self.analysis = analysis
        self.error = error
        self.calls = 0

    def __enter__(self) -> "StubVisionService":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        return None

    def analyze_image(self, image_bytes: bytes, mime_type: str) -> VisionAnalysis:
        self.calls += 1
        assert image_bytes == b"stored image bytes"
        assert mime_type == "image/jpeg"
        if self.error is not None:
            raise self.error
        assert self.analysis is not None
        return self.analysis


class StubEmbeddingService:
    model = "nomic-embed-text:test"

    def __init__(
        self,
        result: EmbeddingResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.calls = 0
        self.text: str | None = None

    def __enter__(self) -> "StubEmbeddingService":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        return None

    def embed_with_usage(self, text: str) -> EmbeddingResult:
        self.calls += 1
        self.text = text
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


class RetryRequested(RuntimeError):
    pass


def _setup_task(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    vision_service: StubVisionService,
    embedding_service: StubEmbeddingService,
) -> tuple[Image, list[AIUsage]]:
    image_path = tmp_path / "fox.jpg"
    image_path.write_bytes(b"stored image bytes")
    image = Image(
        id=uuid4(),
        filename="fox.jpg",
        storage_path=str(image_path),
        processing_status="queued",
    )
    usage_records: list[AIUsage] = []

    def session_factory(**kwargs) -> StubSession:
        return StubSession(image, usage_records)

    monkeypatch.setattr(tasks, "SessionLocal", session_factory)
    monkeypatch.setattr(tasks, "get_engine", lambda: None)
    monkeypatch.setattr(tasks, "OllamaVisionService", lambda: vision_service)
    monkeypatch.setattr(tasks, "OllamaEmbeddingService", lambda: embedding_service)
    return image, usage_records


def _analysis(confidence: float = 0.94) -> VisionAnalysis:
    metadata = ImageMetadataOutput(
        subject="red fox",
        category="animal",
        attributes=["orange fur", "forest"],
        caption="A red fox standing in a forest",
        confidence=confidence,
    )
    return VisionAnalysis(
        metadata=metadata,
        model="gemma3:4b",
        usage={"prompt_tokens": 12, "completion_tokens": 8},
        low_confidence=confidence < 0.7,
    )


def _embedding_result() -> EmbeddingResult:
    return EmbeddingResult(
        vector=[1.0] + [0.0] * 767,
        model="nomic-embed-text:test",
        usage={"prompt_tokens": 6},
    )


def _run_with_retries(retries: int, image: Image) -> str:
    process_image.push_request(retries=retries)
    try:
        return process_image.run(str(image.id), "image/jpeg")
    finally:
        process_image.pop_request()


def test_image_processing_persists_metadata_vector_usage_and_is_idempotent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vision = StubVisionService(analysis=_analysis(confidence=0.4))
    embedding = StubEmbeddingService(result=_embedding_result())
    image, usage_records = _setup_task(tmp_path, monkeypatch, vision, embedding)

    assert process_image.run(str(image.id), "image/jpeg") == str(image.id)

    assert image.processing_status == "completed"
    assert image.processing_error is None
    assert image.subject == "red fox"
    assert image.category == "animal"
    assert image.caption == "A red fox standing in a forest"
    assert image.confidence == 0.4
    assert image.embedding == _embedding_result().vector
    assert embedding.text == (
        "search_document: Subject: red fox\n"
        "Category: animal\n"
        "Visual attributes: forest\n"
        "Caption: A red fox standing in a forest"
    )
    assert [(record.operation, record.success) for record in usage_records] == [
        ("vision", True),
        ("embedding", True),
    ]
    assert all(record.estimated_cost == Decimal("0") for record in usage_records)
    assert usage_records[0].usage["low_confidence"] is True
    assert usage_records[0].usage["image_id"] == str(image.id)

    assert process_image.run(str(image.id), "image/jpeg") == str(image.id)
    assert vision.calls == 1
    assert embedding.calls == 1
    assert len(usage_records) == 2


def test_image_processing_persists_structured_facets_when_present(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    metadata = ImageMetadataOutput(
        subject="gray wolf and pups",
        category="animal",
        activity="lying outside burrow",
        environment="earthen burrow",
        interactions=["adult wolf with three pups"],
        attributes=["three pups", "Natural lighting"],
        caption="A gray wolf lies with three pups outside an earthen burrow.",
        confidence=0.95,
    )
    analysis = VisionAnalysis(
        metadata=metadata,
        model="gemma3:4b",
        usage={"prompt_tokens": 12, "completion_tokens": 8},
        low_confidence=False,
    )
    vision = StubVisionService(analysis=analysis)
    embedding = StubEmbeddingService(result=_embedding_result())
    image, _ = _setup_task(tmp_path, monkeypatch, vision, embedding)

    process_image.run(str(image.id), "image/jpeg")

    assert image.activity == "lying outside burrow"
    assert image.environment == "earthen burrow"
    assert image.interactions == ["adult wolf with three pups"]
    assert image.attributes == ["three pups", "Natural lighting"]
    assert embedding.text == (
        "search_document: Subject: gray wolf and pups\n"
        "Category: animal\n"
        "Activity: lying outside burrow\n"
        "Interactions: adult wolf with three pups\n"
        "Environment: earthen burrow\n"
        "Visual attributes: three pups\n"
        "Caption: A gray wolf lies with three pups outside an earthen burrow."
    )


def test_completed_image_is_not_processed_again(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vision = StubVisionService(analysis=_analysis())
    embedding = StubEmbeddingService(result=_embedding_result())
    image, usage_records = _setup_task(tmp_path, monkeypatch, vision, embedding)
    image.processing_status = "completed"

    assert process_image.run(str(image.id), "image/jpeg") == str(image.id)

    assert vision.calls == 0
    assert embedding.calls == 0
    assert usage_records == []


def test_invalid_vision_output_is_recorded_and_retried(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vision = StubVisionService(
        error=VisionOutputValidationError("metadata failed schema validation")
    )
    embedding = StubEmbeddingService(result=_embedding_result())
    image, usage_records = _setup_task(tmp_path, monkeypatch, vision, embedding)

    def request_retry(*, exc: Exception) -> None:
        raise RetryRequested(str(exc))

    monkeypatch.setattr(process_image, "retry", request_retry)

    with pytest.raises(RetryRequested, match="schema validation"):
        _run_with_retries(0, image)

    assert image.processing_status == "queued"
    assert "VisionOutputValidationError" in image.processing_error
    assert image.subject is None
    assert image.embedding is None
    assert len(usage_records) == 1
    assert usage_records[0].operation == "vision"
    assert usage_records[0].success is False
    assert "schema validation" in usage_records[0].usage["error"]
    assert embedding.calls == 0


def test_exhausted_vision_retries_mark_image_failed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vision = StubVisionService(
        error=VisionOutputValidationError("invalid structured output")
    )
    embedding = StubEmbeddingService(result=_embedding_result())
    image, _ = _setup_task(tmp_path, monkeypatch, vision, embedding)

    def unexpected_retry(*, exc: Exception) -> None:
        pytest.fail("The task must not retry after max_retries is exhausted")

    monkeypatch.setattr(process_image, "retry", unexpected_retry)

    with pytest.raises(VisionOutputValidationError, match="invalid structured output"):
        _run_with_retries(process_image.max_retries, image)

    assert image.processing_status == "failed"
    assert "invalid structured output" in image.processing_error
    assert image.embedding is None


def test_embedding_failure_is_recorded_without_partial_image_data(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vision = StubVisionService(analysis=_analysis())
    embedding = StubEmbeddingService(
        error=EmbeddingServiceError("embedding model could not be reached")
    )
    image, usage_records = _setup_task(tmp_path, monkeypatch, vision, embedding)

    def request_retry(*, exc: Exception) -> None:
        raise RetryRequested(str(exc))

    monkeypatch.setattr(process_image, "retry", request_retry)

    with pytest.raises(RetryRequested, match="could not be reached"):
        _run_with_retries(0, image)

    assert image.processing_status == "queued"
    assert image.subject is None
    assert image.embedding is None
    assert [(record.operation, record.success) for record in usage_records] == [
        ("vision", True),
        ("embedding", False),
    ]
    assert "image_id" in usage_records[1].usage
    assert "could not be reached" in usage_records[1].usage["error"]
