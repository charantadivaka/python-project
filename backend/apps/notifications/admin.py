"""Django Admin registration for notification logs."""
from django.contrib import admin

from apps.notifications.models import NotificationLog


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    """Read-only friendly audit view for Email and SMS notifications."""

    list_display = (
        "channel",
        "event_type",
        "recipient_address",
        "status",
        "sent_at",
        "created_at",
    )
    list_filter = ("channel", "event_type", "status")
    search_fields = ("recipient_address", "idempotency_key", "provider_message_id")
    readonly_fields = ("idempotency_key", "created_at", "sent_at")
