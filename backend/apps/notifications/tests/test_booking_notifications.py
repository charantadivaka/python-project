"""Tests for Celery notification tasks, idempotency, and booking hooks."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.test import override_settings

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.notifications.messages import render_appointment_message
from apps.notifications.models import NotificationLog
from apps.notifications.tasks import (
    dispatch_appointment_event_task,
    schedule_appointment_notification,
    send_notification_task,
)
from apps.organizations.models import Location, Service
from apps.scheduling.models import Provider


def test_render_appointment_message_uses_branch_local_timezone() -> None:
    """Rendered subject/body converts UTC start_at into the branch timezone."""
    fake_appt = SimpleNamespace(
        reference_code="APT-9F4K2M",
        start_at=datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc),  # 09:00 AM EST
        location=SimpleNamespace(name="Downtown Clinic", timezone="America/New_York"),
        service=SimpleNamespace(name="General Consultation"),
        provider=SimpleNamespace(display_name="Dr. Maya Lin"),
    )
    subject, body = render_appointment_message(
        fake_appt, NotificationLog.EventType.BOOKING_CONFIRMED
    )
    assert "APT-9F4K2M" in subject
    assert "09:00 AM" in body
    assert "Dr. Maya Lin" in body


def test_schedule_appointment_notification_registers_on_commit() -> None:
    """schedule_appointment_notification schedules task dispatch via on_commit."""
    with (
        patch("apps.notifications.tasks.transaction.on_commit") as mock_on_commit,
        patch("apps.notifications.tasks.dispatch_appointment_event_task.delay") as mock_delay,
    ):
        schedule_appointment_notification("appt-1", NotificationLog.EventType.BOOKING_CONFIRMED)
        mock_on_commit.assert_called_once()
        mock_delay.assert_not_called()
        callback = mock_on_commit.call_args[0][0]
        callback()
        mock_delay.assert_called_once_with(
            "appt-1", NotificationLog.EventType.BOOKING_CONFIRMED
        )


@pytest.mark.django_db
def test_send_notification_task_is_idempotent_and_respects_opt_in() -> None:
    """Running send_notification_task twice with the same key delivers only once."""
    with patch("apps.notifications.tasks.deliver_email") as mock_email:
        mock_email.return_value = SimpleNamespace(provider_message_id="msg-1")

        first = send_notification_task(
            channel=NotificationLog.Channel.EMAIL,
            event_type=NotificationLog.EventType.BOOKING_CONFIRMED,
            recipient_address="user@example.com",
            subject="Subj",
            body="Body",
            idempotency_key="unique-key-1",
        )
        second = send_notification_task(
            channel=NotificationLog.Channel.EMAIL,
            event_type=NotificationLog.EventType.BOOKING_CONFIRMED,
            recipient_address="user@example.com",
            subject="Subj",
            body="Body",
            idempotency_key="unique-key-1",
        )

    assert first == NotificationLog.Status.SENT
    assert second == NotificationLog.Status.SENT
    mock_email.assert_called_once()

    # dispatch_appointment_event_task honors sms_notifications_enabled=False
    customer = User.objects.create_user(
        email="cust@example.com",
        password="StrongPassword123!",
        full_name="Cust",
        phone_number="+15551234567",
        email_notifications_enabled=True,
        sms_notifications_enabled=False,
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
    appt = Appointment.objects.create(
        customer=customer,
        provider=prov,
        service=svc,
        location=loc,
        start_at=datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc),
        status=Appointment.Status.CONFIRMED,
    )

    with (
        override_settings(CELERY_TASK_ALWAYS_EAGER=True),
        patch("apps.notifications.tasks.deliver_email") as mock_email,
        patch("apps.notifications.tasks.deliver_sms") as mock_sms,
    ):
        mock_email.return_value = SimpleNamespace(provider_message_id="email-1")
        count = dispatch_appointment_event_task(
            str(appt.id), NotificationLog.EventType.BOOKING_CONFIRMED
        )

    assert count == 1
    mock_email.assert_called_once()
    mock_sms.assert_not_called()
