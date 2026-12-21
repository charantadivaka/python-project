"""Dynamic Exponential Moving Average (EMA) wait-time estimation engine."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from django.db.models import Q

from apps.organizations.models import Location, Service
from apps.queues.models import QueueEntry
from apps.scheduling.models import Provider


def branch_local_today(location: Location, now_utc: datetime | None = None) -> date:
    """Return current calendar date in the branch's IANA timezone."""
    effective_now = now_utc or datetime.now(timezone.utc)
    return effective_now.astimezone(ZoneInfo(location.timezone)).date()


def compute_ema_minutes(
    observed_durations_minutes: list[float],
    fallback_minutes: float,
    alpha: float = 0.35,
) -> float:
    """Compute EMA service duration in minutes (oldest -> newest sample)."""
    base = max(1.0, min(240.0, float(fallback_minutes)))
    if not observed_durations_minutes:
        return base

    ema = base
    for sample in observed_durations_minutes:
        clamped = max(1.0, min(240.0, float(sample)))
        ema = alpha * clamped + (1.0 - alpha) * ema
    return round(ema, 2)


def estimate_service_duration_minutes(location_id, service: Service) -> float:
    """Estimate service duration from the last 20 completed entries at the branch."""
    recent_completed = list(
        QueueEntry.objects.filter(
            location_id=location_id,
            service=service,
            status=QueueEntry.Status.COMPLETED,
            service_started_at__isnull=False,
            completed_at__isnull=False,
        )
        .order_by("-completed_at")[:20]
    )
    # Reverse to process oldest -> newest in EMA
    durations = [
        entry.service_duration_seconds / 60.0
        for entry in reversed(recent_completed)
        if entry.service_duration_seconds is not None
    ]
    return compute_ema_minutes(durations, fallback_minutes=float(service.duration_minutes))


def get_active_counter_count(location_id) -> int:
    """Return number of online providers serving at the branch (minimum 1)."""
    count = Provider.objects.filter(
        location_id=location_id,
        is_active=True,
        current_status__in=[Provider.Status.AVAILABLE, Provider.Status.BUSY],
    ).count()
    return max(count, 1)


def compute_ticket_position_and_eta(entry: QueueEntry) -> tuple[int, int]:
    """Return (1-indexed position in queue, estimated wait minutes) for a QueueEntry."""
    if entry.status in {QueueEntry.Status.CALLED, QueueEntry.Status.IN_SERVICE}:
        return (0, 0)
    if entry.status != QueueEntry.Status.WAITING:
        return (0, 0)

    ahead_entries = list(
        QueueEntry.objects.filter(
            location_id=entry.location_id,
            queue_date=entry.queue_date,
            status=QueueEntry.Status.WAITING,
        )
        .filter(
            Q(priority_score__gt=entry.priority_score)
            | Q(priority_score=entry.priority_score, joined_at__lt=entry.joined_at)
        )
        .select_related("service")
    )

    position = len(ahead_entries) + 1
    active_counters = get_active_counter_count(entry.location_id)

    service_ema_cache: dict[str, float] = {}
    total_ahead_minutes = 0.0
    for ahead in ahead_entries:
        sid = str(ahead.service_id)
        if sid not in service_ema_cache:
            service_ema_cache[sid] = estimate_service_duration_minutes(
                entry.location_id, ahead.service
            )
        total_ahead_minutes += service_ema_cache[sid]

    # Include half of a currently active service or minimal 1-minute floor when ahead > 0
    eta_minutes = round(total_ahead_minutes / active_counters)
    if ahead_entries and eta_minutes < 1:
        eta_minutes = 1
    return (position, eta_minutes)
