from collections.abc import Mapping
from decimal import Decimal
from uuid import UUID

from app.models.ai_usage import AIUsage


def build_ai_usage_record(
    operation: str,
    model: str,
    usage: Mapping[str, object] | None = None,
    *,
    success: bool,
    image_id: UUID | None = None,
    post_id: UUID | None = None,
    error: str | None = None,
) -> AIUsage:
    usage_details: dict[str, object] = dict(usage or {})
    if image_id is not None:
        usage_details["image_id"] = str(image_id)
    if post_id is not None:
        usage_details["post_id"] = str(post_id)
    if error is not None:
        usage_details["error"] = error

    return AIUsage(
        operation=operation,
        model=model,
        usage=usage_details,
        estimated_cost=Decimal("0"),
        success=success,
    )
