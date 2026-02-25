import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from src.api.v1.router import api_router
from src.core.config import settings as app_settings

app = FastAPI(title=app_settings.PROJECT_NAME)


def _resolve_dir(preferred: str, local_fallbacks: list[str]) -> str:
    if preferred and os.path.exists(preferred):
        return preferred

    for rel in local_fallbacks:
        candidate = os.path.abspath(os.path.join(os.getcwd(), rel))
        if os.path.exists(candidate):
            return candidate

    os.makedirs(local_fallbacks[0], exist_ok=True)
    return local_fallbacks[0]


# --- Static File Mounting (Docker vs Local) ---
# 1. Output Directory
output_dir = _resolve_dir(
    str(app_settings.OUTPUT_DIR),
    local_fallbacks=["output", "../../output"],
)

app.mount("/outputs", StaticFiles(directory=output_dir), name="outputs")

# 2. Upload Directory (for original videos)
upload_dir = _resolve_dir(
    app_settings.UPLOAD_DIR,
    local_fallbacks=["temp_videos", "../../temp_videos"],
)
app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")

app.include_router(api_router, prefix=app_settings.API_V1_STR)


@app.get("/")
def read_root():
    return {"message": f"Welcome to {app_settings.PROJECT_NAME}"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
