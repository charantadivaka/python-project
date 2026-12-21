"""Tests for timezone-aware slot generation engine and /api/v1/slots/ API."""
from datetime import date, datetime, time, timedelta, timezone
from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.organizations.models import Location, Service
from apps.scheduling.models import AvailabilityRule, Provider, TimeOff
from apps.scheduling.serializers import SlotQuerySerializer
from apps.scheduling.slot_engine import (
    UtcInterval,
    local_window_to_utc,
    slice_interval_to_slots,
    subtract_intervals,
)


def test_subtract_intervals_handles_splits_and_contiguous_bounds() -> None:
    """Blocked intervals split base windows while touching bounds stay available."""
    base = [
        UtcInterval(
            datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc),
            datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc),
        )
    ]
    blocked = [
        UtcInterval(
            datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc),
            datetime(2026, 12, 22, 11, 0, tzinfo=timezone.utc),
        ),
        UtcInterval(
            datetime(2026, 12, 22, 10, 30, tzinfo=timezone.utc),
            datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc),
        ),
        # Touching end boundary [17:00, 18:00) must not alter [12:00, 17:00)
        UtcInterval(
            datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc),
            datetime(2026, 12, 22, 18, 0, tzinfo=timezone.utc),
        ),
    ]

    open_windows = subtract_intervals(base, blocked)
    assert open_windows == [
        UtcInterval(
            datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc),
            datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc),
        ),
        UtcInterval(
            datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc),
            datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc),
        ),
    ]


def test_local_window_to_utc_handles_est_edt_and_dst_transitions() -> None:
    """Branch-local windows convert accurately across EST, EDT, and DST transition days."""
    # Standard Time (EST = UTC-5)
    est = local_window_to_utc(date(2026, 1, 15), time(9, 0), time(12, 0), "America/New_York")
    assert est is not None
    assert est.start == datetime(2026, 1, 15, 14, 0, tzinfo=timezone.utc)
    assert est.end == datetime(2026, 1, 15, 17, 0, tzinfo=timezone.utc)

    # Daylight Saving Time (EDT = UTC-4)
    edt = local_window_to_utc(date(2026, 7, 15), time(9, 0), time(12, 0), "America/New_York")
    assert edt is not None
    assert edt.start == datetime(2026, 7, 15, 13, 0, tzinfo=timezone.utc)
    assert edt.end == datetime(2026, 7, 15, 16, 0, tzinfo=timezone.utc)

    # US Spring Forward (2026-03-08): 01:00 EST -> 04:00 EDT is only 2 elapsed UTC hours
    spring = local_window_to_utc(
        date(2026, 3, 8), time(1, 0), time(4, 0), "America/New_York"
    )
    assert spring is not None
    assert (spring.end - spring.start) == timedelta(hours=2)


def test_slice_interval_to_slots_respects_buffers_and_min_start() -> None:
    """Slicing honors buffer_before, buffer_after, step alignment, and past cutoffs."""
    window = UtcInterval(
        datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc),
        datetime(2026, 12, 22, 10, 30, tzinfo=timezone.utc),
    )
    # 30m duration + 5m before + 10m after = 45m span; min_start=09:16:05 -> aligns to 09:30
    slots = slice_interval_to_slots(
        window,
        duration_minutes=30,
        buffer_before_minutes=5,
        buffer_after_minutes=10,
        step_minutes=15,
        min_start_utc=datetime(2026, 12, 22, 9, 16, 5, tzinfo=timezone.utc),
    )
    assert slots == [
        (
            datetime(2026, 12, 22, 9, 30, tzinfo=timezone.utc),
            datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc),
        ),
        (
            datetime(2026, 12, 22, 9, 45, tzinfo=timezone.utc),
            datetime(2026, 12, 22, 10, 15, tzinfo=timezone.utc),
        ),
    ]


def test_slot_query_serializer_validation() -> None:
    """SlotQuerySerializer validates required location, service UUID, and date."""
    bad = SlotQuerySerializer(data={"location": "downtown", "date": "not-a-date"})
    assert not bad.is_valid()
    assert "service" in bad.errors
    assert "date" in bad.errors


@pytest.mark.django_db
def test_slots_endpoint_subtracts_timeoff_bookings_and_holds() -> None:
    """GET /api/v1/slots/ excludes time-off, active bookings, and Redis slot holds."""
    customer = User.objects.create_user(
        email="cust@example.com", password="StrongPassword123!", full_name="Cust"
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
        buffer_after_minutes=0,
    )
    provider = Provider.objects.create(
        user=prov_user, location=loc, display_name="Dr. Maya"
    )
    provider.services.add(svc)

    # Tuesday 2026-12-22 09:00-12:00 EST (14:00-17:00 UTC)
    AvailabilityRule.objects.create(
        provider=provider,
        day_of_week=AvailabilityRule.DayOfWeek.TUESDAY,
        start_time=time(9, 0),
        end_time=time(12, 0),
    )

    # Book 09:00-09:30 EST (14:00-14:30 UTC)
    Appointment.objects.create(
        customer=customer,
        provider=provider,
        service=svc,
        location=loc,
        start_at=datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc),
    )

    # TimeOff 11:00-12:00 EST (16:00-17:00 UTC)
    TimeOff.objects.create(
        provider=provider,
        start_at=datetime(2026, 12, 22, 16, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc),
    )

    # Mock active Redis hold on 10:00-10:30 EST (15:00-15:30 UTC)
    mock_holds = {
        str(provider.id): [
            UtcInterval(
                datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc),
                datetime(2026, 12, 22, 15, 30, tzinfo=timezone.utc),
            )
        ]
    }
    fixed_now = datetime(2026, 12, 22, 13, 0, tzinfo=timezone.utc)

    with (
        patch(
            "apps.scheduling.slot_engine.get_active_hold_intervals",
            return_value=mock_holds,
        ),
        patch("apps.scheduling.slot_engine.datetime") as mock_dt,
    ):
        mock_dt.now.return_value = fixed_now
        mock_dt.combine = datetime.combine
        mock_dt.fromisoformat = datetime.fromisoformat

        resp = APIClient().get(
            reverse("available-slots"),
            {"location": "downtown", "service": str(svc.id), "date": "2026-12-22"},
        )

    assert resp.status_code == status.HTTP_200_OK
    local_starts = [slot["local_start"] for slot in resp.json()["slots"]]
    # Remaining open windows: 09:30-10:00 and 10:30-11:00
    assert local_starts == ["09:30", "10:30"]
