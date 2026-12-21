"""Shared queue serialization snapshots used by REST views, consumers, and broadcasters."""
from apps.organizations.models import Location
from apps.queues.eta import branch_local_today, get_active_counter_count
from apps.queues.models import QueueEntry
from apps.queues.serializers import QueueEntrySerializer


def build_board_snapshot(location: Location) -> dict:
    """Build serialized lobby board snapshot for REST and WebSocket delivery."""
    today = branch_local_today(location)
    entries = list(
        QueueEntry.objects.filter(location=location, queue_date=today)
        .select_related("location", "service", "provider")
        .order_by("-priority_score", "joined_at")
    )
    now_serving = [
        e
        for e in entries
        if e.status in {QueueEntry.Status.CALLED, QueueEntry.Status.IN_SERVICE}
    ]
    waiting = [e for e in entries if e.status == QueueEntry.Status.WAITING]
    skipped = [e for e in entries if e.status == QueueEntry.Status.SKIPPED]

    return {
        "location": location.slug,
        "location_name": location.name,
        "timezone": location.timezone,
        "queue_date": today.isoformat(),
        "active_counters": get_active_counter_count(location.id),
        "now_serving": QueueEntrySerializer(now_serving, many=True).data,
        "waiting": QueueEntrySerializer(waiting, many=True).data,
        "skipped": QueueEntrySerializer(skipped, many=True).data,
    }


def get_board_snapshot_by_slug(location_slug: str) -> dict | None:
    """Look up an active branch and build its board snapshot, or return None."""
    location = Location.objects.filter(slug=location_slug, is_active=True).first()
    if location is None:
        return None
    return build_board_snapshot(location)


def get_ticket_snapshot(ticket_id: str) -> dict | None:
    """Return serialized ticket payload with live position & ETA, or None."""
    entry = (
        QueueEntry.objects.filter(id=ticket_id)
        .select_related("location", "service", "provider")
        .first()
    )
    if entry is None:
        return None
    return QueueEntrySerializer(entry).data
