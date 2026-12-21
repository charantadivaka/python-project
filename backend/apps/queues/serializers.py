"""Serializers for queue join, check-in, ticket status, and lobby board."""
from rest_framework import serializers

from apps.queues.eta import compute_ticket_position_and_eta
from apps.queues.models import QueueEntry


class WalkInJoinSerializer(serializers.Serializer):
    """Input payload for joining a branch walk-in queue."""

    location = serializers.SlugField()
    service = serializers.UUIDField()
    customer_name = serializers.CharField(
        required=False, allow_blank=True, max_length=150, default=""
    )
    customer_phone = serializers.CharField(
        required=False, allow_blank=True, max_length=20, default=""
    )
    provider = serializers.UUIDField(required=False, allow_null=True, default=None)


class AppointmentCheckInSerializer(serializers.Serializer):
    """Input payload for checking in a scheduled appointment by reference code."""

    reference_code = serializers.CharField(max_length=12)


class CallNextSerializer(serializers.Serializer):
    """Input payload for calling the next waiting ticket at a branch."""

    service = serializers.UUIDField(required=False, allow_null=True, default=None)
    counter_label = serializers.CharField(
        required=False, allow_blank=True, max_length=50, default=""
    )


class QueueEntrySerializer(serializers.ModelSerializer):
    """Full ticket representation including live queue position and ETA."""

    location_name = serializers.CharField(source="location.name", read_only=True)
    location_slug = serializers.CharField(source="location.slug", read_only=True)
    service_name = serializers.CharField(source="service.name", read_only=True)
    provider_name = serializers.SerializerMethodField()
    position = serializers.SerializerMethodField()
    estimated_wait_minutes = serializers.SerializerMethodField()

    class Meta:
        model = QueueEntry
        fields = (
            "id",
            "location",
            "location_name",
            "location_slug",
            "service",
            "service_name",
            "provider",
            "provider_name",
            "appointment",
            "customer_name",
            "queue_date",
            "token_number",
            "priority_score",
            "status",
            "counter_label",
            "recall_count",
            "position",
            "estimated_wait_minutes",
            "joined_at",
            "called_at",
            "service_started_at",
            "completed_at",
        )
        read_only_fields = fields

    def get_provider_name(self, obj: QueueEntry) -> str | None:
        return obj.provider.display_name if obj.provider_id else None

    def _get_pos_eta(self, obj: QueueEntry) -> tuple[int, int]:
        cache_attr = "_cached_pos_eta"
        if not hasattr(obj, cache_attr):
            setattr(obj, cache_attr, compute_ticket_position_and_eta(obj))
        return getattr(obj, cache_attr)

    def get_position(self, obj: QueueEntry) -> int:
        return self._get_pos_eta(obj)[0]

    def get_estimated_wait_minutes(self, obj: QueueEntry) -> int:
        return self._get_pos_eta(obj)[1]
