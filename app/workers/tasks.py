import logging
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionLocal, get_engine
from app.models.ai_usage import AIUsage
from app.models.image import Image
from app.schemas.image import ImageMetadataOutput
from app.services.embedding import EmbeddingServiceError, OllamaEmbeddingService
from app.services.vision import OllamaVisionService, VisionServiceError
from app.workers.celery_app import celery_app


logger = logging.getLogger(__name__)
_PROCESSING_ERRORS = (
    OSError,
    ValueError,
    VisionServiceError,
    EmbeddingServiceError,
    SQLAlchemyError,
)


def _record_ai_usage(
    image_id: UUID,
    operation: str,
    model: str,
    usage: Mapping[str, object] | None = None,
    *,
    success: bool,
    error: str | None = None,
) -> None:
    usage_details: dict[str, object] = {"image_id": str(image_id)}
    if usage:
        usage_details.update(usage)
    if error is not None:
        usage_details["error"] = error

    with SessionLocal(bind=get_engine()) as db:
        db.add(
            AIUsage(
                operation=operation,
                model=model,
                usage=usage_details,
                estimated_cost=Decimal("0"),
                success=success,
            )
        )
        db.commit()


def _image_embedding_text(metadata: ImageMetadataOutput) -> str:
    return "\n".join(
        [metadata.subject, metadata.category, *metadata.attributes, metadata.caption]
    )


@celery_app.task(
    bind=True,
    name="app.workers.tasks.process_image",
    max_retries=celery_app.conf.task_max_retries,
    default_retry_delay=celery_app.conf.task_default_retry_delay,
)
def process_image(self, image_id: str, mime_type: str) -> str:
    image_uuid = UUID(image_id)
    with SessionLocal(bind=get_engine()) as db:
        image = db.scalar(
            select(Image)
            .where(Image.id == image_uuid)
            .with_for_update()
        )
        if image is None:
            raise LookupError(f"Image {image_uuid} was not found")
        if image.processing_status == "completed":
            return str(image.id)

        try:
            image.processing_status = "processing"
            image.processing_error = None
            image_bytes = Path(image.storage_path).read_bytes()

            with OllamaVisionService() as vision_service:
                try:
                    analysis = vision_service.analyze_image(image_bytes, mime_type)
                except VisionServiceError as exc:
                    _record_ai_usage(
                        image_uuid,
                        "vision",
                        vision_service.model,
                        success=False,
                        error=str(exc),
                    )
                    raise

            _record_ai_usage(
                image_uuid,
                "vision",
                analysis.model,
                {
                    **analysis.usage,
                    "low_confidence": analysis.low_confidence,
                },
                success=True,
            )
            if analysis.low_confidence:
                logger.warning(
                    "Image classification confidence is below the configured threshold",
                    extra={
                        "image_id": str(image_uuid),
                        "confidence": analysis.metadata.confidence,
                    },
                )

            with OllamaEmbeddingService() as embedding_service:
                try:
                    embedding = embedding_service.embed_with_usage(
                        _image_embedding_text(analysis.metadata)
                    )
                except (EmbeddingServiceError, ValueError) as exc:
                    _record_ai_usage(
                        image_uuid,
                        "embedding",
                        embedding_service.model,
                        success=False,
                        error=str(exc),
                    )
                    raise

            _record_ai_usage(
                image_uuid,
                "embedding",
                embedding.model,
                embedding.usage,
                success=True,
            )

            image.subject = analysis.metadata.subject
            image.category = analysis.metadata.category
            image.attributes = analysis.metadata.attributes
            image.caption = analysis.metadata.caption
            image.confidence = analysis.metadata.confidence
            image.embedding = embedding.vector
            image.processing_status = "completed"
            image.processing_error = None
            db.commit()
        except _PROCESSING_ERRORS as exc:
            db.rollback()
            image = db.scalar(
                select(Image)
                .where(Image.id == image_uuid)
                .with_for_update()
            )
            if image is None:
                raise

            retries_exhausted = self.request.retries >= self.max_retries
            image.processing_status = "failed" if retries_exhausted else "queued"
            image.processing_error = f"{type(exc).__name__}: {exc}"
            db.commit()
            logger.exception(
                "Image processing failed",
                extra={
                    "image_id": str(image_uuid),
                    "retries_exhausted": retries_exhausted,
                },
            )
            if not retries_exhausted:
                raise self.retry(exc=exc)
            raise

    return str(image_uuid)


@celery_app.task(name="app.workers.tasks.ping")
def ping() -> str:
    return "pong"
