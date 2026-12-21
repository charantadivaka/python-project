"""Tests for cancellation cutoff policy and atomic rescheduling."""
import uuid
from datetime import datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.appointments.exceptions import (
    AppointmentPermissionError,
    InvalidBookingWindowError,
    SlotConflictError,
)
from apps.appointments.models import Appointment
from apps.appointments.services import (
    _authorize_and_check_policy,
    create_appointment,
    reschedule_appointment,
)
from apps.appointments.views import AppointmentCancelView, AppointmentRescheduleView
from apps.organizations.models import Location, Service
from apps.scheduling.models import AvailabilityRule, Provider


def _fake_actor(user_id, role: str, *, superuser: bool = False):
    return SimpleNamespace(id=user_id, role=role, is_superuser=superuser)


def test_policy_enforces_ownership_status_and_cutoff() -> None:
    """Cutoff applies to customers, not staff/admin, and completed/foreign appts fail."""
    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()
    now = datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc)

    appt = SimpleNamespace(
        customer_id=owner_id,
        status=Appointment.Status.CONFIRMED,
        start_at=now + timedelta(minutes=60),  # inside default 120m cutoff
    )

    # Non-owner customer gets 403
    with pytest.raises(AppointmentPermissionError):
        _authorize_and_check_policy(
            appt, _fake_actor(other_id, User.Role.CUSTOMER), now_utc=now
        )

    # Owner inside 120m cutoff gets InvalidBookingWindowError
    with pytest.raises(InvalidBookingWindowError) as exc_info:
        _authorize_and_check_policy(
            appt, _fake_actor(owner_id, User.Role.CUSTOMER), now_utc=now
        )
    assert exc_info.value.code == "cutoff_exceeded"

    # Staff can override cutoff
    _authorize_and_check_policy(
        appt, _fake_actor(other_id, User.Role.STAFF), now_utc=now
    )

    # Completed appointments cannot be modified even by admin
    completed_appt = SimpleNamespace(
        customer_id=owner_id,
        status=Appointment.Status.COMPLETED,
        start_at=now + timedelta(days=2),
    )
    with pytest.raises(InvalidBookingWindowError):
        _authorize_and_check_policy(
            completed_appt, _fake_actor(other_id, User.Role.ADMIN), now_utc=now
        )


def test_cancel_and_reschedule_views_require_auth() -> None:
    """Cancel and reschedule views require authenticated users."""
    assert AppointmentCancelView.permission_classes == [IsAuthenticated]
    assert AppointmentRescheduleView.permission_classes == [IsAuthenticated]


@pytest.mark.django_db
def test_cancel_and_atomic_reschedule_rollback_on_conflict() -> None:
    """Reschedule swaps slots atomically and preserves original if target conflicts."""
    location = Location.objects.create(
        name="Downtown", slug="downtown", timezone="America/New_York"
    )
    service = Service.objects.create(
        location=location, name="Consult", duration_minutes=30
    )
    prov_user = User.objects.create_user(
        email="doc@example.com",
        password="StrongPassword123!",
        full_name="Dr. Maya",
        role=User.Role.PROVIDER,
    )
    provider = Provider.objects.create(
        user=prov_user, location=location, display_name="Dr. Maya"
    )
    provider.services.add(service)

    cust_a = User.objects.create_user(
        email="a@example.com", password="StrongPassword123!", full_name="Alice"
    )
    cust_b = User.objects.create_user(
        email="b@example.com", password="StrongPassword123!", full_name="Bob"
    )

    future_day = (datetime.now(timezone.utc) + timedelta(days=5)).date()
    AvailabilityRule.objects.create(
        provider=provider,
        day_of_week=future_day.weekday(),
        start_time=time(9, 0),
        end_time=time(17, 0),
    )

    tz = ZoneInfo(location.timezone)
    slot_0900 = datetime.combine(future_day, time(9, 0), tzinfo=tz).astimezone(timezone.utc)
    slot_0915 = datetime.combine(future_day, time(9, 15), tzinfo=tz).astimezone(timezone.utc)
    slot_1000 = datetime.combine(future_day, time(10, 0), tzinfo=tz).astimezone(timezone.utc)

    with patch("apps.appointments.locks.get_redis_client") as mock_redis_factory:
        mock_redis = MagicMock()
        mock_redis.get.return_value = None
        mock_redis_factory.return_value = mock_redis

        appt_a = create_appointment(
            customer=cust_a,
            provider_id=provider.id,
            service_id=service.id,
            start_at=slot_0900,
        )
        create_appointment(
            customer=cust_b,
            provider_id=provider.id,
            service_id=service.id,
            start_at=slot_1000,
        )

        # Attempting to reschedule Alice onto Bob's 10:00 slot raises SlotConflictError
        # and rolls back cancellation of Alice's original 09:00 appointment.
        with pytest.raises(SlotConflictError):
            reschedule_appointment(
                appointment_id=appt_a.id,
                actor=cust_a,
                new_start_at=slot_1000,
            )

        appt_a.refresh_from_db()
        assert appt_a.status == Appointment.Status.CONFIRMED

        # Rescheduling Alice onto overlapping 09:15 (her own slot is freed atomically) succeeds
        moved = reschedule_appointment(
            appointment_id=appt_a.id,
            actor=cust_a,
            new_start_at=slot_0915,
        )
        appt_a.refresh_from_db()
        assert appt_a.status == Appointment.Status.CANCELLED
        assert moved.status == Appointment.Status.CONFIRMED
        assert moved.rescheduled_from_id == appt_a.id

        # HTTP cancel endpoint marks moved appointment CANCELLED and frees 09:15
        client = APIClient()
        client.force_authenticate(user=cust_a)
        cancel_resp = client.post(
            reverse("appointment-cancel", kwargs={"pk": moved.id}),
            {"reason": "No longer needed"},
            format="json",
        )
        assert cancel_resp.status_code == status.HTTP_200_OK
        assert cancel_resp.json()["status"] == Appointment.Status.CANCELLED
