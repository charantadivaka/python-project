"""Django Admin registration for live queue entries."""
from django.contrib import admin

from apps.queues.models import QueueEntry


@admin.register(QueueEntry)
class QueueEntryAdmin(admin.ModelAdmin):
    """Admin interface for inspecting daily branch queue entries."""

    list_display = (
        "token_number",
        "queue_date",
        "location",
        "service",
        "customer_name",
        "status",
        "priority_score",
        "provider",
    )
    list_filter = ("status", "queue_date", "location", "service")
    search_fields = (
        "token_number",
        "customer_name",
        "customer_phone",
        "appointment__reference_code",
    )
    list_select_related = ("location", "service", "provider", "appointment")
    readonly_fields = ("joined_at", "updated_at")
