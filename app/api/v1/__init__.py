from app.api.v1.auth import router as auth_router
from app.api.v1.images import router as images_router
from app.api.v1.posts import router as posts_router

__all__ = ["auth_router", "images_router", "posts_router"]