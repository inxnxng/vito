import os

from celery.utils.log import get_task_logger
from src.celery_app import celery_app
from src.llm.llm_service import LLMService
from src.render.renderer import VideoRenderer
from src.stt.whisper_service import WhisperService
from src.vision.detector import VisionDetector

from shared.utils.state_manager import task_state_manager

logger = get_task_logger(__name__)

# Global instances for lazy loading
_whisper_service = None
_llm_service = None
_vision_detector = None
_video_renderer = None


def get_whisper_service():
    global _whisper_service
    if _whisper_service is None:
        _whisper_service = WhisperService(
            model_size="base", device="cpu", compute_type="int8"
        )
    return _whisper_service


def get_llm_service():
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service


def get_vision_detector():
    global _vision_detector
    if _vision_detector is None:
        _vision_detector = VisionDetector()
    return _vision_detector


def get_video_renderer():
    global _video_renderer
    if _video_renderer is None:
        _video_renderer = VideoRenderer(output_dir="/app/output")
    return _video_renderer


@celery_app.task(name="process_video_task", bind=True)
def process_video_task(self, file_path: str, options: dict = None):
    """
    Main workflow for video processing.
    """
    task_id = self.request.id
    options = options or {}
    use_smart_crop = options.get("use_smart_crop", True)

    logger.info(f"[{task_id}] Starting processing for: {file_path}")

    # 1. Initialize State
    if not task_state_manager.get_state(task_id):
        task_state_manager.init_task(
            task_id, metadata={"file_path": file_path, "options": options}
        )

    task_state_manager.update_state(task_id, {"status": "processing", "progress": 5})
    task_state_manager.add_log(
        task_id, f"Worker received task. File: {os.path.basename(file_path)}"
    )

    # 2. Verify file exists
    if not os.path.exists(file_path):
        error_msg = f"Video file not found at: {file_path}"
        task_state_manager.update_state(
            task_id, {"status": "failed", "error": error_msg}
        )
        task_state_manager.add_log(task_id, f"ERROR: {error_msg}")
        raise FileNotFoundError(error_msg)

    # 3. Validate Duration & Choose Path
    min_duration = options.get("min_duration", 30)
    target_pct = options.get("target_duration_percentage", 0.33)
    video_duration = 0
    is_short_video = False

    task_state_manager.add_log(
        task_id, f"Validating video duration (min: {min_duration}s)..."
    )
    try:
        from moviepy.editor import VideoFileClip

        clip = VideoFileClip(file_path)
        video_duration = clip.duration
        clip.close()

        if video_duration < min_duration:
            task_state_manager.add_log(
                task_id,
                f"Video is shorter than {min_duration}s ({video_duration:.1f}s). Skipping AI analysis and reframing full video.",
            )
            is_short_video = True
        else:
            task_state_manager.add_log(
                task_id,
                f"Duration OK: {video_duration:.1f}s. Proceeding with AI analysis.",
            )
    except Exception as e:
        logger.warning(f"Failed to check duration (skipping check): {e}")

    highlights = []
    transcript = []

    if not is_short_video:
        # 4. STT (Speech to Text)
        task_state_manager.update_step(task_id, "stt", "processing")
        task_state_manager.add_log(task_id, "Running Speech-to-Text (Whisper)...")
        try:
            stt_service = get_whisper_service()
            transcript = stt_service.transcribe(file_path)
            task_state_manager.update_step(task_id, "stt", "completed")
            task_state_manager.update_state(task_id, {"progress": 25})
            task_state_manager.add_log(
                task_id, f"STT Success: {len(transcript)} segments found."
            )
        except Exception as e:
            logger.error(f"STT Failed: {e}")
            task_state_manager.update_step(task_id, "stt", "failed")
            task_state_manager.update_state(
                task_id, {"status": "failed", "error": str(e)}
            )
            task_state_manager.add_log(task_id, f"ERROR in STT: {str(e)}")
            raise e

        # 5. LLM Analysis
        task_state_manager.update_step(task_id, "llm", "processing")
        model_name = options.get("model_name", "llama3")
        target_sec = video_duration * target_pct
        min_highlight = max(15, target_sec * 0.8)
        max_highlight = min(60, target_sec * 1.2)

        task_state_manager.add_log(
            task_id, f"Analyzing transcript with LLM ({model_name})..."
        )
        try:
            llm_service = get_llm_service()
            highlights = llm_service.analyze_transcript(
                transcript,
                model_name=model_name,
                duration_limit=(min_highlight, max_highlight),
            )
            task_state_manager.update_step(task_id, "llm", "completed")
            task_state_manager.update_state(task_id, {"progress": 50})
            task_state_manager.add_log(
                task_id, f"LLM Success: {len(highlights)} highlights found."
            )
        except Exception as e:
            logger.error(f"LLM Failed: {e}")
            task_state_manager.update_step(task_id, "llm", "failed")
            task_state_manager.update_state(
                task_id, {"status": "failed", "error": str(e)}
            )
            task_state_manager.add_log(task_id, f"ERROR in LLM: {str(e)}")
            raise e
    else:
        # Short video path: Just one highlight for the full duration
        from shared.schemas.video import HighlightInterval

        highlights = [
            HighlightInterval(
                start=0,
                end=video_duration,
                score=1.0,
                reason="Short video: Reframed full duration",
            )
        ]
        task_state_manager.update_step(task_id, "stt", "skipped")
        task_state_manager.update_step(task_id, "llm", "skipped")
        task_state_manager.update_state(task_id, {"progress": 50})

    # 5.5 Fallback if no highlights found
    if not highlights:
        from shared.schemas.video import HighlightInterval

        task_state_manager.add_log(
            task_id, "No highlights detected by AI. Using fallback segment (first 30s)."
        )
        fallback_end = min(30.0, video_duration) if video_duration > 0 else 30.0
        highlights = [
            HighlightInterval(
                start=0,
                end=fallback_end,
                score=0.1,
                reason="Fallback: No speech or interesting segments detected.",
            )
        ]

    # 6. Vision Analysis
    task_state_manager.update_step(task_id, "vision", "processing")
    highlight_configs = []
    if use_smart_crop:
        task_state_manager.add_log(task_id, "Tracking faces (MediaPipe)...")
        try:
                        vision_detector = get_vision_detector()
                        for idx, h in enumerate(highlights):
                            tracking_data = vision_detector.analyze_video_interval(file_path, (h.start, h.end))
                            
                            # Explicitly handle empty tracking data
                            if not tracking_data:
                                logger.warning(f"No faces tracked for highlight {idx+1}. Disabling smart crop for this segment.")
                                tracking_data = None
                                
                            highlight_configs.append({"highlight": h.dict(), "tracking_data": tracking_data})
                        task_state_manager.update_step(task_id, "vision", "completed")
                        task_state_manager.add_log(task_id, "Vision tracking completed.")
        except Exception as e:
            logger.error(f"Vision Failed: {e}")
            use_smart_crop = False
            task_state_manager.update_step(task_id, "vision", "skipped")
            task_state_manager.add_log(task_id, f"Vision failed, using fixed crop: {e}")
    else:
        task_state_manager.update_step(task_id, "vision", "skipped")
        task_state_manager.add_log(task_id, "Smart Crop disabled.")

    if not use_smart_crop:
        for h in highlights:
            highlight_configs.append({"highlight": h.dict(), "tracking_data": None})

    task_state_manager.update_state(task_id, {"progress": 75})

    # 7. Rendering
    task_state_manager.update_step(task_id, "render", "processing")
    task_state_manager.add_log(task_id, "Rendering final videos...")
    output_files = []
    candidates = []
    try:
        renderer = get_video_renderer()

        # Render individual shorts
        for idx, config in enumerate(highlight_configs):
            output_name = f"{task_id}_short_{idx + 1}.mp4"

            renderer.render_short(
                file_path, config["highlight"], config["tracking_data"], output_name
            )

            rel_path = f"/outputs/{output_name}"
            output_files.append(rel_path)
            candidates.append(
                {
                    "id": idx + 1,
                    "video_path": rel_path,
                    "highlight": config["highlight"],
                    "selected": False,
                }
            )

        # Render combined summary (if multiple highlights)
        if len(highlight_configs) > 1:
            summary_name = f"{task_id}_summary.mp4"
            task_state_manager.add_log(task_id, "Rendering combined summary video...")
            summary_path = renderer.render_combined(
                file_path, highlight_configs, summary_name
            )
            if summary_path:
                rel_summary = f"/outputs/{summary_name}"
                output_files.append(rel_summary)
                # We can add it to candidates as a special item, or just rely on output_files list
                candidates.append(
                    {
                        "id": 999,
                        "video_path": rel_summary,
                        "highlight": {
                            "start": 0,
                            "end": 0,
                            "score": 1.0,
                            "reason": "Combined Summary",
                        },
                        "selected": False,
                    }
                )

        task_state_manager.update_step(task_id, "render", "completed")
        task_state_manager.update_state(
            task_id,
            {
                "progress": 100,
                "status": "completed",
                "output_files": output_files,
                "candidates": candidates,
            },
        )
        task_state_manager.add_log(task_id, "Processing successfully completed!")
    except Exception as e:
        logger.error(f"Render Failed: {e}")
        task_state_manager.update_step(task_id, "render", "failed")
        task_state_manager.update_state(task_id, {"status": "failed", "error": str(e)})
        task_state_manager.add_log(task_id, f"ERROR in Render: {str(e)}")
        raise e

    return {
        "video_id": task_id,
        "status": "completed",
        "highlights": [h.dict() for h in highlights],
        "output_files": output_files,
        "candidates": candidates,
    }
