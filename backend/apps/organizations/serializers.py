"""Serializers for branch locations and service catalog."""
from rest_framework import serializers

from apps.core.validators import validate_iana_timezone
from apps.organizations.models import Location, Service


class LocationSerializer(serializers.ModelSerializer):
    """Serializer for branch locations."""

    class Meta:
        model = Location
        fields = (
            "id",
            "name",
            "slug",
            "address",
            "phone_number",
            "timezone",
            "checkin_window_minutes",
            "max_walkin_queue_size",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_timezone(self, value: str) -> str:
        return validate_iana_timezone(value)


class ServiceSerializer(serializers.ModelSerializer):
    """Serializer for branch services."""

    location_name = serializers.CharField(source="location.name", read_only=True)
    total_slot_minutes = serializers.IntegerField(read_only=True)

    class Meta:
        model = Service
        fields = (
            "id",
            "location",
            "location_name",
            "name",
            "description",
            "duration_minutes",
            "buffer_before_minutes",
            "buffer_after_minutes",
            "total_slot_minutes",
            "queue_prefix",
            "price",
            "is_walkin_enabled",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "location_name", "total_slot_minutes", "created_at", "updated_at")

    def validate_queue_prefix(self, value: str) -> str:
        return value.strip().upper()
