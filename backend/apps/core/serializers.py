"""Core serializers including AuditLog serialization."""
from rest_framework import serializers

from apps.core.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    """Read-only serializer for admin audit trail records."""

    actor_email = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "actor",
            "actor_email",
            "action",
            "entity_type",
            "entity_id",
            "metadata",
            "created_at",
        )
        read_only_fields = fields

    def get_actor_email(self, obj: AuditLog) -> str | None:
        return obj.actor.email if obj.actor_id else None
