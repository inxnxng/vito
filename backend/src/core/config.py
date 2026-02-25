import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_BASE_DIR = Path(os.getenv("BASE_DIR", "/app"))
if not _DEFAULT_BASE_DIR.exists():
    _DEFAULT_BASE_DIR = Path.cwd()

_DEFAULT_USER_SETTINGS_PATH = (
    Path("/app/shared/user_settings.json")
    if Path("/app/shared").exists()
    else Path("backend/data/user_settings.json")
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    PROJECT_NAME: str = "Vito Backend"
    API_V1_STR: str = "/api/v1"
    USER_SETTINGS_PATH: Path = Path(
        os.getenv("USER_SETTINGS_PATH", str(_DEFAULT_USER_SETTINGS_PATH))
    )
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND: str = os.getenv(
        "CELERY_RESULT_BACKEND", "redis://localhost:6379/0"
    )
    DB_URL: str = os.getenv("DB_URL", "sqlite:///./vito.db")
    OUTPUT_DIR: Path = Path(os.getenv("OUTPUT_DIR", str(_DEFAULT_BASE_DIR / "output")))
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", str(_DEFAULT_BASE_DIR / "temp_videos"))


settings = Settings()
