"""Analytics app configuration."""
from django.apps import AppConfig


class AnalyticsConfig(AppConfig):
    """AppConfig for branch utilization, queue wait times, and admin analytics."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.analytics"
