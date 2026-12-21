"""Appointments app configuration."""
from django.apps import AppConfig


class AppointmentsConfig(AppConfig):
    """AppConfig for double-booking-proof appointments and lifecycle tracking."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.appointments"
