import asyncio
from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException, UploadFile
from kombu.exceptions import OperationalError as KombuOperationalError
from starlette.datastructures import Headers

from app.api.v1 import images as image_routes
from app.api.v1.images import ALLOWED_IMAGE_TYPES, upload_image
from app.models.image import Image
from app.services.storage import UploadTooLargeError, store_uploaded_image


class StubUploadSession:
    def __init__(self) -> None:
        self.image: Image | None = None
        self.commit_count = 0

    def add(self, image: Image) -> None:
        self.image = image

    def flush(self) -> None:
        assert self.image is not None
        self.image.id = self.image.id or uuid4()

    def commit(self) -> None:
        self.commit_count += 1

    def refresh(self, image: Image) -> None:
        return None

    def rollback(self) -> None:
        return None


def _upload() -> UploadFile:
    return UploadFile(
        filename="fox.jpg",
        file=BytesIO(b"image-data"),
        headers=Headers({"content-type": "image/jpeg"}),
    )


@pytest.mark.parametrize("content_type", ["image/jpeg", "image/png", "image/webp"])
def test_supported_image_types(content_type: str) -> None:
    assert content_type in ALLOWED_IMAGE_TYPES


def test_upload_commits_before_dispatching_processing_task(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = StubUploadSession()
    events: list[tuple[str, str]] = []
    monkeypatch.setattr(
        image_routes,
        "get_settings",
        lambda: SimpleNamespace(upload_dir=str(tmp_path), max_upload_bytes=1024),
    )

    def dispatch(image_id: str, mime_type: str) -> None:
        assert db.commit_count == 1
        events.append((image_id, mime_type))

    monkeypatch.setattr(image_routes.process_image, "delay", dispatch)

    response = asyncio.run(upload_image(_upload(), db=db, _=None))

    assert response.status == "queued"
    assert events == [(str(db.image.id), "image/jpeg")]
    assert db.image.storage_path


def test_upload_marks_image_failed_when_task_cannot_be_queued(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = StubUploadSession()
    monkeypatch.setattr(
        image_routes,
        "get_settings",
        lambda: SimpleNamespace(upload_dir=str(tmp_path), max_upload_bytes=1024),
    )

    def fail_dispatch(image_id: str, mime_type: str) -> None:
        raise KombuOperationalError("broker unavailable")

    monkeypatch.setattr(image_routes.process_image, "delay", fail_dispatch)

    with pytest.raises(HTTPException) as error:
        asyncio.run(upload_image(_upload(), db=db, _=None))

    assert error.value.status_code == 503
    assert db.commit_count == 2
    assert db.image.processing_status == "failed"
    assert db.image.processing_error == "Task enqueue failed: OperationalError"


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
