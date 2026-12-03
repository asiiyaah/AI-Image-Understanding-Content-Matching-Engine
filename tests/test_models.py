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
            "subject", "category", "attributes", "caption", "confidence",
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
