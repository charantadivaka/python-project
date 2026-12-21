"""Timezone-aware slot availability engine subtracting time-off, bookings, and holds."""
import json
import logging
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable
from uuid import UUID
from zoneinfo import ZoneInfo

import redis
from django.conf import settings
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from apps.appointments.models import ACTIVE_APPOINTMENT_STATUSES, Appointment
from apps.organizations.models import Location, Service
from apps.scheduling.models import AvailabilityRule, Provider, TimeOff

logger = logging.getLogger(__name__)

SLOT_HOLD_PREFIX = "slot_hold"


@dataclass(frozen=True)
class UtcInterval:
    """Half-open UTC interval [start, end)."""

    start: datetime
    end: datetime

    @property
    def is_valid(self) -> bool:
        return self.start < self.end


@dataclass(frozen=True)
class AvailableSlot:
    """Bookable slot returned to API consumers."""

    provider_id: str
    provider_name: str
    start_at: datetime
    end_at: datetime
    local_start: str
    local_end: str


def slot_hold_redis_key(provider_id: UUID | str, start_at: datetime) -> str:
    """Canonical Redis key for a short-lived slot reservation hold."""
    utc_start = start_at.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{SLOT_HOLD_PREFIX}:{provider_id}:{utc_start}"


def local_window_to_utc(
    target_date: date,
    start_t: time,
    end_t: time,
    tz_name: str,
) -> UtcInterval | None:
    """Convert a branch-local date + time window into a UTC interval (DST-safe)."""
    tz = ZoneInfo(tz_name)
    local_start = datetime.combine(target_date, start_t, tzinfo=tz)
    local_end = datetime.combine(target_date, end_t, tzinfo=tz)
    start_utc = local_start.astimezone(timezone.utc)
    end_utc = local_end.astimezone(timezone.utc)
    if start_utc >= end_utc:
        return None
    return UtcInterval(start=start_utc, end=end_utc)


def merge_intervals(intervals: Iterable[UtcInterval]) -> list[UtcInterval]:
    """Sort and merge overlapping or adjacent intervals."""
    valid = sorted((iv for iv in intervals if iv.is_valid), key=lambda x: (x.start, x.end))
    if not valid:
        return []

    merged: list[UtcInterval] = [valid[0]]
    for current in valid[1:]:
        last = merged[-1]
        if current.start <= last.end:
            merged[-1] = UtcInterval(last.start, max(last.end, current.end))
        else:
            merged.append(current)
    return merged


def subtract_intervals(
    base_intervals: Iterable[UtcInterval],
    blocked_intervals: Iterable[UtcInterval],
) -> list[UtcInterval]:
    """Subtract blocked intervals from base intervals, returning open UTC windows."""
    bases = merge_intervals(base_intervals)
    blocks = merge_intervals(blocked_intervals)
    if not bases:
        return []
    if not blocks:
        return bases

    result: list[UtcInterval] = []
    for base in bases:
        cursor = base.start
        for block in blocks:
            if block.end <= cursor:
                continue
            if block.start >= base.end:
                break
            if block.start > cursor:
                result.append(UtcInterval(cursor, min(block.start, base.end)))
            cursor = max(cursor, block.end)
            if cursor >= base.end:
                break
        if cursor < base.end:
            result.append(UtcInterval(cursor, base.end))
    return result


def slice_interval_to_slots(
    interval: UtcInterval,
    *,
    duration_minutes: int,
    buffer_before_minutes: int = 0,
    buffer_after_minutes: int = 0,
    step_minutes: int = 15,
    min_start_utc: datetime | None = None,
) -> list[tuple[datetime, datetime]]:
    """Slice an open UTC interval into bookable (start_at, end_at) pairs."""
    if not interval.is_valid or duration_minutes <= 0 or step_minutes <= 0:
        return []

    duration = timedelta(minutes=duration_minutes)
    buf_before = timedelta(minutes=buffer_before_minutes)
    buf_after = timedelta(minutes=buffer_after_minutes)
    step = timedelta(minutes=step_minutes)

    earliest = interval.start + buf_before
    if min_start_utc is not None and min_start_utc > earliest:
        earliest = min_start_utc

    # Align candidate start to the next step boundary on or after earliest
    candidate = earliest.replace(second=0, microsecond=0)
    if earliest > candidate:
        candidate += timedelta(minutes=1)
    remainder = int(candidate.timestamp() // 60) % step_minutes
    if remainder != 0:
        candidate += timedelta(minutes=step_minutes - remainder)

    slots: list[tuple[datetime, datetime]] = []
    while candidate + duration + buf_after <= interval.end:
        if candidate - buf_before >= interval.start:
            slots.append((candidate, candidate + duration))
        candidate += step

    return slots


def get_active_hold_intervals(
    provider_ids: list[str],
    *,
    buffer_before_minutes: int = 0,
    buffer_after_minutes: int = 0,
) -> dict[str, list[UtcInterval]]:
    """Read active Redis slot holds for providers; degrades gracefully if Redis is down."""
    if not provider_ids:
        return {}

    holds_by_provider: dict[str, list[UtcInterval]] = {pid: [] for pid in provider_ids}
    buf_before = timedelta(minutes=buffer_before_minutes)
    buf_after = timedelta(minutes=buffer_after_minutes)

    try:
        client = redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=1,
            socket_timeout=1,
            decode_responses=True,
        )
        try:
            for pid in provider_ids:
                pattern = f"{SLOT_HOLD_PREFIX}:{pid}:*"
                keys = list(client.scan_iter(match=pattern, count=100))
                if not keys:
                    continue
                values = client.mget(keys)
                for raw in values:
                    if not raw:
                        continue
                    try:
                        payload = json.loads(raw)
                        start_dt = datetime.fromisoformat(payload["start"])
                        end_dt = datetime.fromisoformat(payload["end"])
                        holds_by_provider[pid].append(
                            UtcInterval(start_dt - buf_before, end_dt + buf_after)
                        )
                    except (KeyError, ValueError, TypeError):
                        continue
        finally:
            client.close()
    except redis.RedisError as exc:
        logger.warning("Skipping Redis slot hold lookup due to Redis error: %s", exc)

    return holds_by_provider


def compute_available_slots(
    *,
    location: Location,
    service: Service,
    target_date: date,
    provider_id: UUID | None = None,
    now_utc: datetime | None = None,
    step_minutes: int = 15,
    extra_blocked_by_provider: dict[str, list[UtcInterval]] | None = None,
) -> list[AvailableSlot]:
    """Compute available bookable slots for a branch, service, and local date."""
    if not location.is_active or not service.is_active or service.location_id != location.id:
        return []

    providers_qs = Provider.objects.filter(
        location=location,
        services=service,
        is_active=True,
    )
    if provider_id is not None:
        providers_qs = providers_qs.filter(id=provider_id)
    providers = list(providers_qs.distinct())
    if not providers:
        return []

    tz = ZoneInfo(location.timezone)
    day_start_utc = datetime.combine(target_date, time.min, tzinfo=tz).astimezone(timezone.utc)
    day_end_utc = datetime.combine(
        target_date + timedelta(days=1), time.min, tzinfo=tz
    ).astimezone(timezone.utc)

    # Pad query window by service buffers to capture boundary-adjacent bookings
    pad = timedelta(
        minutes=max(service.buffer_before_minutes, service.buffer_after_minutes) + 60
    )
    query_start = day_start_utc - pad
    query_end = day_end_utc + pad

    rules = AvailabilityRule.objects.filter(
        provider__in=providers,
        day_of_week=target_date.weekday(),
        is_active=True,
    )
    rules_by_provider: dict[str, list[AvailabilityRule]] = {}
    for rule in rules:
        rules_by_provider.setdefault(str(rule.provider_id), []).append(rule)

    time_offs = TimeOff.objects.filter(
        provider__in=providers,
        start_at__lt=query_end,
        end_at__gt=query_start,
    )
    blocked_by_provider: dict[str, list[UtcInterval]] = {}
    for block in time_offs:
        blocked_by_provider.setdefault(str(block.provider_id), []).append(
            UtcInterval(
                block.start_at.astimezone(timezone.utc),
                block.end_at.astimezone(timezone.utc),
            )
        )

    appointments = Appointment.objects.filter(
        provider__in=providers,
        status__in=ACTIVE_APPOINTMENT_STATUSES,
        effective_range__overlap=DateTimeTZRange(query_start, query_end, "[)"),
    ).only("provider_id", "effective_range")
    for appt in appointments:
        if appt.effective_range and appt.effective_range.lower and appt.effective_range.upper:
            blocked_by_provider.setdefault(str(appt.provider_id), []).append(
                UtcInterval(
                    appt.effective_range.lower.astimezone(timezone.utc),
                    appt.effective_range.upper.astimezone(timezone.utc),
                )
            )

    provider_ids = [str(p.id) for p in providers]
    if extra_blocked_by_provider is not None:
        holds_by_provider = extra_blocked_by_provider
    else:
        holds_by_provider = get_active_hold_intervals(
            provider_ids,
            buffer_before_minutes=service.buffer_before_minutes,
            buffer_after_minutes=service.buffer_after_minutes,
        )

    effective_now = now_utc or datetime.now(timezone.utc)
    results: list[AvailableSlot] = []

    for provider in providers:
        pid = str(provider.id)
        base_windows: list[UtcInterval] = []
        for rule in rules_by_provider.get(pid, []):
            utc_iv = local_window_to_utc(
                target_date,
                rule.start_time,
                rule.end_time,
                location.timezone,
            )
            if utc_iv is not None:
                base_windows.append(utc_iv)

        if not base_windows:
            continue

        blocked = blocked_by_provider.get(pid, []) + holds_by_provider.get(pid, [])
        open_windows = subtract_intervals(base_windows, blocked)

        for window in open_windows:
            for start_at, end_at in slice_interval_to_slots(
                window,
                duration_minutes=service.duration_minutes,
                buffer_before_minutes=service.buffer_before_minutes,
                buffer_after_minutes=service.buffer_after_minutes,
                step_minutes=step_minutes,
                min_start_utc=effective_now,
            ):
                results.append(
                    AvailableSlot(
                        provider_id=pid,
                        provider_name=provider.display_name,
                        start_at=start_at,
                        end_at=end_at,
                        local_start=start_at.astimezone(tz).strftime("%H:%M"),
                        local_end=end_at.astimezone(tz).strftime("%H:%M"),
                    )
                )

    results.sort(key=lambda s: (s.start_at, s.provider_name))
    return results
