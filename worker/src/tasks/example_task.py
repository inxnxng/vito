import time

from src.celery_app import celery_app


@celery_app.task(name="example_task")
def example_task(word: str):
    time.sleep(5)
    return f"Processed {word}"
