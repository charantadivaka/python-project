"""Tests for Redis slot holds, atomic booking API, and parallel race conditions."""
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from django.db import close_old_connections
from django.urls import reverse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.appointments.exceptions import SlotConflictError
from apps.appointments.locks import (
    acquire_slot_hold,
    release_slot_hold,
    verify_slot_hold_for_booking,
)
from apps.appointments.models import Appointment
from apps.appointments.services import create_appointment
from apps.appointments.views import (
    AppointmentCreateView,
    AppointmentDetailView,
    HoldSlotView,
    MyAppointmentListView,
)
from apps.organizations.models import Location, Service
from apps.scheduling.models import AvailabilityRule, Provider


def test_acquire_slot_hold_refresh_and_conflict() -> None:
    """Slot hold allows same user refresh and blocks other users with 409 conflict."""
    provider_id = uuid.uuid4()
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    start = datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)
    end = start + timedelta(minutes=30)

    mock_redis = MagicMock()
    mock_redis.set.return_value = True

    with patch("apps.appointments.locks.get_redis_client", return_value=mock_redis):
        hold = acquire_slot_hold(
            provider_id=provider_id,
            start_at=start,
            end_at=end,
            user_id=user_a,
            ttl_seconds=300,
        )
    assert hold.hold_token
    mock_redis.set.assert_called_once()

    # Same user refreshes existing hold
    existing_payload = json.dumps(
        {
            "token": hold.hold_token,
            "user_id": str(user_a),
            "start": start.isoformat(),
            "end": end.isoformat(),
        }
    )
    mock_redis.set.return_value = False
    mock_redis.get.return_value = existing_payload

    with patch("apps.appointments.locks.get_redis_client", return_value=mock_redis):
        refreshed = acquire_slot_hold(
            provider_id=provider_id,
            start_at=start,
            end_at=end,
            user_id=user_a,
            ttl_seconds=300,
        )
    assert refreshed.hold_token == hold.hold_token
    mock_redis.expire.assert_called_once()

    # Different user gets SlotConflictError (409)
    with (
        patch("apps.appointments.locks.get_redis_client", return_value=mock_redis),
        pytest.raises(SlotConflictError),
    ):
        acquire_slot_hold(
            provider_id=provider_id,
            start_at=start,
            end_at=end,
            user_id=user_b,
        )


def test_verify_and_release_slot_hold() -> None:
    """Verify enforces token/owner match and release executes Lua delete."""
    provider_id = uuid.uuid4()
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    start = datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)

    mock_redis = MagicMock()
    mock_redis.get.return_value = json.dumps(
        {"token": "tok-123", "user_id": str(user_a)}
    )

    with patch("apps.appointments.locks.get_redis_client", return_value=mock_redis):
        verify_slot_hold_for_booking(
            provider_id=provider_id,
            start_at=start,
            user_id=user_a,
            hold_token="tok-123",
        )

        with pytest.raises(SlotConflictError):
            verify_slot_hold_for_booking(
                provider_id=provider_id,
                start_at=start,
                user_id=user_b,
                hold_token="tok-123",
            )

        mock_redis.eval.return_value = 1
        assert release_slot_hold(
            provider_id=provider_id,
            start_at=start,
            hold_token="tok-123",
        )
        mock_redis.eval.assert_called_once()


def test_booking_endpoints_require_authentication() -> None:
    """All appointment hold, create, and read views require authentication."""
    for view_cls in (
        HoldSlotView,
        AppointmentCreateView,
        MyAppointmentListView,
        AppointmentDetailView,
    ):
        assert view_cls.permission_classes == [IsAuthenticated]


@pytest.mark.django_db(transaction=True)
def test_hold_book_and_concurrent_race_allows_single_winner() -> None:
    """Parallel booking attempts for the same slot yield 1 success and N-1 conflicts."""
    location = Location.objects.create(
        name="Downtown", slug="downtown", timezone="America/New_York"
    )
    service = Service.objects.create(
        location=location,
        name="Consult",
        duration_minutes=30,
        buffer_after_minutes=5,
    )
    prov_user = User.objects.create_user(
        email="doc@example.com",
        password="StrongPassword123!",
        full_name="Dr. Maya",
        role=User.Role.PROVIDER,
    )
    provider = Provider.objects.create(
        user=prov_user,
        location=location,
        display_name="Dr. Maya",
    )
    provider.services.add(service)

    future_day = (datetime.now(timezone.utc) + timedelta(days=7)).date()
    AvailabilityRule.objects.create(
        provider=provider,
        day_of_week=future_day.weekday(),
        start_time=time(9, 0),
        end_time=time(17, 0),
    )

    from zoneinfo import ZoneInfo

    slot_start = datetime.combine(
        future_day, time(10, 0), tzinfo=ZoneInfo(location.timezone)
    ).astimezone(timezone.utc)

    customers = [
        User.objects.create_user(
            email=f"racer{i}@example.com",
            password="StrongPassword123!",
            full_name=f"Racer {i}",
        )
        for i in range(8)
    ]

    def attempt_booking(user: User) -> str:
        close_old_connections()
        try:
            create_appointment(
                customer=user,
                provider_id=provider.id,
                service_id=service.id,
                start_at=slot_start,
            )
            return "created"
        except SlotConflictError:
            return "conflict"
        finally:
            close_old_connections()

    with patch("apps.appointments.locks.get_redis_client") as mock_redis_factory:
        mock_redis = MagicMock()
        mock_redis.get.return_value = None
        mock_redis_factory.return_value = mock_redis

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(attempt_booking, customers))

    assert outcomes.count("created") == 1
    assert outcomes.count("conflict") == 7
    assert Appointment.objects.filter(provider=provider, start_at=slot_start).count() == 1

    # Verify HTTP API flow on a later slot
    api_slot_start = slot_start + timedelta(hours=2)
    client = APIClient()
    client.force_authenticate(user=customers[0])

    with patch("apps.appointments.locks.get_redis_client") as mock_redis_factory:
        mock_redis = MagicMock()
        mock_redis.set.return_value = True
        mock_redis.get.return_value = None
        mock_redis_factory.return_value = mock_redis

        hold_resp = client.post(
            reverse("appointment-hold"),
            {
                "provider": str(provider.id),
                "service": str(service.id),
                "start_at": api_slot_start.isoformat(),
            },
            format="json",
        )
        assert hold_resp.status_code == status.HTTP_201_CREATED
        hold_token = hold_resp.json()["hold_token"]

        mock_redis.get.return_value = json.dumps(
            {"token": hold_token, "user_id": str(customers[0].id)}
        )
        book_resp = client.post(
            reverse("appointment-create"),
            {
                "provider": str(provider.id),
                "service": str(service.id),
                "start_at": api_slot_start.isoformat(),
                "hold_token": hold_token,
            },
            format="json",
        )
        assert book_resp.status_code == status.HTTP_201_CREATED
        appt_id = book_resp.json()["id"]

    # Another customer cannot view customers[0]'s appointment
    client.force_authenticate(user=customers[1])
    forbidden = client.get(reverse("appointment-detail", kwargs={"pk": appt_id}))
    assert forbidden.status_code == status.HTTP_403_FORBIDDEN
