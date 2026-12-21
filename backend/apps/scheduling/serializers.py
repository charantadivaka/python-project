"""Serializers for providers, availability rules, and time-off exceptions."""
from typing import Any

from rest_framework import serializers

from apps.scheduling.models import AvailabilityRule, Provider, TimeOff


class ProviderPublicSerializer(serializers.ModelSerializer):
    """Public directory representation of an active provider."""

    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = Provider
        fields = (
            "id",
            "display_name",
            "bio",
            "avatar",
            "location",
            "location_name",
            "services",
            "is_accepting_walkins",
            "current_status",
        )
        read_only_fields = fields


class ProviderAdminSerializer(serializers.ModelSerializer):
    """Admin serializer validating branch-service alignment for providers."""

    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = Provider
        fields = (
            "id",
            "user",
            "location",
            "location_name",
            "services",
            "display_name",
            "bio",
            "avatar",
            "is_accepting_walkins",
            "current_status",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "location_name", "created_at", "updated_at")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        location = attrs.get("location") or getattr(self.instance, "location", None)
        services = attrs.get("services")
        if location and services is not None:
            mismatched = [svc.name for svc in services if svc.location_id != location.id]
            if mismatched:
                raise serializers.ValidationError(
                    {
                        "services": (
                            "All assigned services must belong to the provider's location. "
                            f"Mismatched: {', '.join(mismatched)}"
                        )
                    }
                )
        return attrs


class AvailabilityRuleSerializer(serializers.ModelSerializer):
    """Serializer for recurring weekly availability windows."""

    day_name = serializers.CharField(source="get_day_of_week_display", read_only=True)

    class Meta:
        model = AvailabilityRule
        fields = (
            "id",
            "provider",
            "day_of_week",
            "day_name",
            "start_time",
            "end_time",
            "is_active",
        )
        read_only_fields = ("id", "day_name")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        start_time = attrs.get("start_time") or getattr(self.instance, "start_time", None)
        end_time = attrs.get("end_time") or getattr(self.instance, "end_time", None)
        if start_time and end_time and start_time >= end_time:
            raise serializers.ValidationError(
                {"end_time": "end_time must be strictly after start_time."}
            )

        provider = attrs.get("provider") or getattr(self.instance, "provider", None)
        day_of_week = (
            attrs["day_of_week"]
            if "day_of_week" in attrs
            else getattr(self.instance, "day_of_week", None)
        )
        is_active = (
            attrs["is_active"]
            if "is_active" in attrs
            else getattr(self.instance, "is_active", True)
        )

        if (
            provider is not None
            and day_of_week is not None
            and is_active
            and start_time
            and end_time
        ):
            overlapping = AvailabilityRule.objects.filter(
                provider=provider,
                day_of_week=day_of_week,
                is_active=True,
                start_time__lt=end_time,
                end_time__gt=start_time,
            )
            if self.instance is not None:
                overlapping = overlapping.exclude(pk=self.instance.pk)
            if overlapping.exists():
                raise serializers.ValidationError(
                    "This availability window overlaps an existing active rule for the day."
                )

        return attrs


class TimeOffSerializer(serializers.ModelSerializer):
    """Serializer for provider time-off blocks."""

    class Meta:
        model = TimeOff
        fields = (
            "id",
            "provider",
            "start_at",
            "end_at",
            "reason",
            "created_at",
        )
        read_only_fields = ("id", "created_at")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        start_at = attrs.get("start_at") or getattr(self.instance, "start_at", None)
        end_at = attrs.get("end_at") or getattr(self.instance, "end_at", None)
        if start_at and end_at and start_at >= end_at:
            raise serializers.ValidationError(
                {"end_at": "end_at must be strictly after start_at."}
            )
        return attrs


class SlotQuerySerializer(serializers.Serializer):
    """Validate query parameters for available slot lookups."""

    location = serializers.SlugField()
    service = serializers.UUIDField()
    date = serializers.DateField()
    provider = serializers.UUIDField(required=False)

