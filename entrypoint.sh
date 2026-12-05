#!/bin/sh
set -e

python manage.py migrate --noinput

# Optional: create the admin user on first start from env vars.
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
  python manage.py createsuperuser --noinput \
    --email "${DJANGO_SUPERUSER_EMAIL:-admin@example.com}" || true
fi

exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:8000 --workers "${WEB_CONCURRENCY:-2}" \
  --access-logfile - --error-logfile -
