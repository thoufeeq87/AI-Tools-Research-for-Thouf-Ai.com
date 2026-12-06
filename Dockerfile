FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_DEBUG=0

# ffmpeg (+ffprobe) for the video compression tool
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Collect static files at build time (the key here is only for the build step).
RUN DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput

# Runs as root only to fix volume ownership; entrypoint then drops to user 'app'.
RUN useradd -m app && mkdir -p /app/media && chown -R app /app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)" || exit 1

ENTRYPOINT ["./entrypoint.sh"]
