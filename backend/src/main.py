import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from src.api.v1.endpoints import models, settings, video
from src.core.config import settings

app = FastAPI(title=settings.PROJECT_NAME)

# --- Static File Mounting (Docker vs Local) ---
# 1. Output Directory
output_dir = "/app/output"
if not os.path.exists(output_dir):
    # Fallback for local execution: assuming 'output' folder in project root
    # Adjust based on where main.py is run from.
    # If running from backend/src, root is ../../
    # If running from project root, it is ./output
    possible_local = os.path.abspath(os.path.join(os.getcwd(), "output"))
    if not os.path.exists(possible_local):
        # Try going up levels if in src
        possible_local = os.path.abspath(os.path.join(os.getcwd(), "../../output"))

    if os.path.exists(possible_local):
        output_dir = possible_local
    else:
        os.makedirs("output", exist_ok=True)
        output_dir = "output"

app.mount("/outputs", StaticFiles(directory=output_dir), name="outputs")

# 2. Upload Directory (for original videos)
upload_dir = settings.UPLOAD_DIR
if not os.path.exists(upload_dir):
    # Fallback for local
    possible_local = os.path.abspath(os.path.join(os.getcwd(), "temp_videos"))
    if not os.path.exists(possible_local):
        possible_local = os.path.abspath(os.path.join(os.getcwd(), "../../temp_videos"))

    if os.path.exists(possible_local):
        upload_dir = possible_local

if os.path.exists(upload_dir):
    app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")


app.include_router(video.router, prefix="/api/v1/video", tags=["video"])
app.include_router(models.router, prefix="/api/v1/models", tags=["models"])


@app.get("/")
def read_root():
    return {"message": f"Welcome to {settings.PROJECT_NAME}"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
