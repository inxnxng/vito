import logging

from celery.utils.log import get_task_logger
from src.celery_app import celery_app
from src.core.pipeline import VideoProcessingPipeline

logger = get_task_logger(__name__)


@celery_app.task(name="process_video_task", bind=True)
def process_video_task(self, file_path: str, options: dict = None):
    """
    Main entry point for video processing task.
    Delegates logic to VideoProcessingPipeline.
    """
    task_id = self.request.id
    pipeline = VideoProcessingPipeline(task_id, file_path, options)
    return pipeline.run()
