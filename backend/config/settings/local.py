"""Local development settings."""
import os

from .base import *  # noqa: F401, F403

DEBUG = True

if not SECRET_KEY:
    SECRET_KEY = "django-insecure-local-dev-only-key-do-not-use-in-prod"

ALLOWED_HOSTS = list(
    dict.fromkeys(
        ALLOWED_HOSTS + ["localhost", "127.0.0.1", "backend", "0.0.0.0"]
    )
)

# Use standard StaticFilesStorage locally so collectstatic isn't required during dev
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {
            "format": "[{levelname}] {asctime} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.getenv("DJANGO_LOG_LEVEL", "INFO"),
    },
}
