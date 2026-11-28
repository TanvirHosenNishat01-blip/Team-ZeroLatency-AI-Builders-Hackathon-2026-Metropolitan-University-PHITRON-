FROM python:3.12-slim

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY backend /app/backend
COPY ml /app/ml
COPY artifacts /app/artifacts
COPY experiments /app/experiments
WORKDIR /app/backend
ENV PYTHONPATH=/app/backend:/app/ml
ENV EXPLAIN_POLLER=false
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
