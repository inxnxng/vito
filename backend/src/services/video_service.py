import os
import shutil
import uuid
from http import HTTPStatus

import yt_dlp
from celery import Celery
from fastapi import HTTPException, UploadFile
from src.core.config import settings as app_settings

from shared.utils.state_manager import task_state_manager

# Initialize a simple Celery client for sending tasks
celery_client = Celery(
    "vito_backend",
    broker=app_settings.CELERY_BROKER_URL,
    backend=app_settings.CELERY_RESULT_BACKEND,
)


class VideoService:
    def __init__(self):
        self.upload_dir = app_settings.UPLOAD_DIR
        os.makedirs(self.upload_dir, exist_ok=True)

    def _build_ydl_opts(self, output_template: str) -> dict:
        ydl_opts: dict = {
            "outtmpl": output_template,
            "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "noplaylist": True,
            "quiet": True,
            "http_headers": {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/58.0.3029.110 Safari/537.36"
                )
            },
        }

        cookies_file = os.getenv("YTDLP_COOKIES_FILE")
        if cookies_file:
            # yt-dlp expects Netscape cookies.txt
            if os.path.exists(cookies_file):
                ydl_opts["cookiefile"] = cookies_file
            else:
                raise HTTPException(
                    status_code=HTTPStatus.BAD_REQUEST,
                    detail=(
                        "YTDLP_COOKIES_FILE is set but file not found. "
                        f"Path: {cookies_file}"
                    ),
                )

        return ydl_opts

    async def save_video(self, file: UploadFile) -> str:
        """
        Saves the uploaded video file to the shared volume.
        Returns the absolute file path.
        """
        try:
            # Generate unique filename
            file_ext = os.path.splitext(file.filename)[1]
            if not file_ext:
                file_ext = ".mp4"  # Default

            unique_name = f"{uuid.uuid4()}{file_ext}"
            file_path = os.path.join(self.upload_dir, unique_name)

            # Save file
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            return file_path
        except Exception as e:
            raise HTTPException(
                status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
                detail=f"Failed to save video: {str(e)}",
            )

    def download_from_url(self, url: str) -> str:
        """
        Downloads video from a given URL using yt-dlp.
        Returns the absolute file path.
        """
        try:
            unique_name = f"{uuid.uuid4()}"
            output_template = os.path.join(self.upload_dir, f"{unique_name}.%(ext)s")

            ydl_opts = self._build_ydl_opts(output_template)

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                filename = ydl.prepare_filename(info)
                return filename

        except Exception as e:
            msg = str(e)
            if "Sign in to confirm you’re not a bot" in msg or "not a bot" in msg:
                raise HTTPException(
                    status_code=HTTPStatus.BAD_REQUEST,
                    detail=(
                        "YouTube 다운로드가 차단되었습니다(봇 확인/로그인 필요). "
                        "해결 방법: (1) 직접 MP4 URL을 사용하거나, "
                        "(2) 브라우저에서 export한 cookies.txt를 준비한 뒤 "
                        "환경변수 YTDLP_COOKIES_FILE로 경로를 지정해 주세요."
                    ),
                )
            raise HTTPException(
                status_code=HTTPStatus.BAD_REQUEST,
                detail=f"Failed to download from URL: {msg}",
            )

    def trigger_processing(
        self, file_path: str, options: dict = None, source_info: dict = None
    ) -> str:
        """
        Triggers the Celery task for video processing.
        Returns the Task ID.
        """
        try:
            # task_name must match the one defined in worker
            # NOTE: We force a specific task_id to match our state manager if needed,
            # but usually Celery generates one.
            # Strategy: Let Celery generate ID -> Init State with that ID.

            # Send task
            task = celery_client.send_task(
                "process_video_task", args=[file_path, options]
            )
            task_id = str(task.id)

            # Init State in File Store
            task_state_manager.init_task(
                task_id,
                metadata={
                    "file_path": file_path,
                    "options": options,
                    "source": source_info or {},
                },
            )

            return task_id
        except Exception as e:
            raise HTTPException(
                status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
                detail=f"Failed to queue task: {str(e)}",
            )

    def cancel_task(self, task_id: str):
        """
        Cancels a running Celery task.
        """
        try:
            # Revoke task (terminate=True sends signal to kill the worker process for this task)
            celery_client.control.revoke(task_id, terminate=True)

            # Update state manually to cancelled
            task_state_manager.update_state(
                task_id, {"status": "cancelled", "error": "Cancelled by user"}
            )

            return True
        except Exception as e:
            raise HTTPException(
                status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
                detail=f"Failed to cancel task: {str(e)}",
            )


video_service = VideoService()
