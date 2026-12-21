"""Analytics aggregation queries with Redis caching and timezone awareness."""
import csv
import io
import logging
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Callable
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404

from apps.appointments.models import Appointment
from apps.organizations.models import Location
from apps.queues.models import QueueEntry
from apps.scheduling.models import AvailabilityRule

logger = logging.getLogger(__name__)

ANALYTICS_CACHE_TTL_SECONDS = 120


def compute_rate_percent(numerator: int, denominator: int) -> float:
    """Safely compute a percentage rounded to 2 decimals."""
    if denominator <= 0:
        return 0.0
    return round((numerator / denominator) * 100.0, 2)


def compute_utilization_percent(booked_minutes: float, available_minutes: float) -> float:
    """Compute provider utilization clamped to [0, 100]%."""
    if available_minutes <= 0:
        return 0.0
    pct = (booked_minutes / available_minutes) * 100.0
    return round(min(100.0, max(0.0, pct)), 2)


def cached_analytics(
    cache_key: str,
    builder: Callable[[], dict | list],
    ttl_seconds: int = ANALYTICS_CACHE_TTL_SECONDS,
):
    """Read/write analytics payload from Redis cache, degrading gracefully if unavailable."""
    try:
        hit = cache.get(cache_key)
        if hit is not None:
            return hit
    except Exception as exc:
        logger.warning("Analytics cache read skipped: %s", exc)

    result = builder()

    try:
        cache.set(cache_key, result, timeout=ttl_seconds)
    except Exception as exc:
        logger.warning("Analytics cache write skipped: %s", exc)

    return result


def _resolve_scope(
    start_date: date,
    end_date: date,
    location_slug: str = "",
) -> tuple[Location | None, datetime, datetime]:
    location = None
    tz = ZoneInfo("UTC")
    if location_slug:
        location = get_object_or_404(Location, slug=location_slug)
        tz = ZoneInfo(location.timezone)

    start_utc = datetime.combine(start_date, time.min, tzinfo=tz).astimezone(timezone.utc)
    end_utc = datetime.combine(
        end_date + timedelta(days=1), time.min, tzinfo=tz
    ).astimezone(timezone.utc)
    return location, start_utc, end_utc


def _scheduled_capacity_minutes(
    start_date: date,
    end_date: date,
    location: Location | None,
) -> float:
    rules_qs = AvailabilityRule.objects.filter(
        is_active=True,
        provider__is_active=True,
    )
    if location is not None:
        rules_qs = rules_qs.filter(provider__location=location)

    minutes_by_weekday: dict[int, float] = defaultdict(float)
    for rule in rules_qs.only("day_of_week", "start_time", "end_time"):
        start_min = rule.start_time.hour * 60 + rule.start_time.minute
        end_min = rule.end_time.hour * 60 + rule.end_time.minute
        if end_min > start_min:
            minutes_by_weekday[rule.day_of_week] += float(end_min - start_min)

    total_minutes = 0.0
    cursor = start_date
    while cursor <= end_date:
        total_minutes += minutes_by_weekday.get(cursor.weekday(), 0.0)
        cursor += timedelta(days=1)
    return total_minutes


def get_overview_kpis(
    *,
    start_date: date,
    end_date: date,
    location_slug: str = "",
) -> dict:
    """Compute core KPI summary across appointments and live queues."""
    cache_key = f"analytics:overview:{location_slug or 'all'}:{start_date}:{end_date}"

    def _build() -> dict:
        location, start_utc, end_utc = _resolve_scope(
            start_date, end_date, location_slug
        )
        appt_qs = Appointment.objects.filter(
            start_at__gte=start_utc,
            start_at__lt=end_utc,
        )
        queue_qs = QueueEntry.objects.filter(
            queue_date__gte=start_date,
            queue_date__lte=end_date,
        )
        if location is not None:
            appt_qs = appt_qs.filter(location=location)
            queue_qs = queue_qs.filter(location=location)

        appt_agg = appt_qs.aggregate(
            total=Count("id"),
            confirmed=Count("id", filter=Q(status=Appointment.Status.CONFIRMED)),
            completed=Count("id", filter=Q(status=Appointment.Status.COMPLETED)),
            cancelled=Count("id", filter=Q(status=Appointment.Status.CANCELLED)),
            no_show=Count("id", filter=Q(status=Appointment.Status.NO_SHOW)),
            booked_minutes=Sum(
                "service__duration_minutes",
                filter=~Q(status=Appointment.Status.CANCELLED),
            ),
        )

        total_appts = appt_agg["total"] or 0
        cancelled_appts = appt_agg["cancelled"] or 0
        no_show_appts = appt_agg["no_show"] or 0
        booked_minutes = float(appt_agg["booked_minutes"] or 0)
        capacity_minutes = _scheduled_capacity_minutes(start_date, end_date, location)

        queue_agg = queue_qs.aggregate(
            total=Count("id"),
            walkins=Count("id", filter=Q(appointment__isnull=True)),
            scheduled=Count("id", filter=Q(appointment__isnull=False)),
            avg_wait=Avg(
                ExpressionWrapper(
                    F("service_started_at") - F("joined_at"),
                    output_field=DurationField(),
                ),
                filter=Q(service_started_at__isnull=False),
            ),
            avg_service=Avg(
                ExpressionWrapper(
                    F("completed_at") - F("service_started_at"),
                    output_field=DurationField(),
                ),
                filter=Q(
                    status=QueueEntry.Status.COMPLETED,
                    service_started_at__isnull=False,
                    completed_at__isnull=False,
                ),
            ),
        )

        avg_wait_td = queue_agg["avg_wait"]
        avg_service_td = queue_agg["avg_service"]

        return {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "location": location.slug if location else "all",
            "total_appointments": total_appts,
            "confirmed_appointments": appt_agg["confirmed"] or 0,
            "completed_appointments": appt_agg["completed"] or 0,
            "cancelled_appointments": cancelled_appts,
            "no_show_appointments": no_show_appts,
            "cancellation_rate_percent": compute_rate_percent(cancelled_appts, total_appts),
            "no_show_rate_percent": compute_rate_percent(no_show_appts, total_appts),
            "utilization_percent": compute_utilization_percent(
                booked_minutes, capacity_minutes
            ),
            "total_queue_entries": queue_agg["total"] or 0,
            "walkin_queue_entries": queue_agg["walkins"] or 0,
            "scheduled_queue_entries": queue_agg["scheduled"] or 0,
            "avg_wait_minutes": (
                round(avg_wait_td.total_seconds() / 60.0, 1) if avg_wait_td else 0.0
            ),
            "avg_service_minutes": (
                round(avg_service_td.total_seconds() / 60.0, 1)
                if avg_service_td
                else 0.0
            ),
        }

    return cached_analytics(cache_key, _build)


def get_daily_trends(
    *,
    start_date: date,
    end_date: date,
    location_slug: str = "",
) -> dict:
    """Return continuous day-by-day appointment and walk-in queue counts."""
    cache_key = f"analytics:trends:{location_slug or 'all'}:{start_date}:{end_date}"

    def _build() -> dict:
        location, start_utc, end_utc = _resolve_scope(
            start_date, end_date, location_slug
        )
        appt_qs = Appointment.objects.filter(
            start_at__gte=start_utc,
            start_at__lt=end_utc,
        )
        walkin_qs = QueueEntry.objects.filter(
            queue_date__gte=start_date,
            queue_date__lte=end_date,
            appointment__isnull=True,
        )
        if location is not None:
            appt_qs = appt_qs.filter(location=location)
            walkin_qs = walkin_qs.filter(location=location)

        tz = ZoneInfo(location.timezone) if location else ZoneInfo("UTC")
        appt_rows = (
            appt_qs.annotate(day=TruncDate("start_at", tzinfo=tz))
            .values("day")
            .annotate(
                bookings=Count("id"),
                completed=Count("id", filter=Q(status=Appointment.Status.COMPLETED)),
                cancelled=Count("id", filter=Q(status=Appointment.Status.CANCELLED)),
                no_show=Count("id", filter=Q(status=Appointment.Status.NO_SHOW)),
            )
        )
        appt_by_day = {row["day"]: row for row in appt_rows}

        walkin_rows = (
            walkin_qs.values("queue_date")
            .annotate(walkins=Count("id"))
        )
        walkins_by_day = {row["queue_date"]: row["walkins"] for row in walkin_rows}

        series: list[dict] = []
        cursor = start_date
        while cursor <= end_date:
            row = appt_by_day.get(cursor, {})
            series.append(
                {
                    "date": cursor.isoformat(),
                    "bookings": row.get("bookings", 0),
                    "completed": row.get("completed", 0),
                    "cancelled": row.get("cancelled", 0),
                    "no_show": row.get("no_show", 0),
                    "walkins": walkins_by_day.get(cursor, 0),
                }
            )
            cursor += timedelta(days=1)

        return {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "location": location.slug if location else "all",
            "series": series,
        }

    return cached_analytics(cache_key, _build)


def get_peak_hours(
    *,
    start_date: date,
    end_date: date,
    location_slug: str = "",
) -> dict:
    """Compute hourly demand (0..23) in branch timezone for bookings and queue joins."""
    cache_key = f"analytics:peak:{location_slug or 'all'}:{start_date}:{end_date}"

    def _build() -> dict:
        location, start_utc, end_utc = _resolve_scope(
            start_date, end_date, location_slug
        )
        appt_qs = Appointment.objects.filter(
            start_at__gte=start_utc,
            start_at__lt=end_utc,
        ).select_related("location")
        queue_qs = QueueEntry.objects.filter(
            queue_date__gte=start_date,
            queue_date__lte=end_date,
            appointment__isnull=True,
        ).select_related("location")

        if location is not None:
            appt_qs = appt_qs.filter(location=location)
            queue_qs = queue_qs.filter(location=location)

        appt_hours: dict[int, int] = defaultdict(int)
        for appt in appt_qs.only("start_at", "location__timezone"):
            hr = appt.start_at.astimezone(ZoneInfo(appt.location.timezone)).hour
            appt_hours[hr] += 1

        walkin_hours: dict[int, int] = defaultdict(int)
        for entry in queue_qs.only("joined_at", "location__timezone"):
            hr = entry.joined_at.astimezone(ZoneInfo(entry.location.timezone)).hour
            walkin_hours[hr] += 1

        hours = [
            {
                "hour": hr,
                "label": f"{hr:02d}:00",
                "appointments": appt_hours[hr],
                "walkins": walkin_hours[hr],
                "total": appt_hours[hr] + walkin_hours[hr],
            }
            for hr in range(24)
        ]

        return {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "location": location.slug if location else "all",
            "hours": hours,
        }

    return cached_analytics(cache_key, _build)


def get_service_and_provider_breakdown(
    *,
    start_date: date,
    end_date: date,
    location_slug: str = "",
) -> dict:
    """Compute per-service and per-provider volume, completions, and revenue."""
    cache_key = f"analytics:breakdown:{location_slug or 'all'}:{start_date}:{end_date}"

    def _build() -> dict:
        location, start_utc, end_utc = _resolve_scope(
            start_date, end_date, location_slug
        )
        appt_qs = Appointment.objects.filter(
            start_at__gte=start_utc,
            start_at__lt=end_utc,
        )
        queue_qs = QueueEntry.objects.filter(
            queue_date__gte=start_date,
            queue_date__lte=end_date,
            status=QueueEntry.Status.COMPLETED,
            service_started_at__isnull=False,
            completed_at__isnull=False,
            provider__isnull=False,
        )
        if location is not None:
            appt_qs = appt_qs.filter(location=location)
            queue_qs = queue_qs.filter(location=location)

        svc_rows = (
            appt_qs.values("service_id", "service__name", "location__name", "service__price")
            .annotate(
                bookings=Count("id"),
                completed=Count("id", filter=Q(status=Appointment.Status.COMPLETED)),
            )
            .order_by("-bookings")
        )
        by_service = [
            {
                "service_id": str(row["service_id"]),
                "service_name": row["service__name"],
                "location_name": row["location__name"],
                "bookings": row["bookings"],
                "completed": row["completed"],
                "estimated_revenue": str(
                    (row["service__price"] or Decimal("0.00")) * row["completed"]
                ),
            }
            for row in svc_rows
        ]

        prov_rows = (
            appt_qs.values("provider_id", "provider__display_name", "location__name")
            .annotate(
                total_bookings=Count("id"),
                completed_bookings=Count(
                    "id", filter=Q(status=Appointment.Status.COMPLETED)
                ),
                no_show_bookings=Count(
                    "id", filter=Q(status=Appointment.Status.NO_SHOW)
                ),
            )
            .order_by("-total_bookings")
        )

        prov_service_times = (
            queue_qs.values("provider_id")
            .annotate(
                avg_service=Avg(
                    ExpressionWrapper(
                        F("completed_at") - F("service_started_at"),
                        output_field=DurationField(),
                    )
                )
            )
        )
        avg_by_provider = {
            str(r["provider_id"]): round(r["avg_service"].total_seconds() / 60.0, 1)
            for r in prov_service_times
            if r["avg_service"] is not None
        }

        by_provider = [
            {
                "provider_id": str(row["provider_id"]),
                "provider_name": row["provider__display_name"],
                "location_name": row["location__name"],
                "total_bookings": row["total_bookings"],
                "completed_bookings": row["completed_bookings"],
                "no_show_bookings": row["no_show_bookings"],
                "avg_service_minutes": avg_by_provider.get(
                    str(row["provider_id"]), 0.0
                ),
            }
            for row in prov_rows
        ]

        return {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "location": location.slug if location else "all",
            "by_service": by_service,
            "by_provider": by_provider,
        }

    return cached_analytics(cache_key, _build)


def build_analytics_csv(
    *,
    start_date: date,
    end_date: date,
    location_slug: str = "",
) -> str:
    """Render overview KPIs, daily trends, and service breakdown into a CSV report."""
    overview = get_overview_kpis(
        start_date=start_date,
        end_date=end_date,
        location_slug=location_slug,
    )
    trends = get_daily_trends(
        start_date=start_date,
        end_date=end_date,
        location_slug=location_slug,
    )
    breakdown = get_service_and_provider_breakdown(
        start_date=start_date,
        end_date=end_date,
        location_slug=location_slug,
    )

    buffer = io.StringIO()
    writer = csv.writer(buffer)

    writer.writerow(["Section", "Metric", "Value"])
    for key in (
        "start_date",
        "end_date",
        "location",
        "total_appointments",
        "completed_appointments",
        "cancelled_appointments",
        "no_show_appointments",
        "cancellation_rate_percent",
        "no_show_rate_percent",
        "utilization_percent",
        "total_queue_entries",
        "walkin_queue_entries",
        "scheduled_queue_entries",
        "avg_wait_minutes",
        "avg_service_minutes",
    ):
        writer.writerow(["Overview", key, overview[key]])

    writer.writerow([])
    writer.writerow(["Date", "Bookings", "Completed", "Cancelled", "No Show", "Walk-Ins"])
    for row in trends["series"]:
        writer.writerow(
            [
                row["date"],
                row["bookings"],
                row["completed"],
                row["cancelled"],
                row["no_show"],
                row["walkins"],
            ]
        )

    writer.writerow([])
    writer.writerow(["Service", "Branch", "Bookings", "Completed", "Estimated Revenue"])
    for svc in breakdown["by_service"]:
        writer.writerow(
            [
                svc["service_name"],
                svc["location_name"],
                svc["bookings"],
                svc["completed"],
                svc["estimated_revenue"],
            ]
        )

    return buffer.getvalue()
