"""Django Admin registration for branch locations and services."""
from django.contrib import admin

from apps.organizations.models import Location, Service


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    """Admin interface for organization branches."""

    list_display = (
        "name",
        "slug",
        "timezone",
        "checkin_window_minutes",
        "max_walkin_queue_size",
        "is_active",
    )
    list_filter = ("is_active", "timezone")
    search_fields = ("name", "slug", "address")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    """Admin interface for branch services."""

    list_display = (
        "name",
        "location",
        "duration_minutes",
        "queue_prefix",
        "price",
        "is_walkin_enabled",
        "is_active",
    )
    list_filter = ("location", "is_walkin_enabled", "is_active")
    search_fields = ("name", "location__name")
    list_select_related = ("location",)
