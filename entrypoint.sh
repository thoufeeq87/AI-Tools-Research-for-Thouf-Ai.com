#!/bin/sh
set -e

# A freshly mounted volume is owned by root: fix it, then re-run as the 'app' user.
if [ "$(id -u)" = "0" ]; then
  mkdir -p "${MEDIA_ROOT:-/app/media}"
  chown -R app:app "${MEDIA_ROOT:-/app/media}"
  exec setpriv --reuid=app --regid=app --init-groups env HOME=/home/app "$0" "$@"
fi

python manage.py migrate --noinput

# Optional: create the admin user on first start from env vars.
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
  python manage.py createsuperuser --noinput \
    --email "${DJANGO_SUPERUSER_EMAIL:-admin@example.com}" || true
fi

# gthread: a long video download/upload must not block the other requests.
exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:8000 --workers "${WEB_CONCURRENCY:-2}" \
  --worker-class gthread --threads 4 --timeout 120 \
  --access-logfile - --error-logfile -
