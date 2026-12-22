import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Callable
from uuid import UUID

from celery.exceptions import CeleryError, TimeoutError as CeleryTimeoutError
from celery.result import AsyncResult
from kombu.exceptions import KombuError
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings
from app.db.session import SessionLocal, get_engine
from app.models.image import Image
from app.models.post import Post
from app.services.ai_usage import build_ai_usage_record
from app.services.embedding import (
    EmbeddingServiceError,
    OllamaEmbeddingService,
    build_post_embedding_text,
)
from app.workers.tasks import process_image
from scripts.seed import (
    CATEGORY_SEARCHES,
    EVALUATION_PATH,
    IMAGES_PER_CATEGORY,
    MANIFEST_PATH,
    DatabaseSeedError,
    is_allowed_license,
    seeded_post_id,
    verify_seed_database,
)


logger = logging.getLogger(__name__)
SUPPORTED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
ImageTaskDispatcher = Callable[[str, str], AsyncResult]


def load_seed_manifest(path: Path = MANIFEST_PATH) -> tuple[dict[UUID, str], set[str]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload.get("images") if isinstance(payload, dict) else None
    expected_count = len(CATEGORY_SEARCHES) * IMAGES_PER_CATEGORY
    if not isinstance(entries, list) or len(entries) != expected_count:
        raise ValueError(f"{path} must contain exactly {expected_count} images")

    mime_types: dict[UUID, str] = {}
    filenames: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"{path} contains an invalid image entry")
        image_id = UUID(str(entry.get("id", "")))
        mime_type = entry.get("mime_type")
        filename = entry.get("filename")
        if mime_type not in SUPPORTED_IMAGE_TYPES:
            raise ValueError(f"{path} contains an unsupported image type")
        if not isinstance(filename, str) or not filename:
            raise ValueError(f"{path} contains an image without a filename")
        if image_id in mime_types or filename in filenames:
            raise ValueError(f"{path} contains duplicate image IDs or filenames")
        if not is_allowed_license(str(entry.get("license", ""))):
            raise ValueError(f"{path} contains an unsupported image license")
        mime_types[image_id] = mime_type
        filenames.add(filename)
    return mime_types, filenames


def load_evaluation_posts(path: Path = EVALUATION_PATH) -> list[dict[str, Any]]:
    evaluation = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(evaluation, list) or len(evaluation) < 10:
        raise ValueError(f"{path} must contain at least 10 labeled posts")
    keys: set[str] = set()
    for item in evaluation:
        if not isinstance(item, dict):
            raise ValueError(f"{path} contains an invalid post entry")
        key = item.get("key")
        if not isinstance(key, str) or not key or key in keys:
            raise ValueError(f"{path} contains missing or duplicate post keys")
        if not isinstance(item.get("title"), str) or not item["title"].strip():
            raise ValueError(f"{path} contains a post without a title")
        if not isinstance(item.get("content"), str) or not item["content"].strip():
            raise ValueError(f"{path} contains a post without content")
        if not isinstance(item.get("correct_image"), str):
            raise ValueError(f"{path} contains a post without a correct image")
        keys.add(key)
    return evaluation


def embed_missing_seed_posts(
    db: Session,
    posts: list[Post],
    embedding_service: OllamaEmbeddingService,
) -> int:
    embedded_count = 0
    for post in posts:
        if post.embedding is not None:
            continue
        try:
            result = embedding_service.embed_with_usage(
                build_post_embedding_text(post.title, post.content)
            )
        except EmbeddingServiceError as exc:
            db.add(
                build_ai_usage_record(
                    "post_embedding",
                    embedding_service.model,
                    success=False,
                    post_id=post.id,
                    error=str(exc),
                )
            )
            db.commit()
            raise

        post.embedding = result.vector
        db.add(
            build_ai_usage_record(
                "post_embedding",
                result.model,
                result.usage,
                success=True,
                post_id=post.id,
            )
        )
        db.commit()
        embedded_count += 1
    return embedded_count


def queue_pending_seed_images(
    db: Session,
    images: list[Image],
    mime_types: dict[UUID, str],
    enqueue: ImageTaskDispatcher | None = None,
) -> tuple[list[tuple[UUID, AsyncResult]], int, list[UUID]]:
    dispatcher = enqueue or process_image.delay
    jobs: list[tuple[UUID, AsyncResult]] = []
    skipped_count = 0
    enqueue_failures: list[UUID] = []
    changed = False

    for image in images:
        if image.processing_status == "completed":
            skipped_count += 1
            continue

        mime_type = mime_types.get(image.id)
        if mime_type is None:
            raise ValueError(f"No MIME type is available for seed image {image.id}")
        if not Path(image.storage_path).is_file():
            image.processing_status = "failed"
            image.processing_error = (
                f"Seed image file is missing: {image.storage_path}"
            )
            enqueue_failures.append(image.id)
            changed = True
            continue

        try:
            result = dispatcher(str(image.id), mime_type)
        except (CeleryError, KombuError, RedisError) as exc:
            logger.exception(
                "Could not enqueue seed image-processing task",
                extra={"image_id": str(image.id)},
            )
            image.processing_status = "failed"
            image.processing_error = f"Task enqueue failed: {type(exc).__name__}"
            enqueue_failures.append(image.id)
            changed = True
            continue
        jobs.append((image.id, result))

    if changed:
        db.commit()
    return jobs, skipped_count, enqueue_failures


def wait_for_image_tasks(
    jobs: list[tuple[UUID, AsyncResult]],
    timeout_seconds: float,
) -> tuple[list[UUID], list[tuple[UUID, str]], list[UUID]]:
    succeeded: list[UUID] = []
    failed: list[tuple[UUID, str]] = []
    pending: list[UUID] = []

    for image_id, result in jobs:
        try:
            result.get(timeout=timeout_seconds, propagate=False)
        except CeleryTimeoutError:
            pending.append(image_id)
            continue
        except (CeleryError, KombuError, RedisError):
            logger.exception(
                "Could not retrieve seed image-processing task result",
                extra={"image_id": str(image_id)},
            )
            pending.append(image_id)
            continue

        if result.successful():
            succeeded.append(image_id)
        elif result.failed():
            failed.append((image_id, str(result.result)))
        else:
            pending.append(image_id)
    return succeeded, failed, pending


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Embed labeled seed posts and enqueue existing seed images for "
            "Celery processing."
        )
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=1800.0,
        help="Maximum wait per image task (default: 1800 seconds).",
    )
    args = parser.parse_args()
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be greater than zero")

    settings = get_settings()
    try:
        verify_seed_database(get_engine(), settings.database_url)
        mime_types, filenames = load_seed_manifest()
        evaluation = load_evaluation_posts()
    except (DatabaseSeedError, OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    if any(item["correct_image"] not in filenames for item in evaluation):
        parser.error("Evaluation data references an image missing from the manifest")

    post_ids = [seeded_post_id(item["key"]) for item in evaluation]
    with SessionLocal(bind=get_engine()) as db:
        posts_by_id = {
            post.id: post
            for post in db.scalars(
                select(Post)
                .where(Post.id.in_(post_ids))
                .with_for_update()
            ).all()
        }
        missing_posts = set(post_ids) - set(posts_by_id)
        if missing_posts:
            parser.error(
                "Evaluation posts are missing from the database; run "
                "`python scripts/seed.py` first."
            )

        posts = [posts_by_id[post_id] for post_id in post_ids]
        pending_posts = [post for post in posts if post.embedding is None]
        embedded_count = 0
        if pending_posts:
            try:
                with OllamaEmbeddingService() as embedding_service:
                    embedded_count = embed_missing_seed_posts(
                        db,
                        pending_posts,
                        embedding_service,
                    )
            except EmbeddingServiceError as exc:
                parser.error(f"Could not embed evaluation posts: {exc}")

        images_by_id = {
            image.id: image
            for image in db.scalars(
                select(Image).where(Image.id.in_(list(mime_types)))
            ).all()
        }
        missing_images = set(mime_types) - set(images_by_id)
        if missing_images:
            parser.error(
                "Seed image records are missing from the database; "
                "run `python scripts/seed.py` first."
            )

        images = [images_by_id[image_id] for image_id in mime_types]
        jobs, skipped_images, enqueue_failures = queue_pending_seed_images(
            db,
            images,
            mime_types,
        )

    print(
        f"Embedded {embedded_count} evaluation posts; "
        f"{len(posts) - embedded_count} already had embeddings."
    )
    print(
        f"Queued {len(jobs)} image tasks; completed images skipped: "
        f"{skipped_images}; enqueue failures: {len(enqueue_failures)}."
    )
    succeeded, task_failures, pending = wait_for_image_tasks(
        jobs,
        args.timeout_seconds,
    )
    print(
        f"Image tasks succeeded: {len(succeeded)}; processing failures: "
        f"{len(task_failures)}; still pending: {len(pending)}."
    )

    if enqueue_failures or task_failures or pending:
        for image_id in enqueue_failures:
            print(f"Image {image_id} could not be queued.", file=sys.stderr)
        for image_id, error in task_failures:
            print(f"Image {image_id} failed: {error}", file=sys.stderr)
        if pending:
            print(
                "Some image tasks are still pending; ensure a Celery worker is "
                f"running and rerun this command to check remaining work: {pending}",
                file=sys.stderr,
            )
        raise SystemExit(1)

    print("Seed corpus processing completed.")


if __name__ == "__main__":
    main()
