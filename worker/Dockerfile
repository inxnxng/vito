FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsm6 \
    libxext6 \
    libgl1 \
    imagemagick \
    && rm -rf /var/lib/apt/lists/*

COPY worker/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY worker/src ./src
COPY shared ./shared

ENV PYTHONPATH=/app

CMD ["celery", "-A", "src.celery_app", "worker", "--loglevel=info"]

