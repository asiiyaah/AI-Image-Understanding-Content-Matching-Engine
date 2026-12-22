import importlib.util
from pathlib import Path

from sqlalchemy import inspect

from app.models.ai_usage import AIUsage
from app.models.image import Image
from app.models.post import Post
from app.models.suggestion import Suggestion
from app.models.user import User


def test_core_models_are_registered() -> None:
    assert User.__table__.name == "users"
    assert Image.__table__.name == "images"
    assert Post.__table__.name == "posts"
    assert Suggestion.__table__.name == "suggestions"
    assert AIUsage.__table__.name == "ai_usage"


def test_required_model_columns_exist() -> None:
    required = {
        "users": {"id", "email", "password_hash", "role"},
        "images": {
            "id", "filename", "storage_path", "processing_status",
            "subject", "category", "activity", "environment", "interactions",
            "attributes", "caption", "confidence",
            "embedding", "processing_error",
        },
        "posts": {"id", "title", "content", "embedding"},
        "suggestions": {
            "id", "post_id", "image_id", "similarity_score",
            "guard_decision", "rejection_reason", "review_status",
        },
        "ai_usage": {"id", "operation", "model", "usage", "estimated_cost", "timestamp", "success"},
    }

    for table_name, column_names in required.items():
        table = inspect(User.metadata).tables[table_name]
        assert column_names.issubset({column.name for column in table.columns})

    images_table = inspect(User.metadata).tables["images"]
    for nullable_col in ("activity", "environment", "interactions"):
        assert images_table.columns[nullable_col].nullable is True


def test_structured_facets_migration_structure(monkeypatch) -> None:
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "7b4e9d2c1a8f_add_image_structured_facets.py"
    )
    spec = importlib.util.spec_from_file_location("migration_facets", migration_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.revision == "7b4e9d2c1a8f"
    assert module.down_revision == "c193d84aa6c1"

    added: list[tuple[str, str, bool]] = []
    dropped: list[tuple[str, str]] = []
    monkeypatch.setattr(
        module.op,
        "add_column",
        lambda table, col: added.append((table, col.name, bool(col.nullable))),
    )
    monkeypatch.setattr(
        module.op,
        "drop_column",
        lambda table, col_name: dropped.append((table, col_name)),
    )

    module.upgrade()
    assert added == [
        ("images", "activity", True),
        ("images", "environment", True),
        ("images", "interactions", True),
    ]

    module.downgrade()
    assert dropped == [
        ("images", "interactions"),
        ("images", "environment"),
        ("images", "activity"),
    ]
