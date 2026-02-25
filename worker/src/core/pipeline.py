import os

from celery.utils.log import get_task_logger
from src.core.service_factory import ServiceFactory

from shared.config import settings as shared_settings
from shared.schemas.video import HighlightInterval
from shared.utils.state_manager import task_state_manager

logger = get_task_logger(__name__)


class VideoProcessingPipeline:
    """
    Orchestrates the video processing pipeline:
    Validation -> STT -> LLM -> Render
    """

    def __init__(self, task_id: str, file_path: str, options: dict):
        self.task_id = task_id
        self.file_path = file_path
        self.options = options or {}
        self.logger = logger

        # State
        self.video_duration = 0.0
        self.transcript = []
        self.highlights = []
        self.highlight_configs = []
        self.output_files = []
        self.candidates = []

    def run(self):
        """Execute the full pipeline."""
        try:
            self._init_task()
            self._validate_input()

            # Subtitle script (SRT) is the core output: always run STT if possible.
            self._run_stt_step()

            # AI highlight analysis (optional)
            if not self._is_short_video():
                self._run_llm_step()
            else:
                self._handle_short_video()

            self._ensure_highlights()  # Fallback logic
            self._run_render_step()
            self._complete_task()

            return self._build_result()

        except Exception as e:
            self.logger.error(f"Critical Pipeline Error: {e}")
            task_state_manager.update_state(
                self.task_id, {"status": "failed", "error": str(e)}
            )
            task_state_manager.add_log(self.task_id, f"CRITICAL ERROR: {str(e)}")
            raise e

    def _init_task(self):
        """Initialize task state."""
        self.logger.info(f"[{self.task_id}] Starting pipeline for: {self.file_path}")
        if not task_state_manager.get_state(self.task_id):
            task_state_manager.init_task(
                self.task_id,
                metadata={"file_path": self.file_path, "options": self.options},
            )
        task_state_manager.update_state(
            self.task_id, {"status": "processing", "progress": 5}
        )

    def _validate_input(self):
        """Check file existence and duration."""
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"Video file not found: {self.file_path}")

        try:
            from moviepy.editor import VideoFileClip

            with VideoFileClip(self.file_path) as clip:
                self.video_duration = clip.duration

            min_dur = self.options.get(
                "min_duration", shared_settings.DEFAULT_MIN_DURATION
            )
            if self.video_duration < min_dur:
                task_state_manager.add_log(
                    self.task_id,
                    f"Video too short ({self.video_duration}s). Skipping AI.",
                )
        except Exception as e:
            self.logger.warning(f"Duration check failed: {e}")

    def _is_short_video(self) -> bool:
        min_dur = self.options.get("min_duration", shared_settings.DEFAULT_MIN_DURATION)
        return self.video_duration < min_dur

    def _run_stt_step(self):
        """Step 1: Speech to Text"""
        task_state_manager.update_step(self.task_id, "stt", "processing")
        try:
            service = ServiceFactory.get_whisper()
            self.transcript = service.transcribe(self.file_path)

            # Save SRT (only when we have segments)
            if self.transcript:
                srt_content = service.generate_srt(self.transcript)
                srt_path = shared_settings.OUTPUT_DIR / f"{self.task_id}.srt"
                with open(srt_path, "w", encoding="utf-8") as f:
                    f.write(srt_content)

                rel_srt = f"/outputs/{srt_path.name}"
                if rel_srt not in self.output_files:
                    self.output_files.append(rel_srt)
                task_state_manager.update_state(
                    self.task_id, {"output_files": self.output_files}
                )
            else:
                task_state_manager.add_log(
                    self.task_id,
                    "STT completed but no audio segments were detected; SRT not generated.",
                )

            task_state_manager.update_state(
                self.task_id, {"transcript": self.transcript}
            )
            task_state_manager.update_step(self.task_id, "stt", "completed")
            task_state_manager.update_state(self.task_id, {"progress": 30})
            task_state_manager.add_log(
                self.task_id, f"STT Success: {len(self.transcript)} segments."
            )

        except Exception as e:
            self.logger.error(f"STT Failed: {e}")
            task_state_manager.update_step(self.task_id, "stt", "failed")
            task_state_manager.add_log(self.task_id, f"WARNING: STT failed. {e}")
            self.transcript = []

    def _run_llm_step(self):
        """Step 2: LLM Analysis"""
        task_state_manager.update_step(self.task_id, "llm", "processing")
        try:
            model = self.options.get("model_name", shared_settings.DEFAULT_MODEL)
            target_pct = self.options.get(
                "target_duration_percentage", shared_settings.DEFAULT_TARGET_PCT
            )

            # Calc constraints
            target_sec = self.video_duration * target_pct
            min_h = max(15, target_sec * 0.8)
            max_h = min(60, target_sec * 1.2)

            service = ServiceFactory.get_llm()
            self.highlights = service.analyze_transcript(
                self.transcript, model_name=model, duration_limit=(min_h, max_h)
            )

            task_state_manager.update_step(self.task_id, "llm", "completed")
            task_state_manager.update_state(self.task_id, {"progress": 60})
            task_state_manager.add_log(
                self.task_id, f"LLM Success: {len(self.highlights)} highlights."
            )

        except Exception as e:
            self.logger.error(f"LLM Failed: {e}")
            task_state_manager.update_step(self.task_id, "llm", "failed")
            task_state_manager.add_log(self.task_id, f"WARNING: LLM failed. {e}")
            self.highlights = []

    def _handle_short_video(self):
        """Alternative path for short videos."""
        self.highlights = [
            HighlightInterval(
                start=0,
                end=self.video_duration,
                score=1.0,
                reason="Short video reframed",
            )
        ]
        task_state_manager.update_step(self.task_id, "llm", "skipped")
        task_state_manager.update_state(self.task_id, {"progress": 60})

    def _ensure_highlights(self):
        """Fallback strategy if no highlights exist."""
        if not self.highlights:
            task_state_manager.add_log(
                self.task_id, "No highlights found. Using Fallback (first 30s)."
            )
            end_time = (
                min(30.0, self.video_duration) if self.video_duration > 0 else 30.0
            )
            self.highlights = [
                HighlightInterval(
                    start=0,
                    end=end_time,
                    score=0.1,
                    reason="Fallback: No segments detected.",
                )
            ]

    def _run_render_step(self):
        """Step 3: Rendering"""
        task_state_manager.update_step(self.task_id, "render", "processing")
        renderer = ServiceFactory.get_renderer()

        self.highlight_configs = [{"highlight": h.dict()} for h in self.highlights]

        # Check for SRT existence
        srt_path = shared_settings.OUTPUT_DIR / f"{self.task_id}.srt"
        if srt_path.exists():
            rel_srt = f"/outputs/{srt_path.name}"
            if rel_srt not in self.output_files:
                self.output_files.append(rel_srt)

        # Check subtitles option
        add_subs = self.options.get("add_subtitles", False)
        subs_data = self.transcript if add_subs else None

        try:
            # Render Shorts
            for idx, config in enumerate(self.highlight_configs):
                out_name = f"{self.task_id}_short_{idx + 1}.mp4"
                renderer.render_short(
                    self.file_path,
                    config["highlight"],
                    None,
                    out_name,
                    subtitles=subs_data,
                )
                rel_path = f"/outputs/{out_name}"
                self.output_files.append(rel_path)
                self.candidates.append(
                    {
                        "id": idx + 1,
                        "video_path": rel_path,
                        "highlight": config["highlight"],
                        "selected": False,
                    }
                )

            # Render Summary
            if len(self.highlight_configs) > 1:
                sum_name = f"{self.task_id}_summary.mp4"
                res = renderer.render_combined(
                    self.file_path,
                    self.highlight_configs,
                    sum_name,
                    subtitles=subs_data,
                )
                if res:
                    self.output_files.append(f"/outputs/{sum_name}")
                    self.candidates.append(
                        {
                            "id": 999,
                            "video_path": f"/outputs/{sum_name}",
                            "highlight": {
                                "start": 0,
                                "end": 0,
                                "score": 1.0,
                                "reason": "Combined Summary",
                            },
                            "selected": False,
                        }
                    )

            task_state_manager.update_step(self.task_id, "render", "completed")
            task_state_manager.update_state(self.task_id, {"progress": 100})

        except Exception as e:
            self.logger.error(f"Render failed: {e}")
            task_state_manager.update_step(self.task_id, "render", "failed")
            raise e

    def _complete_task(self):
        task_state_manager.update_state(
            self.task_id,
            {
                "status": "completed",
                "output_files": self.output_files,
                "candidates": self.candidates,
                "transcript": self.transcript,
            },
        )
        task_state_manager.add_log(self.task_id, "All steps completed successfully.")

    def _build_result(self):
        return {
            "video_id": self.task_id,
            "status": "completed",
            "highlights": [h.dict() for h in self.highlights],
            "transcript": self.transcript,
            "output_files": self.output_files,
            "candidates": self.candidates,
        }
