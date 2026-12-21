"""Tests for queue called and position-#2 proximity notifications."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.test import override_settings

from apps.accounts.models import User
from apps.notifications.messages import (
    render_queue_called_message,
    render_queue_nearby_message,
)
from apps.notifications.models import NotificationLog
from apps.notifications.tasks import (
    dispatch_queue_notifications_task,
    schedule_queue_notifications,
)
from apps.organizations.models import Location, Service
from apps.queues.services import call_next_entry, join_walkin_queue


def test_render_queue_called_and_nearby_messages() -> None:
    """Queue notification templates include token, branch, counter, and ETA."""
    entry = SimpleNamespace(
        token_number="A-004",
        counter_label="Counter 2",
        provider_id=None,
        provider=None,
        location=SimpleNamespace(name="Downtown Clinic"),
        service=SimpleNamespace(name="General Consultation"),
    )
    called_subj, called_body = render_queue_called_message(entry)
    assert "A-004" in called_subj
    assert "Counter 2" in called_body

    nearby_subj, nearby_body = render_queue_nearby_message(entry, eta_minutes=12)
    assert "A-004" in nearby_subj
    assert "2nd in line" in nearby_body
    assert "12 min" in nearby_body


def test_schedule_queue_notifications_defers_via_on_commit() -> None:
    """schedule_queue_notifications uses transaction.on_commit."""
    with (
        patch("apps.notifications.tasks.transaction.on_commit") as mock_on_commit,
        patch("apps.notifications.tasks.dispatch_queue_notifications_task.delay") as mock_delay,
    ):
        schedule_queue_notifications("entry-1")
        mock_on_commit.assert_called_once()
        mock_delay.assert_not_called()
        mock_on_commit.call_args[0][0]()
        mock_delay.assert_called_once_with("entry-1")


@pytest.mark.django_db
def test_dispatch_queue_notifications_notifies_called_and_pos_2() -> None:
    """Calling A-001 alerts A-001 (CALLED) and A-003 (position #2 waiting), idempotently."""
    loc = Location.objects.create(name="Downtown", slug="downtown", timezone="UTC")
    svc = Service.objects.create(
        location=loc, name="Consult", duration_minutes=15, queue_prefix="A"
    )
    staff = User.objects.create_user(
        email="staff@example.com",
        password="StrongPassword123!",
        full_name="Staff",
        role=User.Role.STAFF,
    )
    users = [
        User.objects.create_user(
            email=f"u{i}@example.com",
            password="StrongPassword123!",
            full_name=f"User {i}",
            phone_number=f"+1555010000{i}",
        )
        for i in range(1, 4)
    ]

    entries = [
        join_walkin_queue(location_slug="downtown", service_id=svc.id, actor=u)
        for u in users
    ]

    with (
        override_settings(CELERY_TASK_ALWAYS_EAGER=True),
        patch("apps.notifications.tasks.deliver_email") as mock_email,
        patch("apps.notifications.tasks.deliver_sms") as mock_sms,
    ):
        mock_email.return_value = SimpleNamespace(provider_message_id="em-1")
        mock_sms.return_value = SimpleNamespace(provider_message_id="sm-1")

        called = call_next_entry(
            location_slug="downtown", staff_user=staff, counter_label="Desk 1"
        )
        assert called.id == entries[0].id

        res = dispatch_queue_notifications_task(str(called.id))
        assert res == {"called": 2, "nearby": 2}
        assert NotificationLog.objects.filter(
            queue_entry=entries[0],
            event_type=NotificationLog.EventType.QUEUE_CALLED,
            status=NotificationLog.Status.SENT,
        ).count() == 2
        assert NotificationLog.objects.filter(
            queue_entry=entries[2],
            event_type=NotificationLog.EventType.QUEUE_NEARBY,
            status=NotificationLog.Status.SENT,
        ).count() == 2
        assert mock_email.call_count == 2
        assert mock_sms.call_count == 2

        # Re-running the same dispatch delivers 0 new provider calls (idempotent)
        dispatch_queue_notifications_task(str(called.id))
        assert mock_email.call_count == 2
        assert mock_sms.call_count == 2
