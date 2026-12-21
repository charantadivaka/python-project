"""Serializers for slot holds and appointments."""
from rest_framework import serializers

from apps.appointments.models import Appointment


class SlotHoldCreateSerializer(serializers.Serializer):
    """Input payload for acquiring a short-lived Redis slot hold."""

    provider = serializers.UUIDField()
    service = serializers.UUIDField()
    start_at = serializers.DateTimeField()


class AppointmentCreateSerializer(serializers.Serializer):
    """Input payload for confirming a new appointment."""

    provider = serializers.UUIDField()
    service = serializers.UUIDField()
    start_at = serializers.DateTimeField()
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    hold_token = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=None
    )


class AppointmentCancelSerializer(serializers.Serializer):
    """Input payload for cancelling an appointment."""

    reason = serializers.CharField(
        required=False, allow_blank=True, max_length=255, default=""
    )


class AppointmentRescheduleSerializer(serializers.Serializer):
    """Input payload for atomically rescheduling an appointment."""

    start_at = serializers.DateTimeField()
    provider = serializers.UUIDField(required=False, allow_null=True, default=None)
    hold_token = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=None
    )


class AppointmentSerializer(serializers.ModelSerializer):
    """Detailed read representation of an appointment."""

    location_name = serializers.CharField(source="location.name", read_only=True)
    location_slug = serializers.CharField(source="location.slug", read_only=True)
    location_timezone = serializers.CharField(source="location.timezone", read_only=True)
    service_name = serializers.CharField(source="service.name", read_only=True)
    duration_minutes = serializers.IntegerField(
        source="service.duration_minutes", read_only=True
    )
    provider_name = serializers.CharField(source="provider.display_name", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    customer_email = serializers.EmailField(source="customer.email", read_only=True)

    class Meta:
        model = Appointment
        fields = (
            "id",
            "reference_code",
            "status",
            "location",
            "location_name",
            "location_slug",
            "location_timezone",
            "service",
            "service_name",
            "duration_minutes",
            "provider",
            "provider_name",
            "customer",
            "customer_name",
            "customer_email",
            "start_at",
            "end_at",
            "notes",
            "rescheduled_from",
            "cancellation_reason",
            "cancelled_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields
