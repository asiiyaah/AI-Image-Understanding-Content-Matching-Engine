from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.post import Post
from app.schemas.post import PostCreate, PostResponse
from app.services.embedding import LocalHashEmbeddingService


router = APIRouter(prefix="/posts", tags=["posts"])


@router.post("", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
def create_post(
    payload: PostCreate,
    db: Session = Depends(get_db),
    _: object = Depends(require_roles("admin", "reviewer", "user")),
) -> Post:
    post = Post(
        title=payload.title,
        content=payload.content,
    )
    post.embedding = LocalHashEmbeddingService().embed(
        f"{payload.title}\n{payload.content}"
    )
    db.add(post)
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
