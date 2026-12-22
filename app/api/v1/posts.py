from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.post import Post
from app.schemas.post import PostCreate, PostImageMatchesResponse, PostResponse
from app.services.ai_usage import build_ai_usage_record
from app.services.embedding import (
    EmbeddingServiceError,
    OllamaEmbeddingService,
    build_post_embedding_text,
)
from app.services.matching import MatchingService


router = APIRouter(prefix="/posts", tags=["posts"])


@router.post("", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
def create_post(
    payload: PostCreate,
    db: Session = Depends(get_db),
    _: object = Depends(require_roles("admin", "reviewer", "user")),
) -> Post:
    if not payload.title.strip() and not payload.content.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Post title and content cannot both be blank",
        )
    post_text = build_post_embedding_text(payload.title, payload.content)

    post = Post(
        id=uuid4(),
        title=payload.title,
        content=payload.content,
    )
    embedding_service = OllamaEmbeddingService()
    try:
        with embedding_service:
            result = embedding_service.embed_with_usage(post_text)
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
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Embedding service is unavailable; the post was not created",
        ) from exc

    post.embedding = result.vector
    db.add(post)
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
    db.refresh(post)
    return post


@router.get("/{post_id}", response_model=PostResponse)
def get_post(
    post_id: UUID,
    db: Session = Depends(get_db),
    _: object = Depends(require_roles("admin", "reviewer", "user")),
) -> Post:
    post = db.scalar(select(Post).where(Post.id == post_id))
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found",
        )
    return post


@router.get("/{post_id}/images", response_model=PostImageMatchesResponse)
def get_post_images(
    post_id: UUID,
    limit: int = 20,
    db: Session = Depends(get_db),
    _: object = Depends(require_roles("admin", "reviewer", "user")),
) -> PostImageMatchesResponse:
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Limit must be between 1 and 100",
        )

    post = db.scalar(select(Post).where(Post.id == post_id))
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found",
        )

    result = MatchingService().match_post(db, post, limit=limit)
    return PostImageMatchesResponse(
        decision=result.decision.value,
        reason=result.reason,
        results=result.suggestions,
    )
