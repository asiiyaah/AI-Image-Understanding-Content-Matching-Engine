from fastapi import FastAPI

from app.api.v1.auth import router as auth_router
from app.api.v1.images import router as images_router
from app.api.v1.posts import router as posts_router
from app.api.v1.suggestions import router as suggestions_router

app = FastAPI(
    title="AI Image Matching Engine",
    version="0.1.0",
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(images_router, prefix="/api/v1")
app.include_router(posts_router, prefix="/api/v1")
app.include_router(suggestions_router, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok"}