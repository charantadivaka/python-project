"""Tests for Daylight Saving Time (DST), half-hour offsets, and cross-branch timezones."""
from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from apps.accounts.models import User
from apps.analytics.services import _resolve_scope, get_overview_kpis, get_peak_hours
from apps.appointments.models import Appointment
from apps.notifications.messages import format_appointment_local_time
from apps.organizations.models import Location, Service
from apps.queues.eta import branch_local_today
from apps.scheduling.models import Provider
from apps.scheduling.slot_engine import local_window_to_utc, slice_interval_to_slots


def test_spring_forward_dst_slots_continuous_utc() -> None:
    """US Spring Forward (2026-03-08) skips 02:00-02:59 EDT and yields 2 elapsed UTC hours."""
    iv = local_window_to_utc(
        date(2026, 3, 8),
        time(1, 0),
        time(4, 0),
        "America/New_York",
    )
    assert iv is not None
    assert iv.start == datetime(2026, 3, 8, 6, 0, tzinfo=timezone.utc)
    assert iv.end == datetime(2026, 3, 8, 8, 0, tzinfo=timezone.utc)
    assert (iv.end - iv.start) == timedelta(hours=2)

    slots = slice_interval_to_slots(iv, duration_minutes=30, step_minutes=30)
    assert len(slots) == 4
    assert slots[0] == (
        datetime(2026, 3, 8, 6, 0, tzinfo=timezone.utc),
        datetime(2026, 3, 8, 6, 30, tzinfo=timezone.utc),
    )
    assert slots[-1] == (
        datetime(2026, 3, 8, 7, 30, tzinfo=timezone.utc),
        datetime(2026, 3, 8, 8, 0, tzinfo=timezone.utc),
    )


def test_fall_back_dst_slots_continuous_utc() -> None:
    """US Fall Back (2026-11-01) spans 4 continuous UTC hours without duplicating slots."""
    iv = local_window_to_utc(
        date(2026, 11, 1),
        time(1, 0),
        time(4, 0),
        "America/New_York",
    )
    assert iv is not None
    assert iv.start == datetime(2026, 11, 1, 5, 0, tzinfo=timezone.utc)
    assert iv.end == datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)
    assert (iv.end - iv.start) == timedelta(hours=4)

    slots = slice_interval_to_slots(iv, duration_minutes=60, step_minutes=60)
    assert [s[0] for s in slots] == [
        datetime(2026, 11, 1, 5, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 1, 7, 0, tzinfo=timezone.utc),
        datetime(2026, 11, 1, 8, 0, tzinfo=timezone.utc),
    ]


def test_half_and_quarter_hour_timezones_and_midnight_boundary() -> None:
    """Verify non-integer UTC offsets (IST, NPT) and branch-local date rollovers."""
    ist_window = local_window_to_utc(
        date(2026, 12, 22),
        time(9, 0),
        time(11, 0),
        "Asia/Kolkata",
    )
    assert ist_window is not None
    assert ist_window.start == datetime(2026, 12, 22, 3, 30, tzinfo=timezone.utc)
    assert ist_window.end == datetime(2026, 12, 22, 5, 30, tzinfo=timezone.utc)

    npt_window = local_window_to_utc(
        date(2026, 12, 22),
        time(9, 0),
        time(10, 0),
        "Asia/Kathmandu",
    )
    assert npt_window is not None
    assert npt_window.start == datetime(2026, 12, 22, 3, 15, tzinfo=timezone.utc)

    utc_instant = datetime(2026, 12, 22, 2, 0, tzinfo=timezone.utc)
    ny_loc = SimpleNamespace(timezone="America/New_York")
    kolkata_loc = SimpleNamespace(timezone="Asia/Kolkata")
    assert branch_local_today(ny_loc, now_utc=utc_instant) == date(2026, 12, 21)
    assert branch_local_today(kolkata_loc, now_utc=utc_instant) == date(2026, 12, 22)


def test_appointment_notifications_render_est_and_edt_accurately() -> None:
    """Message formatter uses correct EST vs EDT abbreviation across seasons."""
    winter_appt = SimpleNamespace(
        location=SimpleNamespace(timezone="America/New_York"),
        start_at=datetime(2026, 1, 15, 14, 30, tzinfo=timezone.utc),  # 09:30 AM EST
    )
    summer_appt = SimpleNamespace(
        location=SimpleNamespace(timezone="America/New_York"),
        start_at=datetime(2026, 7, 15, 13, 30, tzinfo=timezone.utc),  # 09:30 AM EDT
    )
    assert "09:30 AM EST" in format_appointment_local_time(winter_appt)
    assert "09:30 AM EDT" in format_appointment_local_time(summer_appt)


def test_analytics_resolve_scope_respects_dst_23h_and_25h_days() -> None:
    """Analytics branch scope converts local calendar dates to 23h/25h UTC windows on DST."""
    fake_loc = SimpleNamespace(slug="downtown", timezone="America/New_York")
    with patch("apps.analytics.services.get_object_or_404", return_value=fake_loc):
        _, spring_start, spring_end = _resolve_scope(
            date(2026, 3, 8),
            date(2026, 3, 8),
            "downtown",
        )
        _, fall_start, fall_end = _resolve_scope(
            date(2026, 11, 1),
            date(2026, 11, 1),
            "downtown",
        )

    assert (spring_end - spring_start) == timedelta(hours=23)
    assert (fall_end - fall_start) == timedelta(hours=25)


@pytest.mark.django_db
def test_multi_timezone_peak_hours_and_dst_window_aggregation() -> None:
    """Peak-hour analytics bucket bookings in each branch's local timezone."""
    customer = User.objects.create_user(
        email="tzcust@example.com",
        password="StrongPassword123!",
        full_name="TZ Cust",
    )
    ny_loc = Location.objects.create(
        name="New York Branch",
        slug="ny-branch",
        timezone="America/New_York",
    )
    in_loc = Location.objects.create(
        name="Bengaluru Branch",
        slug="blr-branch",
        timezone="Asia/Kolkata",
    )
    ny_svc = Service.objects.create(location=ny_loc, name="NY Consult", duration_minutes=30)
    in_svc = Service.objects.create(location=in_loc, name="BLR Consult", duration_minutes=30)

    ny_doc = User.objects.create_user(
        email="nydoc@example.com",
        password="StrongPassword123!",
        full_name="Dr NY",
        role=User.Role.PROVIDER,
    )
    in_doc = User.objects.create_user(
        email="indoc@example.com",
        password="StrongPassword123!",
        full_name="Dr BLR",
        role=User.Role.PROVIDER,
    )
    ny_prov = Provider.objects.create(user=ny_doc, location=ny_loc, display_name="Dr NY")
    in_prov = Provider.objects.create(user=in_doc, location=in_loc, display_name="Dr BLR")
    ny_prov.services.add(ny_svc)
    in_prov.services.add(in_svc)

    # 2026-03-08 (Spring Forward day): 14:00 UTC = 10:00 EDT in New York
    Appointment.objects.create(
        customer=customer,
        provider=ny_prov,
        service=ny_svc,
        location=ny_loc,
        start_at=datetime(2026, 3, 8, 14, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 3, 8, 14, 30, tzinfo=timezone.utc),
    )
    # 2026-03-08: 04:30 UTC = 10:00 IST in Bengaluru
    Appointment.objects.create(
        customer=customer,
        provider=in_prov,
        service=in_svc,
        location=in_loc,
        start_at=datetime(2026, 3, 8, 4, 30, tzinfo=timezone.utc),
        end_at=datetime(2026, 3, 8, 5, 0, tzinfo=timezone.utc),
    )

    ny_overview = get_overview_kpis(
        start_date=date(2026, 3, 8),
        end_date=date(2026, 3, 8),
        location_slug="ny-branch",
    )
    assert ny_overview["total_appointments"] == 1

    peak_all = get_peak_hours(
        start_date=date(2026, 3, 8),
        end_date=date(2026, 3, 8),
    )
    hour_10 = next(item for item in peak_all["hours"] if item["hour"] == 10)
    assert hour_10["appointments"] == 2
