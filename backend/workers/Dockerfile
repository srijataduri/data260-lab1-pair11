# Image for all Kafka workers (Lab 2). Build from the repo root:
#   docker build -f backend/workers/Dockerfile -t p11-worker .
# Each Deployment picks the worker with its command, e.g.
#   python -m backend.workers.application_worker
FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Workers import backend.app.config / mongo / events_bus, so copy the backend package
COPY backend/ backend/

# Default; overridden per Deployment / Compose service
CMD ["python", "-m", "backend.workers.application_worker"]
