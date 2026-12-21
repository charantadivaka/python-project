"""Scheduling app configuration."""
from django.apps import AppConfig


class SchedulingConfig(AppConfig):
    """AppConfig for providers, weekly availability rules, and time-off blocks."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.scheduling"
