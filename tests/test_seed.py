import json
from pathlib import Path
from urllib.parse import parse_qs
from uuid import NAMESPACE_URL, uuid5

import httpx
import pytest

from scripts.seed import (
    CATEGORY_SEARCHES,
    EVALUATION_PATH,
    IMAGES_PER_CATEGORY,
    DatabaseSeedError,
    download_seed_images,
    is_allowed_license,
    seed_database,
    verify_seed_database,
)


JPEG_BYTES = b"\xff\xd8\xffseed-image-bytes"


def test_seed_corpus_and_labels_meet_minimum_size() -> None:
    evaluation = json.loads(EVALUATION_PATH.read_text(encoding="utf-8"))

    assert len(CATEGORY_SEARCHES) >= 4
    assert IMAGES_PER_CATEGORY >= 10
    assert len(CATEGORY_SEARCHES) * IMAGES_PER_CATEGORY >= 40
    assert len(evaluation) >= 10


def test_seed_database_preflight_reports_credentials_without_leaking_password() -> None:
    class UnreachableEngine:
        def connect(self):
            from sqlalchemy.exc import OperationalError

            raise OperationalError("connect", {}, RuntimeError("authentication failed"))

    with pytest.raises(DatabaseSeedError) as exc_info:
        verify_seed_database(
            UnreachableEngine(),
            "postgresql+psycopg://postgres:private-password@localhost:5432/image_matching",
        )

    message = str(exc_info.value)
    assert "stored database password" in message
    assert "private-password" not in message


def test_seed_database_preflight_requires_migrations() -> None:
    from sqlalchemy import create_engine

    engine = create_engine("sqlite://")
    try:
        with pytest.raises(DatabaseSeedError, match="alembic upgrade head"):
            verify_seed_database(engine, "sqlite://")
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("license_name", "allowed"),
    [
        ("CC0 1.0", True),
        ("Public domain", True),
        ("CC BY 4.0", True),
        ("CC BY-SA 4.0", True),
        ("CC BY-NC 4.0", False),
        ("All rights reserved", False),
    ],
)
def test_seed_accepts_only_permissive_licenses(
    license_name: str,
    allowed: bool,
) -> None:
    assert is_allowed_license(license_name) is allowed


def test_seed_downloads_license_checked_corpus_and_pins_manifest(tmp_path: Path) -> None:
    api_calls = []
    image_calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "commons.wikimedia.org":
            query = parse_qs(request.url.query.decode())["gsrsearch"][0]
            category, _ = next(
                item for item in CATEGORY_SEARCHES if item[1] in query
            )
            api_calls.append(category)
            return httpx.Response(
                200,
                json={
                    "query": {
                        "pages": [
                            {
                                "title": f"File:{category}-animal.jpg",
                                "imageinfo": [
                                    {
                                        "mime": "image/jpeg",
                                        "thumbmime": "image/jpeg",
                                        "thumburl": f"https://images.test/{category}.jpg",
                                        "extmetadata": {
                                            "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                            "LicenseUrl": {
                                                "value": "https://creativecommons.org/licenses/by-sa/4.0/"
                                            },
                                            "Artist": {"value": "<a>Demo Artist</a>"},
                                        },
                                    }
                                ],
                            }
                        ]
                    }
                },
            )
        image_calls.append(str(request.url))
        return httpx.Response(
            200,
            content=JPEG_BYTES,
            headers={"content-type": "image/jpeg"},
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        entries = download_seed_images(
            client,
            image_directory=tmp_path / "images",
            manifest_path=tmp_path / "manifest.json",
            per_category=1,
        )

    assert len(entries) == len(CATEGORY_SEARCHES)
    assert set(api_calls) == {category for category, _ in CATEGORY_SEARCHES}
    assert all(Path(entry["local_path"]).is_file() for entry in entries)
    assert all(entry["license"] == "CC BY-SA 4.0" for entry in entries)
    assert all(entry["artist"] == "Demo Artist" for entry in entries)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["images"]) == len(CATEGORY_SEARCHES)
    assert len(image_calls) == len(CATEGORY_SEARCHES)

    def unexpected_request(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"Cached seed unexpectedly made a request: {request.url}")

    with httpx.Client(transport=httpx.MockTransport(unexpected_request)) as client:
        cached_entries = download_seed_images(
            client,
            image_directory=tmp_path / "images",
            manifest_path=tmp_path / "manifest.json",
            per_category=1,
        )
    assert len(cached_entries) == len(entries)


class FakeSession:
    def __init__(self) -> None:
        self.records: dict[tuple[type, object], object] = {}
        self.pending: list[object] = []
        self.commit_count = 0

    def scalar(self, statement):
        model = statement.column_descriptions[0]["entity"]
        record_id = statement._where_criteria[0].right.value
        return self.records.get((model, record_id))

    def add(self, instance) -> None:
        self.pending.append(instance)

    def commit(self) -> None:
        for instance in self.pending:
            self.records[(type(instance), instance.id)] = instance
        self.pending.clear()
        self.commit_count += 1


def test_database_seeding_is_idempotent_and_preserves_labeled_targets(
    tmp_path: Path,
) -> None:
    evaluation = json.loads(EVALUATION_PATH.read_text(encoding="utf-8"))
    filenames = {item["correct_image"] for item in evaluation}
    entries = [
        {
            "id": str(uuid5(NAMESPACE_URL, f"seed:{filename}")),
            "filename": filename,
            "local_path": str(tmp_path / filename),
        }
        for filename in filenames
    ]
    db = FakeSession()

    first = seed_database(db, entries)
    second = seed_database(db, entries)

    assert first == (len(entries), len(evaluation))
    assert second == (0, 0)
    assert db.commit_count == 2
