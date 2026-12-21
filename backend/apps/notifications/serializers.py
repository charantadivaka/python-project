"""Serializers for notification audit history."""
from rest_framework import serializers

from apps.notifications.models import NotificationLog


class NotificationLogSerializer(serializers.ModelSerializer):
    """Read-only representation of an Email or SMS notification log."""

    class Meta:
        model = NotificationLog
        fields = (
            "id",
            "channel",
            "event_type",
            "recipient_address",
            "subject",
            "body",
            "status",
            "provider_message_id",
            "error_message",
            "sent_at",
            "created_at",
        )
        read_only_fields = fields
