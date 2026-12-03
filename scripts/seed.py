import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote
from uuid import NAMESPACE_URL, UUID, uuid5

import httpx
from sqlalchemy import Engine, inspect, select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings
from app.db.session import SessionLocal, get_engine
from app.models.image import Image
from app.models.post import Post


COMMONS_API_URL = "https://commons.wikimedia.org/w/api.php"
COMMONS_USER_AGENT = (
    "FlyRankCapstone/1.0 "
    "(https://github.com/asiiyaah/AI-Image-Understanding-Content-Matching-Engine)"
)
DATA_DIRECTORY = PROJECT_ROOT / "seed_data"
DEFAULT_IMAGE_DIRECTORY = DATA_DIRECTORY / "images"
MANIFEST_PATH = DATA_DIRECTORY / "manifest.json"
EVALUATION_PATH = DATA_DIRECTORY / "evaluation.json"
IMAGES_PER_CATEGORY = 10
MAX_IMAGE_BYTES = 10 * 1024 * 1024
CATEGORY_SEARCHES = (
    ("red_fox", "red fox"),
    ("wolf", "gray wolf"),
    ("dog", "domestic dog"),
    ("bear", "bear"),
)
ALLOWED_MIME_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


class DatabaseSeedError(RuntimeError):
    pass


def verify_seed_database(engine: Engine, database_url: str) -> None:
    try:
        with engine.connect() as connection:
            table_names = set(inspect(connection).get_table_names())
    except OperationalError:
        safe_url = make_url(database_url).render_as_string(hide_password=True)
        raise DatabaseSeedError(
            f"Cannot connect to PostgreSQL at {safe_url}. Check DATABASE_URL and "
            "the stored database password. Updating POSTGRES_PASSWORD in Compose "
            "does not change credentials in an already initialized volume."
        ) from None

    missing_tables = {"images", "posts"} - table_names
    if missing_tables:
        raise DatabaseSeedError(
            "Database schema is missing required tables. Run `alembic upgrade head` "
            "before seeding."
        )


def is_allowed_license(license_name: str) -> bool:
    normalized = " ".join(license_name.lower().split())
    if normalized in {"cc0", "cc0 1.0", "public domain"}:
        return True
    return re.fullmatch(r"cc by(?:-sa)? [0-9]+(?:\.[0-9]+)*", normalized) is not None


def _plain_text(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("value", "")
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", str(value)))).strip()


def _page_list(payload: dict[str, Any]) -> list[dict[str, Any]]:
    pages = payload.get("query", {}).get("pages", [])
    if isinstance(pages, dict):
        return list(pages.values())
    if isinstance(pages, list):
        return pages
    return []


def _commons_entry(
    page: dict[str, Any],
    category: str,
    ordinal: int,
) -> dict[str, Any] | None:
    image_info = page.get("imageinfo")
    if not isinstance(image_info, list) or not image_info:
        return None

    info = image_info[0]
    mime_type = info.get("thumbmime") or info.get("mime")
    extension = ALLOWED_MIME_EXTENSIONS.get(mime_type)
    if extension is None:
        return None

    metadata = info.get("extmetadata", {})
    license_name = _plain_text(metadata.get("LicenseShortName"))
    if not is_allowed_license(license_name):
        return None

    title = str(page.get("title", "")).strip()
    image_url = info.get("thumburl") or info.get("url")
    if not title or not isinstance(image_url, str):
        return None

    page_url = (
        "https://commons.wikimedia.org/wiki/"
        + quote(title.replace(" ", "_"), safe=":_()")
    )
    return {
        "id": str(uuid5(NAMESPACE_URL, f"wikimedia-commons:{title}")),
        "category_key": category,
        "filename": f"{category}-{ordinal:02d}{extension}",
        "page_title": title,
        "page_url": page_url,
        "image_url": image_url,
        "mime_type": mime_type,
        "license": license_name,
        "license_url": _plain_text(metadata.get("LicenseUrl")),
        "artist": _plain_text(metadata.get("Artist")),
    }


def _search_category(
    client: httpx.Client,
    category: str,
    query: str,
    count: int,
    seen_titles: set[str],
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {
        "action": "query",
        "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}",
        "gsrnamespace": 6,
        "gsrlimit": 50,
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": 512,
        "format": "json",
        "formatversion": 2,
    }
    entries: list[dict[str, Any]] = []

    while len(entries) < count:
        response = client.get(COMMONS_API_URL, params=params)
        response.raise_for_status()
        payload = response.json()
        for page in _page_list(payload):
            title = str(page.get("title", "")).strip()
            if not title or title in seen_titles:
                continue
            entry = _commons_entry(page, category, len(entries) + 1)
            if entry is not None:
                entries.append(entry)
                seen_titles.add(title)
                if len(entries) == count:
                    break

        continuation = payload.get("continue")
        if len(entries) >= count or not isinstance(continuation, dict):
            break
        params.update(continuation)

    if len(entries) != count:
        raise RuntimeError(
            f"Wikimedia Commons returned {len(entries)} licensed images for "
            f"{category}; expected {count}. Retry later or review the source query."
        )
    return entries


def _load_manifest(path: Path, expected_count: int) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload.get("images") if isinstance(payload, dict) else None
    if not isinstance(entries, list) or len(entries) != expected_count:
        raise ValueError(f"{path} does not contain the expected {expected_count} images")
    for entry in entries:
        if not is_allowed_license(str(entry.get("license", ""))):
            raise ValueError(f"Manifest contains an unsupported license: {entry.get('license')}")
    return entries


def _write_manifest(path: Path, entries: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(
            {"source": "Wikimedia Commons", "images": entries},
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def seeded_post_id(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"flyrank-seed-post:{key}")


def _download_image(
    client: httpx.Client,
    entry: dict[str, Any],
    output_directory: Path,
) -> Path:
    path = output_directory / entry["filename"]
    if path.is_file():
        cached_content = path.read_bytes()
        if (
            0 < len(cached_content) <= MAX_IMAGE_BYTES
            and _has_valid_image_signature(cached_content, entry["mime_type"])
        ):
            return path

    response = client.get(entry["image_url"])
    response.raise_for_status()
    content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
    if content_type != entry["mime_type"]:
        raise RuntimeError(
            f"Commons image {entry['page_title']} has unsupported content type {content_type!r}"
        )
    if len(response.content) > MAX_IMAGE_BYTES:
        raise RuntimeError(f"Commons image {entry['page_title']} exceeds 10 MiB")
    if not response.content:
        raise RuntimeError(f"Commons returned an empty image for {entry['page_title']}")
    if not _has_valid_image_signature(response.content, content_type):
        raise RuntimeError(f"Commons returned invalid image data for {entry['page_title']}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response.content)
    return path


def _has_valid_image_signature(content: bytes, mime_type: str) -> bool:
    if mime_type == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if mime_type == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if mime_type == "image/webp":
        return content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    return False


def download_seed_images(
    client: httpx.Client,
    image_directory: Path = DEFAULT_IMAGE_DIRECTORY,
    manifest_path: Path = MANIFEST_PATH,
    refresh: bool = False,
    per_category: int = IMAGES_PER_CATEGORY,
) -> list[dict[str, Any]]:
    if per_category < 1:
        raise ValueError("per_category must be at least one")
    expected_count = len(CATEGORY_SEARCHES) * per_category
    if manifest_path.exists() and not refresh:
        entries = _load_manifest(manifest_path, expected_count)
    else:
        seen_titles: set[str] = set()
        entries = []
        for category, query in CATEGORY_SEARCHES:
            entries.extend(
                _search_category(client, category, query, per_category, seen_titles)
            )
        _write_manifest(manifest_path, entries)

    for entry in entries:
        entry["local_path"] = str(_download_image(client, entry, image_directory).resolve())
    return entries


def seed_database(
    db: Session,
    entries: list[dict[str, Any]],
    evaluation_path: Path = EVALUATION_PATH,
) -> tuple[int, int]:
    image_ids_by_filename: dict[str, UUID] = {}
    new_images = 0
    for entry in entries:
        image_id = UUID(entry["id"])
        image_ids_by_filename[entry["filename"]] = image_id
        image = db.scalar(select(Image).where(Image.id == image_id))
        if image is None:
            image = Image(
                id=image_id,
                filename=entry["filename"],
                storage_path=entry["local_path"],
                processing_status="queued",
            )
            db.add(image)
            new_images += 1
        else:
            image.storage_path = entry["local_path"]

    evaluation = json.loads(evaluation_path.read_text(encoding="utf-8"))
    if not isinstance(evaluation, list) or len(evaluation) < 10:
        raise ValueError("Evaluation data must contain at least 10 labeled posts")
    new_posts = 0
    for item in evaluation:
        if item["correct_image"] not in image_ids_by_filename:
            raise ValueError(
                f"Evaluation post {item['key']} references missing image "
                f"{item['correct_image']}"
            )
        post_id = seeded_post_id(item["key"])
        post = db.scalar(select(Post).where(Post.id == post_id))
        if post is None:
            db.add(
                Post(
                    id=post_id,
                    title=item["title"],
                    content=item["content"],
                )
            )
            new_posts += 1

    db.commit()
    return new_images, new_posts


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download a licensed Wikimedia Commons corpus and seed database records."
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Search Commons again instead of reusing the pinned manifest.",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Download and manifest images without inserting database records.",
    )
    args = parser.parse_args()

    if not args.download_only:
        settings = get_settings()
        try:
            verify_seed_database(get_engine(), settings.database_url)
        except DatabaseSeedError as exc:
            parser.error(str(exc))

    with httpx.Client(
        headers={"User-Agent": COMMONS_USER_AGENT},
        timeout=30.0,
        follow_redirects=True,
    ) as client:
        entries = download_seed_images(client, refresh=args.refresh)

    if args.download_only:
        print(f"Downloaded {len(entries)} licensed images to {DEFAULT_IMAGE_DIRECTORY}")
        return

    with SessionLocal(bind=get_engine()) as db:
        image_count, post_count = seed_database(db, entries)
    print(
        f"Downloaded {len(entries)} licensed images; inserted "
        f"{image_count} queued image records and {post_count} evaluation posts."
    )


if __name__ == "__main__":
    main()
