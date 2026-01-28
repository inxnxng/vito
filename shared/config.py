from pathlib import Path

from pydantic_settings import BaseSettings


class SharedSettings(BaseSettings):
    # Paths
    BASE_DIR: Path = Path("/app")
    OUTPUT_DIR: Path = BASE_DIR / "output"
    SHARED_DIR: Path = BASE_DIR / "shared"
    STATE_DIR: Path = SHARED_DIR / "state"

    # Services
    OLLAMA_URL: str = "http://host.docker.internal:11434"

    # Defaults
    DEFAULT_MODEL: str = "llama3"
    DEFAULT_MIN_DURATION: int = 30
    DEFAULT_TARGET_PCT: float = 0.33

    class Config:
        env_file = ".env"


settings = SharedSettings()
