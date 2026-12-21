"""Django Admin registration for appointments."""
from django.contrib import admin

from apps.appointments.models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    """Admin interface for inspecting and managing appointments."""

    list_display = (
        "reference_code",
        "customer",
        "provider",
        "service",
        "location",
        "start_at",
        "status",
    )
    list_filter = ("status", "location", "service")
    search_fields = (
        "reference_code",
        "customer__email",
        "customer__full_name",
        "provider__display_name",
    )
    list_select_related = ("customer", "provider", "service", "location")
    readonly_fields = ("reference_code", "effective_range", "created_at", "updated_at")
