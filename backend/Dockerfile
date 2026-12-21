# syntax=docker/dockerfile:1

FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*


# --- Development Target (API, Celery Worker, Celery Beat, Tests) ---
FROM base AS dev

COPY requirements/ /app/requirements/
RUN pip install --upgrade pip && pip install -r /app/requirements/dev.txt

COPY entrypoint.sh /app/entrypoint.sh
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh

COPY . /app/

EXPOSE 8000
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["api"]


# --- Production Builder ---
FROM base AS prod-builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements/ /app/requirements/
RUN pip install --upgrade pip && pip install -r /app/requirements/prod.txt


# --- Production Target (Minimal non-root runtime for ECS Fargate) ---
FROM base AS prod

COPY --from=prod-builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=config.settings.production

RUN groupadd --system appuser && useradd --system --gid appuser appuser

COPY --chown=appuser:appuser entrypoint.sh /app/entrypoint.sh
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh

COPY --chown=appuser:appuser . /app/

# Bake static assets (Django admin + DRF browsable assets) into image for WhiteNoise
RUN mkdir -p /app/staticfiles /app/media \
    && DJANGO_SECRET_KEY=build-only-placeholder \
       DJANGO_ALLOWED_HOSTS=localhost \
       USE_S3=False \
       python manage.py collectstatic --noinput \
    && chown -R appuser:appuser /app/staticfiles /app/media

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/v1/health/ || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["api"]
