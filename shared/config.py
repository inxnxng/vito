import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_BASE_DIR = Path(os.getenv("BASE_DIR", "/app"))
if not _DEFAULT_BASE_DIR.exists():
    _DEFAULT_BASE_DIR = Path.cwd()

_DEFAULT_OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", str(_DEFAULT_BASE_DIR / "output")))
_DEFAULT_SHARED_DIR = Path(os.getenv("SHARED_DIR", str(_DEFAULT_BASE_DIR / "shared")))
_DEFAULT_STATE_DIR = Path(os.getenv("STATE_DIR", str(_DEFAULT_SHARED_DIR / "state")))


class SharedSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Paths
    BASE_DIR: Path = _DEFAULT_BASE_DIR
    OUTPUT_DIR: Path = _DEFAULT_OUTPUT_DIR
    SHARED_DIR: Path = _DEFAULT_SHARED_DIR
    STATE_DIR: Path = _DEFAULT_STATE_DIR

    # Services
    OLLAMA_URL: str = "http://host.docker.internal:11434"

    # Defaults
    DEFAULT_MODEL: str = "llama3"
    DEFAULT_MIN_DURATION: int = 30
    DEFAULT_TARGET_PCT: float = 0.33


settings = SharedSettings()
