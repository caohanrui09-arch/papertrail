# Papertrail reading site — 167-paper catalog, no model, no restricted data.
FROM python:3.12.16-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PAPERTRAIL_LOCAL_PREVIEW=0 \
    PAPERTRAIL_DATA_DIR=/data \
    PORT=10000

WORKDIR /app

COPY deploy/stage66/requirements.lock deploy/stage66/api-requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock -r api-requirements.lock

COPY . .
RUN mkdir -p /data

EXPOSE 10000

CMD ["python", "-m", "scripts.run_research77_workbench"]
