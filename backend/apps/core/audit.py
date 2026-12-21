"""Audit logging helper for recording sensitive domain events."""
import logging
from typing import Any

from apps.core.models import AuditLog

logger = logging.getLogger(__name__)


def record_audit_event(
    *,
    actor,
    action: str,
    entity_type: str,
    entity_id: Any = "",
    metadata: dict[str, Any] | None = None,
) -> AuditLog | None:
    """Persist an AuditLog entry safely inside or alongside domain operations."""
    resolved_actor = actor if (actor and getattr(actor, "is_authenticated", False)) else None
    try:
        return AuditLog.objects.create(
            actor=resolved_actor,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else "",
            metadata=metadata or {},
        )
    except Exception as exc:
        logger.warning("Failed to record audit event (%s): %s", action, exc)
        return None
