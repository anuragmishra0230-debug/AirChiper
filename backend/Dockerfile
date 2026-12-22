FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY frontend/public/geography/places.json frontend/public/geography/places.json
COPY migrations migrations
COPY alembic.ini .
CMD ["sh","-c","alembic upgrade head && exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --no-access-log"]

