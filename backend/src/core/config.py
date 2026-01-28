import os
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "Vito Backend"
    API_V1_STR: str = "/api/v1"
    USER_SETTINGS_PATH: Path = Path("backend/data/user_settings.json")
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND: str = os.getenv(
        "CELERY_RESULT_BACKEND", "redis://localhost:6379/0"
    )
    DB_URL: str = os.getenv("DB_URL", "sqlite:///./vito.db")
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "/app/temp_videos")


settings = Settings()
