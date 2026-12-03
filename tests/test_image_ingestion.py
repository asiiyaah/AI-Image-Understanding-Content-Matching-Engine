import asyncio
from io import BytesIO
from uuid import uuid4

import pytest
from fastapi import UploadFile

from app.api.v1.images import ALLOWED_IMAGE_TYPES, upload_image
from app.models.image import Image
from app.services.storage import UploadTooLargeError, store_uploaded_image


class StubUploadSession:
    def __init__(self) -> None:
        self.image: Image | None = None

    def add(self, image: Image) -> None:
        self.image = image

    def flush(self) -> None:
        assert self.image is not None

    def commit(self) -> None:
        return None

    def refresh(self, image: Image) -> None:
        return None

    def rollback(self) -> None:
        return None


@pytest.mark.parametrize("content_type", ["image/jpeg", "image/png", "image/webp"])
def test_supported_image_types(content_type: str) -> None:
    assert content_type in ALLOWED_IMAGE_TYPES


def test_store_uploaded_image(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    upload = UploadFile(filename="fox.jpg", file=BytesIO(b"image-data"))

    destination = asyncio.run(
        store_uploaded_image(upload, str(tmp_path), uuid4(), max_bytes=1024)
    )

    assert destination.read_bytes() == b"image-data"


def test_store_uploaded_image_rejects_oversized_file(tmp_path) -> None:
    upload = UploadFile(filename="fox.jpg", file=BytesIO(b"x" * 2048))

    with pytest.raises(UploadTooLargeError):
        asyncio.run(
            store_uploaded_image(upload, str(tmp_path), uuid4(), max_bytes=1024)
        )
