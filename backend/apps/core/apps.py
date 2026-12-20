"""Core app configuration."""
from django.apps import AppConfig


class CoreConfig(AppConfig):
    """AppConfig for shared core utilities, migrations, and health checks."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
