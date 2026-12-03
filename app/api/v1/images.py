import logging
from uuid import UUID

from celery.exceptions import CeleryError
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from kombu.exceptions import KombuError
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.config import get_settings
from app.db.session import get_db
from app.models.image import Image
from app.schemas.image import ImageResponse, ImageUploadResponse
from app.services.storage import UploadTooLargeError, store_uploaded_image
from app.workers.tasks import process_image


router = APIRouter(prefix="/images", tags=["images"])
logger = logging.getLogger(__name__)

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


@router.post("", response_model=ImageUploadResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: object = Depends(require_roles("admin", "reviewer")),
) -> ImageUploadResponse:
    mime_type = file.content_type
    if mime_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image type; use JPEG, PNG, or WebP",
        )

    settings = get_settings()
    image = Image(
        filename=file.filename or "image",
        storage_path="",
        processing_status="queued",
    )
    db.add(image)
    db.flush()

    try:
        destination = await store_uploaded_image(
            file,
            settings.upload_dir,
            image.id,
            settings.max_upload_bytes,
        )
        image.storage_path = str(destination)
        db.commit()
        db.refresh(image)
    except UploadTooLargeError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from None
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Image could not be stored",
        ) from None

    try:
        process_image.delay(str(image.id), mime_type)
    except (CeleryError, KombuError, RedisError) as exc:
        logger.exception(
            "Could not enqueue image-processing task",
            extra={"image_id": str(image.id)},
        )
        image.processing_status = "failed"
        image.processing_error = f"Task enqueue failed: {type(exc).__name__}"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": "Image was stored but could not be queued for processing",
                "image_id": str(image.id),
            },
        ) from exc

    return ImageUploadResponse(id=image.id, status=image.processing_status)


@router.get("/{image_id}", response_model=ImageResponse)
def get_image(
    image_id: UUID,
    db: Session = Depends(get_db),
    _: object = Depends(require_roles("admin", "reviewer", "user")),
) -> Image:
    image = db.scalar(select(Image).where(Image.id == image_id))
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
    return image
