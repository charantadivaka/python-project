"""Tests for analytics KPIs, rate math, caching fallback, and admin APIs."""
from datetime import date, datetime, time, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import IsAdmin
from apps.analytics.serializers import AnalyticsFilterSerializer
from apps.analytics.services import (
    cached_analytics,
    compute_rate_percent,
    compute_utilization_percent,
)
from apps.analytics.views import (
    AnalyticsBreakdownView,
    AnalyticsOverviewView,
    AnalyticsPeakHoursView,
    AnalyticsTrendsView,
)
from apps.appointments.models import Appointment
from apps.organizations.models import Location, Service
from apps.queues.models import QueueEntry
from apps.scheduling.models import AvailabilityRule, Provider


def test_rate_and_utilization_calculations() -> None:
    """Rate and utilization helpers handle zero denominators and clamping."""
    assert compute_rate_percent(0, 0) == 0.0
    assert compute_rate_percent(1, 4) == 25.0
    assert compute_utilization_percent(120, 0) == 0.0
    assert compute_utilization_percent(240, 480) == 50.0
    assert compute_utilization_percent(600, 480) == 100.0


def test_analytics_filter_serializer_defaults_and_range_validation() -> None:
    """AnalyticsFilterSerializer defaults last 30 days and validates start <= end."""
    ok = AnalyticsFilterSerializer(data={})
    assert ok.is_valid(), ok.errors
    assert (ok.validated_data["end_date"] - ok.validated_data["start_date"]).days == 29

    bad_order = AnalyticsFilterSerializer(
        data={"start_date": "2026-12-25", "end_date": "2026-12-20"}
    )
    assert not bad_order.is_valid()
    assert "start_date" in bad_order.errors

    too_long = AnalyticsFilterSerializer(
        data={"start_date": "2025-01-01", "end_date": "2026-12-20"}
    )
    assert not too_long.is_valid()


def test_cached_analytics_degrades_gracefully_when_cache_errors() -> None:
    """Cache read/write failures fall back to computing analytics directly."""
    with (
        patch("apps.analytics.services.cache.get", side_effect=RuntimeError("redis down")),
        patch("apps.analytics.services.cache.set", side_effect=RuntimeError("redis down")),
    ):
        res = cached_analytics("key", lambda: {"total": 42})
    assert res == {"total": 42}


def test_analytics_views_require_admin_permission() -> None:
    """All analytics endpoints require IsAdmin permission."""
    for view_cls in (
        AnalyticsOverviewView,
        AnalyticsTrendsView,
        AnalyticsPeakHoursView,
        AnalyticsBreakdownView,
    ):
        assert view_cls.permission_classes == [IsAdmin]


@pytest.mark.django_db
def test_analytics_endpoints_return_accurate_kpis_trends_peak_and_breakdown() -> None:
    """Verify overview, trends, peak hours, and breakdown metrics on real data."""
    admin_user = User.objects.create_user(
        email="admin@example.com",
        password="StrongPassword123!",
        full_name="Admin",
        role=User.Role.ADMIN,
    )
    customer = User.objects.create_user(
        email="cust@example.com",
        password="StrongPassword123!",
        full_name="Customer",
    )
    prov_user = User.objects.create_user(
        email="doc@example.com",
        password="StrongPassword123!",
        full_name="Dr. Maya",
        role=User.Role.PROVIDER,
    )

    loc = Location.objects.create(
        name="Downtown", slug="downtown", timezone="America/New_York"
    )
    svc = Service.objects.create(
        location=loc,
        name="Consult",
        duration_minutes=30,
        price=Decimal("50.00"),
    )
    prov = Provider.objects.create(user=prov_user, location=loc, display_name="Dr. Maya")
    prov.services.add(svc)

    target_day = date(2026, 12, 22)  # Tuesday
    AvailabilityRule.objects.create(
        provider=prov,
        day_of_week=target_day.weekday(),
        start_time=time(9, 0),
        end_time=time(11, 0),  # 120 mins scheduled capacity
    )

    # 1 completed + 1 cancelled + 1 no-show = 3 total (60 active mins / 120 capacity = 50%)
    Appointment.objects.create(
        customer=customer,
        provider=prov,
        service=svc,
        location=loc,
        start_at=datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc),  # 09:00 EST
        end_at=datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc),
        status=Appointment.Status.COMPLETED,
    )
    Appointment.objects.create(
        customer=customer,
        provider=prov,
        service=svc,
        location=loc,
        start_at=datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc),
        status=Appointment.Status.CANCELLED,
    )
    Appointment.objects.create(
        customer=customer,
        provider=prov,
        service=svc,
        location=loc,
        start_at=datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc),  # 10:00 EST
        end_at=datetime(2026, 12, 22, 15, 30, tzinfo=timezone.utc),
        status=Appointment.Status.NO_SHOW,
    )

    # 1 completed walk-in queue entry: 10m wait, 20m service
    q = QueueEntry.objects.create(
        location=loc,
        service=svc,
        provider=prov,
        customer=customer,
        customer_name="Walk In",
        queue_date=target_day,
        token_number="A-001",
        status=QueueEntry.Status.COMPLETED,
        service_started_at=datetime(2026, 12, 22, 15, 10, tzinfo=timezone.utc),
        completed_at=datetime(2026, 12, 22, 15, 30, tzinfo=timezone.utc),
    )
    QueueEntry.objects.filter(id=q.id).update(
        joined_at=datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)
    )

    client = APIClient()
    client.force_authenticate(user=customer)
    assert (
        client.get(reverse("analytics-overview")).status_code
        == status.HTTP_403_FORBIDDEN
    )

    client.force_authenticate(user=admin_user)
    params = {"start_date": "2026-12-22", "end_date": "2026-12-22", "location": "downtown"}

    overview = client.get(reverse("analytics-overview"), params)
    assert overview.status_code == status.HTTP_200_OK
    ov = overview.json()
    assert ov["total_appointments"] == 3
    assert ov["completed_appointments"] == 1
    assert ov["cancellation_rate_percent"] == 33.33
    assert ov["no_show_rate_percent"] == 33.33
    assert ov["utilization_percent"] == 50.0
    assert ov["walkin_queue_entries"] == 1
    assert ov["avg_wait_minutes"] == 10.0
    assert ov["avg_service_minutes"] == 20.0

    trends = client.get(reverse("analytics-trends"), params).json()
    assert trends["series"] == [
        {
            "date": "2026-12-22",
            "bookings": 3,
            "completed": 1,
            "cancelled": 1,
            "no_show": 1,
            "walkins": 1,
        }
    ]

    peak = client.get(reverse("analytics-peak-hours"), params).json()
    hour_9 = next(h for h in peak["hours"] if h["hour"] == 9)
    assert hour_9["appointments"] == 2

    breakdown = client.get(reverse("analytics-breakdown"), params).json()
    assert breakdown["by_service"][0]["estimated_revenue"] == "50.00"
    assert breakdown["by_provider"][0]["avg_service_minutes"] == 20.0
