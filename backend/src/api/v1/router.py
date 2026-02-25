from fastapi import APIRouter
from src.api.v1.endpoints import models
from src.api.v1.endpoints import settings as settings_endpoint
from src.api.v1.endpoints import video

api_router = APIRouter()

api_router.include_router(video.router, prefix="/video", tags=["video"])
api_router.include_router(models.router, prefix="/models", tags=["models"])
api_router.include_router(
    settings_endpoint.router, prefix="/settings", tags=["settings"]
)
