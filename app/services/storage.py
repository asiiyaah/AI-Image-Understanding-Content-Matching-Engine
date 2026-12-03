from pathlib import Path
from uuid import UUID

from fastapi import UploadFile


class UploadTooLargeError(ValueError):
    pass


async def store_uploaded_image(
    upload: UploadFile,
    upload_dir: str,
    image_id: UUID,
    max_bytes: int,
) -> Path:
    destination = Path(upload_dir).resolve() / str(image_id) / (upload.filename or "image")
    destination.parent.mkdir(parents=True, exist_ok=True)
    bytes_written = 0
    oversized = False

    with destination.open("wb") as output:
        while True:
            chunk = await upload.read(1024 * 1024)
            if not chunk:
                break
            bytes_written += len(chunk)
            if bytes_written > max_bytes:
                oversized = True
                break
            output.write(chunk)

    if oversized:
        destination.unlink(missing_ok=True)
        raise UploadTooLargeError("Uploaded image exceeds the configured size limit")

    return destination
