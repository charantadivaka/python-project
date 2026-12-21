#!/bin/sh
set -eu

ROLE="${1:-api}"

case "$ROLE" in
  api)
    if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
      python manage.py migrate --noinput
    fi
    if [ "${COLLECT_STATIC:-false}" = "true" ]; then
      python manage.py collectstatic --noinput
    fi
    if [ "${UVICORN_RELOAD:-false}" = "true" ]; then
      exec uvicorn config.asgi:application --host 0.0.0.0 --port 8000 --reload
    fi
    exec uvicorn config.asgi:application --host 0.0.0.0 --port 8000 --workers "${UVICORN_WORKERS:-2}"
    ;;
  worker)
    exec celery -A config worker -l "${CELERY_LOG_LEVEL:-info}" --concurrency="${CELERY_CONCURRENCY:-2}"
    ;;
  beat)
    exec celery -A config beat -l "${CELERY_LOG_LEVEL:-info}" --scheduler django_celery_beat.schedulers:DatabaseScheduler
    ;;
  *)
    exec "$@"
    ;;
esac
