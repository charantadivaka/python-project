"""Queues app configuration."""
from django.apps import AppConfig


class QueuesConfig(AppConfig):
    """AppConfig for live branch queues, token generation, and WebSocket tracking."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.queues"
