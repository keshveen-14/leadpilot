FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /app/data
EXPOSE 8000
# One worker with many threads: the live-event stream and scheduler live in-process, and SQLite runs in WAL mode.
CMD gunicorn run:app --workers 1 --threads 16 --timeout 120 --bind 0.0.0.0:${PORT}
