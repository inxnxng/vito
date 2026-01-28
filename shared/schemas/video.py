from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel


class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class VideoProcessOptions(BaseModel):
    use_smart_crop: bool = True
    add_subtitles: bool = False
    model_name: str = "llama3"  # Default model
    min_duration: int = 30  # Minimum video duration in seconds
    target_duration_percentage: float = 0.33  # Default 1/3 of original duration
    language: Optional[str] = None


class VideoUploadResponse(BaseModel):
    task_id: str
    filename: str
    message: str


class HighlightInterval(BaseModel):
    start: float
    end: float
    score: float
    reason: str


class Candidate(BaseModel):
    id: int
    video_path: str
    highlight: HighlightInterval
    selected: bool = False


class VideoUrlRequest(BaseModel):
    url: str
    options: Optional[VideoProcessOptions] = None


class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str


class TaskSteps(BaseModel):
    upload: str = "pending"
    stt: str = "pending"
    llm: str = "pending"
    vision: str = "pending"
    render: str = "pending"


class TaskResult(BaseModel):
    video_id: str
    status: ProcessingStatus
    progress: int = 0
    steps: TaskSteps = TaskSteps()
    logs: List[str] = []  # Added for real-time logs
    highlights: Optional[List[HighlightInterval]] = None
    transcript: Optional[List[TranscriptSegment]] = None
    output_files: Optional[List[str]] = None
    candidates: Optional[List[Candidate]] = None
    error: Optional[str] = None
    created_at: datetime = datetime.now()
    updated_at: datetime = datetime.now()
    queue_position: Optional[int] = None  # How many tasks ahead
