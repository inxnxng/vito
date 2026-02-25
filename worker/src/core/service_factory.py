from src.llm.llm_service import LLMService
from src.render.renderer import VideoRenderer
from src.stt.whisper_service import WhisperService

from shared.config import settings as shared_settings


class ServiceFactory:
    """Singleton Factory for lazy loading of heavy services."""

    _instances: dict[str, object] = {}

    @classmethod
    def get_whisper(cls) -> WhisperService:
        if "whisper" not in cls._instances:
            cls._instances["whisper"] = WhisperService(
                model_size="base", device="cpu", compute_type="int8"
            )
        return cls._instances["whisper"]  # type: ignore[return-value]

    @classmethod
    def get_llm(cls) -> LLMService:
        if "llm" not in cls._instances:
            cls._instances["llm"] = LLMService()
        return cls._instances["llm"]  # type: ignore[return-value]

    @classmethod
    def get_renderer(cls) -> VideoRenderer:
        if "renderer" not in cls._instances:
            cls._instances["renderer"] = VideoRenderer(
                output_dir=str(shared_settings.OUTPUT_DIR)
            )
        return cls._instances["renderer"]  # type: ignore[return-value]
