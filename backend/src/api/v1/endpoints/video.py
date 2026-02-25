import json
import os
from http import HTTPStatus
from typing import Literal

from celery.result import AsyncResult
from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from src.core.config import settings as app_settings
from src.services.subtitle_service import correct_transcript_with_ollama, segments_to_srt
from src.services.video_service import celery_client, video_service

from shared.config import settings as shared_settings
from shared.schemas.video import (
    ProcessingStatus,
    TaskResult,
    VideoUploadResponse,
    VideoUrlRequest,
)
from shared.user_settings import user_settings
from shared.utils.state_manager import task_state_manager

router = APIRouter()


@router.post("/upload", response_model=VideoUploadResponse)
async def upload_video(file: UploadFile = File(...), options: str = Form("{}")):
    """
    Upload a video file and start processing.
    """
    if file.content_type and not file.content_type.startswith("video/"):
        raise HTTPException(
            status_code=HTTPStatus.BAD_REQUEST, detail="File must be a video."
        )

    try:
        process_options = json.loads(options)
    except Exception:
        process_options = {}

    # 1. Save Video
    file_path = await video_service.save_video(file)

    # 2. Trigger Processing
    task_id = video_service.trigger_processing(
        file_path,
        process_options,
        source_info={"type": "file", "filename": file.filename},
    )

    return VideoUploadResponse(
        task_id=task_id,
        filename=file.filename,
        message="Video uploaded and processing started.",
    )


@router.post("/upload-url", response_model=VideoUploadResponse)
async def upload_video_url(request: VideoUrlRequest = Body(...)):
    """
    Provide a URL (YouTube, direct link) to process.
    """
    # 1. Download Video
    try:
        file_path = video_service.download_from_url(request.url)
    except Exception as e:
        raise HTTPException(status_code=HTTPStatus.BAD_REQUEST, detail=str(e))

    # 2. Trigger Processing
    options_dict = request.options.dict() if request.options else {}
    task_id = video_service.trigger_processing(
        file_path, options_dict, source_info={"type": "url", "url": request.url}
    )

    return VideoUploadResponse(
        task_id=task_id,
        filename=request.url,
        message="Video downloaded from URL and processing started.",
    )


@router.post("/download-url")
async def download_video_url(request: VideoUrlRequest = Body(...)):
    """
    Provide a URL and get the video file back.
    """
    try:
        file_path = video_service.download_from_url(request.url)
        filename = os.path.basename(file_path)
        return FileResponse(
            path=file_path, media_type="application/octet-stream", filename=filename
        )
    except Exception as e:
        raise HTTPException(status_code=HTTPStatus.BAD_REQUEST, detail=str(e))


@router.post("/subtitles/correct/{task_id}")
def correct_subtitles(task_id: str):
    """
    AI-correct subtitle transcript text (keeps timestamps) and generates a corrected SRT.
    """
    state = task_state_manager.get_state(task_id)
    if not state:
        raise HTTPException(status_code=HTTPStatus.NOT_FOUND, detail="Task not found")

    transcript = state.get("transcript") or []
    if not transcript:
        raise HTTPException(
            status_code=HTTPStatus.BAD_REQUEST,
            detail="No transcript found for this task.",
        )

    options = (state.get("metadata") or {}).get("options") or {}
    language_hint = options.get("language")

    model_name = user_settings.get_setting("llm_model", shared_settings.DEFAULT_MODEL)
    corrected = correct_transcript_with_ollama(
        transcript,
        ollama_url=shared_settings.OLLAMA_URL,
        model_name=model_name,
        language_hint=language_hint,
    )

    # Write corrected SRT to output dir
    os.makedirs(app_settings.OUTPUT_DIR, exist_ok=True)
    corrected_name = f"{task_id}_corrected.srt"
    corrected_path = app_settings.OUTPUT_DIR / corrected_name
    corrected_path.write_text(segments_to_srt(corrected), encoding="utf-8")

    # Update state
    output_files = (
        state.get("output_files")
        or state.get("metadata", {}).get("output_files")
        or []
    )
    corrected_rel = f"/outputs/{corrected_name}"
    if corrected_rel not in output_files:
        output_files.append(corrected_rel)

    task_state_manager.update_state(
        task_id,
        {
            "transcript_corrected": corrected,
            "output_files": output_files,
        },
    )
    task_state_manager.add_log(
        task_id, f"Subtitle AI correction completed using {model_name}."
    )

    return {
        "status": "success",
        "model_name": model_name,
        "corrected_srt": corrected_rel,
        "segments": len(corrected),
    }


class SubtitleUpdateRequest(BaseModel):
    target: Literal["original", "corrected"] = "original"
    texts: list[str]


@router.post("/subtitles/update/{task_id}")
def update_subtitles(task_id: str, request: SubtitleUpdateRequest = Body(...)):
    """
    Update subtitle texts line-by-line (keeps timestamps) and regenerates the SRT.
    """
    state = task_state_manager.get_state(task_id)
    if not state:
        raise HTTPException(status_code=HTTPStatus.NOT_FOUND, detail="Task not found")

    base_segments = None
    if request.target == "corrected":
        base_segments = state.get("transcript_corrected") or state.get("transcript") or []
    else:
        base_segments = state.get("transcript") or []

    if not base_segments:
        raise HTTPException(
            status_code=HTTPStatus.BAD_REQUEST,
            detail="No transcript found for this task.",
        )

    if not isinstance(request.texts, list) or len(request.texts) != len(base_segments):
        raise HTTPException(
            status_code=HTTPStatus.BAD_REQUEST,
            detail="texts 길이가 transcript와 일치하지 않습니다.",
        )

    updated: list[dict] = []
    for seg, new_text in zip(base_segments, request.texts, strict=False):
        updated.append(
            {
                "start": float(seg.get("start", 0)),
                "end": float(seg.get("end", 0)),
                "text": str(new_text or "").strip(),
            }
        )

    # Write SRT
    os.makedirs(app_settings.OUTPUT_DIR, exist_ok=True)
    if request.target == "corrected":
        srt_name = f"{task_id}_corrected.srt"
        state_key = "transcript_corrected"
    else:
        srt_name = f"{task_id}.srt"
        state_key = "transcript"

    srt_path = app_settings.OUTPUT_DIR / srt_name
    srt_path.write_text(segments_to_srt(updated), encoding="utf-8")

    # Update state + output_files
    output_files = (
        state.get("output_files")
        or state.get("metadata", {}).get("output_files")
        or []
    )
    rel = f"/outputs/{srt_name}"
    if rel not in output_files:
        output_files.append(rel)

    task_state_manager.update_state(
        task_id,
        {
            state_key: updated,
            "output_files": output_files,
        },
    )
    task_state_manager.add_log(
        task_id, f"Subtitle updated by user (target={request.target})."
    )

    return {"status": "success", "target": request.target, "srt": rel, "segments": len(updated)}


@router.get("/queue", response_model=dict)
def get_queue_status():
    """
    Get the current number of tasks in the queue.
    """
    count = task_state_manager.get_queue_count()
    return {
        "count": count,
        "message": "Queue is empty" if count == 0 else f"{count} tasks pending",
    }


@router.get("/queue/list", response_model=list[dict])
def get_queue_list():
    """
    Get detailed list of tasks in the queue (pending or processing).
    """
    tasks = []
    try:
        # Iterate over all state files
        state_dir = task_state_manager.state_dir
        for filename in os.listdir(state_dir):
            if filename.endswith(".json"):
                with open(os.path.join(state_dir, filename), "r") as f:
                    data = json.load(f)
                    if data.get("status") in ["pending", "processing"]:
                        tasks.append(
                            {
                                "task_id": data.get("task_id"),
                                "status": data.get("status"),
                                "created_at": data.get("created_at"),
                                "filename": data.get("metadata", {})
                                .get("source", {})
                                .get("filename", "Unknown"),
                                "progress": data.get("progress", 0),
                            }
                        )
        # Sort by creation time
        tasks.sort(key=lambda x: x["created_at"], reverse=True)
    except Exception:
        pass
    return tasks


@router.get("/history", response_model=list[dict])
def get_history_list():
    """
    Get list of all completed or failed tasks (History).
    """
    tasks = []
    try:
        state_dir = task_state_manager.state_dir
        for filename in os.listdir(state_dir):
            if filename.endswith(".json"):
                with open(os.path.join(state_dir, filename), "r") as f:
                    try:
                        data = json.load(f)
                        # Include completed, failed, cancelled
                        if data.get("status") not in ["pending", "processing"]:
                            # Construct original video URL
                            meta = data.get("metadata", {})
                            if "file_path" in meta:
                                fname = os.path.basename(meta["file_path"])
                                # Assuming /uploads is mounted to the upload dir
                                # We need the base URL. In a real app, configured via settings.
                                # Here we can just assume the client knows where to find it
                                # or return a relative path if the client handles the base.
                                # But frontend expects absolute or relative to API root.
                                # We'll return relative path to be handled by frontend or use generic /uploads
                                data["original_url"] = f"/uploads/{fname}"

                            tasks.append(data)
                    except Exception:
                        continue
        # Sort by creation time (newest first)
        tasks.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    except Exception:
        pass
    return tasks


@router.get("/status/{task_id}", response_model=TaskResult)
def get_status(task_id: str):
    """
    Check the status of a processing task using Shared State Manager.
    """

    def _coerce_status(raw: str) -> ProcessingStatus:
        try:
            return ProcessingStatus(raw)
        except Exception:
            # Backward/extra states stored in the file state manager
            if raw == "cancelled":
                return ProcessingStatus.CANCELLED
            return ProcessingStatus.PENDING

    # 1. Try reading from shared state file (more detailed)
    state = task_state_manager.get_state(task_id)

    if state:
        # Calculate queue position if pending
        queue_pos = None
        if state.get("status") in ["pending"]:
            queue_pos = task_state_manager.get_queue_count()

        # Populate candidates if they exist (added in newer schema)
        candidates_data = state.get("candidates") or state.get("metadata", {}).get(
            "candidates"
        )
        candidates = []
        if candidates_data:
            from shared.schemas.video import Candidate

            try:
                candidates = [Candidate(**c) for c in candidates_data]
            except Exception:
                candidates = []

        return TaskResult(
            video_id=task_id,
            status=_coerce_status(state.get("status", "pending")),
            progress=state.get("progress", 0),
            steps=state.get("steps", {}),
            logs=state.get("logs", []),
            highlights=state.get("highlights"),
            transcript=state.get("transcript"),
            output_files=state.get("output_files")
            or state.get("metadata", {}).get("output_files"),
            candidates=candidates or None,
            error=state.get("error"),
            created_at=state.get("created_at"),
            updated_at=state.get("updated_at"),
            queue_position=queue_pos,
        )
    # 2. Fallback to Celery Result Backend if file not found (e.g. cleared or old)
    task_result = AsyncResult(task_id, app=celery_client)
    status = ProcessingStatus.PENDING
    if task_result.state == "SUCCESS":
        status = ProcessingStatus.COMPLETED
    elif task_result.state == "FAILURE":
        status = ProcessingStatus.FAILED
    elif task_result.state == "REVOKED":
        status = ProcessingStatus.FAILED  # Treat revoked as failed/cancelled

    return TaskResult(
        video_id=task_id,
        status=status,
        error=str(task_result.result) if status == ProcessingStatus.FAILED else None,
    )


@router.post("/cancel/{task_id}")
def cancel_task(task_id: str):
    """
    Cancel a running task.
    """
    # Log the cancellation event first
    task_state_manager.add_log(task_id, "🚫 User requested task cancellation.")
    task_state_manager.update_state(
        task_id, {"status": "cancelled", "error": "Cancelled by user"}
    )

    # Then kill the process
    video_service.cancel_task(task_id)
    return {"status": "cancelled", "message": f"Task {task_id} cancellation requested."}


class SelectCandidateRequest(BaseModel):
    task_id: str
    candidate_id: int


@router.post("/select")
def select_candidate(request: SelectCandidateRequest):
    """
    Select a candidate as the final result.
    """
    state = task_state_manager.get_state(request.task_id)
    if not state:
        raise HTTPException(status_code=HTTPStatus.NOT_FOUND, detail="Task not found")

    candidates = state.get("metadata", {}).get("candidates") or state.get("candidates")
    if not candidates:
        raise HTTPException(
            status_code=HTTPStatus.BAD_REQUEST,
            detail="No candidates found for this task",
        )

    selected = None
    for c in candidates:
        if c["id"] == request.candidate_id:
            c["selected"] = True
            selected = c
        else:
            c["selected"] = False

    if not selected:
        raise HTTPException(
            status_code=HTTPStatus.BAD_REQUEST, detail="Candidate ID not found"
        )

    # Update state
    task_state_manager.update_state(request.task_id, {"candidates": candidates})

    return {
        "status": "success",
        "message": f"Candidate {request.candidate_id} selected",
        "selected_video": selected["video_path"],
    }


@router.delete("/delete/{task_id}")
def delete_task(task_id: str):
    """
    Delete a task's history and associated files.
    """
    try:
        # 1. Get state to find files
        state = task_state_manager.get_state(task_id)
        if state:
            # Delete output files
            output_files = state.get("output_files", [])
            # Also check candidates
            candidates = state.get("candidates", [])
            for c in candidates:
                if c.get("video_path") and c["video_path"] not in output_files:
                    output_files.append(c["video_path"])

            # Resolve output dir (matches main.py logic roughly)
            # We assume /outputs maps to /app/output or local ./output
            # Since we are in the backend, we can try to find where /outputs points to physically?
            # Or just check both locations.
            potential_roots = ["/app/output", "output", "../output"]

            for rel_path in output_files:
                # rel_path is like "/outputs/xxx.mp4"
                clean_name = os.path.basename(rel_path)

                for root in potential_roots:
                    fpath = os.path.join(root, clean_name)
                    if os.path.exists(fpath):
                        os.remove(fpath)
                        break

            # Delete source file if stored in metadata
            source_path = state.get("metadata", {}).get("file_path")
            if source_path and os.path.exists(source_path):
                os.remove(source_path)

        # 2. Delete state file
        task_state_manager.delete_state_file(task_id)

        return {"status": "success", "message": f"Task {task_id} deleted."}
    except Exception as e:
        raise HTTPException(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete task: {str(e)}",
        )


@router.delete("/delete-all")
def delete_all_history():
    """
    Delete all finished task history and files. (Keeps pending tasks)
    """
    try:
        deleted_count = 0
        state_dir = task_state_manager.state_dir
        for filename in os.listdir(state_dir):
            if filename.endswith(".json"):
                task_id = filename.replace(".json", "")

                # Check status first
                with open(os.path.join(state_dir, filename), "r") as f:
                    try:
                        data = json.load(f)
                        if data.get("status") in ["pending", "processing"]:
                            continue  # Skip active tasks
                    except Exception:
                        pass

                # Call delete logic (reusing same logic would be better, but for simplicity here:)
                delete_task(task_id)
                deleted_count += 1

        return {"status": "success", "message": f"Deleted {deleted_count} tasks."}
    except Exception as e:
        raise HTTPException(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete all history: {str(e)}",
        )
