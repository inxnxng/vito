import logging
import os
from typing import Any, Dict, List, Optional

from moviepy.editor import (CompositeVideoClip, TextClip, VideoFileClip,
                            concatenate_videoclips)
from moviepy.video.fx.all import crop

logger = logging.getLogger(__name__)


class VideoRenderer:
    def __init__(self, output_dir: str = "/app/output"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def _process_clip(
        self,
        video_path: str,
        highlight: Dict[str, Any],
        tracking_data: Optional[List[Dict[str, Any]]],
    ):
        """
        Internal helper: creates a processed (cropped/resized) subclip object.
        Caller is responsible for closing the clip.
        """
        start_time = highlight["start"]
        end_time = highlight["end"]

        # Load the subclip
        clip = VideoFileClip(video_path).subclip(start_time, end_time)

        # Original dimensions
        w, h = clip.size
        logger.info(f"Clip size: {w}x{h}, Duration: {clip.duration}")

        if w == 0 or h == 0:
            logger.error("Invalid video dimensions (w=0 or h=0). Returning None.")
            clip.close()  # Close the original clip to release resources
            return None

        target_ratio = 9 / 16

        # Calculate crop width and height for 9:16
        # Avoid potential zero division if h is zero (handled above, but valid ratio check)
        current_ratio = w / h

        if current_ratio > target_ratio:
            # Video is wider than 9:16 (typical)
            new_h = h
            new_w = h * target_ratio
        else:
            # Video is taller than 9:16 (rare)
            new_w = w
            new_h = w / target_ratio

        # Determine center point for cropping
        avg_x, avg_y = 0.5, 0.5
        if tracking_data and isinstance(tracking_data, list) and len(tracking_data) > 0:
            try:
                avg_x = sum([d.get("center_x", 0.5) for d in tracking_data]) / len(
                    tracking_data
                )
                avg_y = sum([d.get("center_y", 0.5) for d in tracking_data]) / len(
                    tracking_data
                )
            except ZeroDivisionError:
                # Should be impossible due to len check, but safe guard
                avg_x, avg_y = 0.5, 0.5
            except Exception as e:
                logger.warning(
                    f"Error calculating tracking average: {e}. Defaulting to center."
                )
                avg_x, avg_y = 0.5, 0.5

        center_x = avg_x * w
        center_y = avg_y * h

        logger.info(
            f"Cropping at center ({center_x}, {center_y}) to size {new_w}x{new_h}"
        )

        # Final crop execution
        final_clip = crop(
            clip, width=new_w, height=new_h, x_center=center_x, y_center=center_y
        )

        # Resize to standard shorts size if needed (e.g., 1080x1920)
        final_clip = final_clip.resize(height=1920) if new_h < 1920 else final_clip

        return final_clip

    def _create_subtitle_clips(
        self,
        subtitles: List[Dict[str, Any]],
        clip_start: float,
        clip_end: float,
        video_size: tuple,
    ) -> List[TextClip]:
        """
        Generates TextClips for subtitles within the clip range.
        """
        subtitle_clips = []
        w, h = video_size

        # Font settings - adjustable
        fontsize = int(h * 0.05)  # 5% of height

        for sub in subtitles:
            # Check overlap
            if sub["end"] < clip_start or sub["start"] > clip_end:
                continue

            # Calculate relative start/end
            start = max(0, sub["start"] - clip_start)
            end = min(clip_end - clip_start, sub["end"] - clip_start)
            duration = end - start

            if duration <= 0:
                continue

            try:
                # Create TextClip
                txt_clip = (
                    TextClip(
                        sub["text"],
                        fontsize=fontsize,
                        color="white",
                        font="Arial",
                        stroke_color="black",
                        stroke_width=2,
                        method="caption",
                        size=(int(w * 0.9), None),  # 90% width, auto height
                        align="center",
                    )
                    .set_position(("center", "bottom"))
                    .set_start(start)
                    .set_duration(duration)
                )
                subtitle_clips.append(txt_clip)
            except Exception as e:
                logger.warning(
                    f"Failed to create TextClip for subtitle '{sub['text']}': {e}"
                )
                # Likely ImageMagick missing or font issue
                continue

        return subtitle_clips

    def render_short(
        self,
        video_path: str,
        highlight: Dict[str, Any],
        tracking_data: Optional[List[Dict[str, Any]]],
        output_filename: str,
        subtitles: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """
        Crops and renders a single short video.
        """
        output_path = os.path.join(self.output_dir, output_filename)
        logger.info(
            f"Rendering short: {highlight['start']}-{highlight['end']}s -> {output_path}"
        )

        final_clip = self._process_clip(video_path, highlight, tracking_data)

        if final_clip is None:
            logger.warning(
                f"Skipping rendering short for {highlight['start']}-{highlight['end']}s due to invalid clip."
            )
            return ""

        if subtitles:
            txt_clips = self._create_subtitle_clips(
                subtitles, highlight["start"], highlight["end"], final_clip.size
            )
            if txt_clips:
                final_clip = CompositeVideoClip([final_clip] + txt_clips)

        # Write file
        final_clip.write_videofile(
            output_path, codec="libx264", audio_codec="aac", fps=30
        )

        final_clip.close()
        return output_path

    def render_combined(
        self,
        video_path: str,
        configs: List[Dict[str, Any]],
        output_filename: str,
        subtitles: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """
        Concatenates multiple processed clips into one summary video.
        configs: List of dicts, each containing {"highlight": ..., "tracking_data": ...}
        tracking_data is optional; when omitted, center crop is used.
        """
        output_path = os.path.join(self.output_dir, output_filename)
        logger.info(
            f"Rendering combined summary ({len(configs)} clips) -> {output_path}"
        )

        clips = []
        try:
            for config in configs:
                highlight = config.get("highlight") or config
                tracking_data = config.get("tracking_data")
                clip = self._process_clip(video_path, highlight, tracking_data)

                if clip is None:
                    logger.warning(
                        f"Skipping clip {highlight['start']}-{highlight['end']}s in combined render due to invalid clip."
                    )
                    continue

                if subtitles:
                    txt_clips = self._create_subtitle_clips(
                        subtitles,
                        highlight["start"],
                        highlight["end"],
                        clip.size,
                    )
                    if txt_clips:
                        clip = CompositeVideoClip([clip] + txt_clips)

                clips.append(clip)

            if not clips:
                logger.warning("No valid clips to combine. Returning None.")
                return None

            final_concat = concatenate_videoclips(clips, method="compose")

            final_concat.write_videofile(
                output_path, codec="libx264", audio_codec="aac", fps=30
            )
            final_concat.close()
        finally:
            # Ensure all subclips are closed
            for c in clips:
                if c is not None:
                    c.close()

        return output_path
