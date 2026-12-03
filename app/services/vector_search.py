import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.image import Image


@dataclass(frozen=True)
class RankedImage:
    image: Image
    similarity_score: float


class VectorSearchService:
    def search_images(
        self,
        db: Session,
        query_embedding: list[float],
        limit: int = 20,
    ) -> list[RankedImage]:
        dimension = get_settings().embedding_dimension
        if len(query_embedding) != dimension:
            raise ValueError(f"Query embedding must contain exactly {dimension} values")
        if any(not math.isfinite(value) for value in query_embedding):
            raise ValueError("Query embedding values must all be finite")
        if limit < 1:
            raise ValueError("Search limit must be greater than zero")

        distance = Image.embedding.cosine_distance(query_embedding)
        statement = (
            select(Image, (1 - distance).label("similarity_score"))
            .where(
                Image.embedding.is_not(None),
                Image.processing_status == "completed",
            )
            .order_by(distance)
            .limit(limit)
        )
        rows = db.execute(statement).all()
        return [
            RankedImage(image=image, similarity_score=float(score))
            for image, score in rows
        ]
