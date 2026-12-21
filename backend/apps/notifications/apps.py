"""Notifications app configuration."""
from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    """AppConfig for Email/SMS delivery adapters, Celery reminders, and logs."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notifications"
