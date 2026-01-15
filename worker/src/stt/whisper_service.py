import logging
import os
from typing import Any, Dict, List

import av
from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)


class WhisperService:
    def __init__(
        self, model_size: str = "base", device: str = "cpu", compute_type: str = "int8"
    ):
        """
        Initializes the Whisper model.
        :param model_size: Size of the model (tiny, base, small, medium, large-v2, etc.)
        :param device: Device to run on ("cpu", "cuda", "auto")
        :param compute_type: Quantization type ("int8", "float16", "float32")
        """
        logger.info(f"Loading Whisper model: {model_size} on {device}...")
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)
        logger.info("Whisper model loaded.")

    def transcribe(self, audio_path: str) -> List[Dict[str, Any]]:
        """
        Transcribes audio file to text with timestamps.
        Returns a list of segments dicts: [{'start': 0.0, 'end': 2.0, 'text': '...'}]
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        # Check for audio stream
        try:
            with av.open(audio_path) as container:
                if not container.streams.audio:
                    logger.warning(
                        f"No audio stream found in {audio_path}. Returning empty transcript."
                    )
                    return []
        except Exception as e:
            logger.error(f"Error checking audio stream for {audio_path}: {e}")
            return []

        logger.info(f"Transcribing {audio_path}...")
        segments, info = self.model.transcribe(audio_path, beam_size=5)

        # Convert generator to list and format
        result = []
        for segment in segments:
            result.append(
                {
                    "start": segment.start,
                    "end": segment.end,
                    "text": segment.text.strip(),
                }
            )

        logger.info(
            f"Transcription complete. Language: {info.language}, Probability: {info.language_probability}"
        )
        return result

    def generate_srt(self, segments: List[Dict[str, Any]]) -> str:
        """
        Converts a list of transcript segments to SRT format.
        """
        srt_content = ""
        for i, segment in enumerate(segments, start=1):
            start = self._format_timestamp(segment["start"])
            end = self._format_timestamp(segment["end"])
            text = segment["text"]
            srt_content += f"{i}\n{start} --> {end}\n{text}\n\n"
        return srt_content

    def _format_timestamp(self, seconds: float) -> str:
        """
        Formats seconds into HH:MM:SS,mmm format for SRT.
        """
        millis = int((seconds - int(seconds)) * 1000)
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"
