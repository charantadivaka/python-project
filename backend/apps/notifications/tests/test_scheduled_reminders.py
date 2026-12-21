"""Tests for scheduled 24h/1h appointment reminders and no-show auto-sweeper."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from django.conf import settings
from django.test import override_settings

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.notifications.tasks import (
    reminder_windows,
    send_upcoming_appointment_reminders,
    sweep_stale_appointments,
)
from apps.organizations.models import Location, Service
from apps.scheduling.models import Provider


def test_reminder_windows_and_beat_schedule_configuration() -> None:
    """Reminder windows compute exact bounds and Celery Beat registers both tasks."""
    now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
    (w24_start, w24_end), (w1_start, w1_end) = reminder_windows(now)

    assert w24_start == datetime(2026, 12, 23, 11, 45, tzinfo=timezone.utc)
    assert w24_end == datetime(2026, 12, 23, 12, 15, tzinfo=timezone.utc)
    assert w1_start == datetime(2026, 12, 22, 12, 45, tzinfo=timezone.utc)
    assert w1_end == datetime(2026, 12, 22, 13, 15, tzinfo=timezone.utc)

    assert "send-upcoming-appointment-reminders" in settings.CELERY_BEAT_SCHEDULE
    assert "sweep-stale-appointments" in settings.CELERY_BEAT_SCHEDULE


@pytest.mark.django_db
def test_scheduled_reminders_and_no_show_sweeper() -> None:
    """Beat sweeps remind CONFIRMED appointments once, skip CANCELLED, and mark stale NO_SHOW."""
    now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)

    customer = User.objects.create_user(
        email="cust@example.com",
        password="StrongPassword123!",
        full_name="Customer",
        phone_number="+15551234567",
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
    svc = Service.objects.create(location=loc, name="Consult", duration_minutes=30)
    prov = Provider.objects.create(user=prov_user, location=loc, display_name="Dr. Maya")

    # 24h upcoming CONFIRMED
    appt_24h = Appointment.objects.create(
        customer=customer,
        provider=prov,
        service=svc,
        location=loc,
        start_at=now + timedelta(hours=24),
        end_at=now + timedelta(hours=24, minutes=30),
        status=Appointment.Status.CONFIRMED,
    )
    # 1h upcoming CONFIRMED
    appt_1h = Appointment.objects.create(
        customer=customer,
        provider=prov,
        service=svc,
        location=loc,
        start_at=now + timedelta(hours=1),
        end_at=now + timedelta(hours=1, minutes=30),
        status=Appointment.Status.CONFIRMED,
    )
    # 24h upcoming CANCELLED (must be skipped)
    Appointment.objects.create(
        customer=customer,
        provider=prov,
        service=svc,
        location=loc,
        start_at=now + timedelta(hours=24, minutes=5),
        end_at=now + timedelta(hours=24, minutes=35),
        status=Appointment.Status.CANCELLED,
    )
    # Overdue un-checked-in appointment (20 mins past start > 15m grace)
    stale_appt = Appointment.objects.create(
        customer=customer,
        provider=prov,
        service=svc,
        location=loc,
        start_at=now - timedelta(minutes=20),
        end_at=now + timedelta(minutes=10),
        status=Appointment.Status.CONFIRMED,
    )

    with patch("apps.notifications.tasks.dispatch_appointment_event_task.delay") as mock_delay:
        first_run = send_upcoming_appointment_reminders(now_iso=now.isoformat())
        second_run = send_upcoming_appointment_reminders(now_iso=now.isoformat())

    assert first_run == {"reminded_24h": 1, "reminded_1h": 1}
    assert second_run == {"reminded_24h": 0, "reminded_1h": 0}
    assert mock_delay.call_count == 2

    appt_24h.refresh_from_db()
    appt_1h.refresh_from_db()
    assert appt_24h.reminder_24h_sent_at == now
    assert appt_1h.reminder_1h_sent_at == now

    with override_settings(APPOINTMENT_NO_SHOW_GRACE_MINUTES=15):
        swept_count = sweep_stale_appointments(now_iso=now.isoformat())

    assert swept_count == 1
    stale_appt.refresh_from_db()
    assert stale_appt.status == Appointment.Status.NO_SHOW
