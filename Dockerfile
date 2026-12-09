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

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:10000/api/health', timeout=3)"

CMD ["python", "-m", "scripts.run_research77_workbench"]
