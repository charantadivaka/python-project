"""Tests for queue token generation, priority calling, EMA ETA engine, and APIs."""
from datetime import date, datetime, timedelta, timezone

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import IsProviderOrStaffOrAdmin
from apps.appointments.models import Appointment
from apps.organizations.models import Location, Service
from apps.queues.eta import compute_ema_minutes
from apps.queues.exceptions import QueueCapacityError
from apps.queues.models import QueueEntry
from apps.queues.services import branch_local_today, join_walkin_queue
from apps.queues.views import (
    AppointmentCheckInView,
    JoinWalkInQueueView,
    PublicQueueBoardView,
    QueueTicketDetailView,
    StaffCallNextView,
    StaffQueueActionView,
    StaffQueueBoardView,
)
from apps.scheduling.models import Provider


def test_compute_ema_minutes_and_clamping() -> None:
    """EMA returns fallback when empty and smoothly weights recent durations."""
    assert compute_ema_minutes([], fallback_minutes=30.0) == 30.0

    # Consistently 20-minute completed services pull EMA down from 30m fallback
    ema = compute_ema_minutes([20.0, 20.0, 20.0], fallback_minutes=30.0, alpha=0.5)
    assert 20.0 < ema < 22.0

    # Extreme outliers clamp cleanly into [1, 240]
    assert compute_ema_minutes([0.1], fallback_minutes=0.2) >= 1.0
    assert compute_ema_minutes([999.0], fallback_minutes=500.0) <= 240.0


def test_branch_local_today_handles_utc_midnight_offset() -> None:
    """Branch local date reflects IANA timezone rather than UTC date."""
    ny_branch = Location(name="NY", slug="ny", timezone="America/New_York")
    utc_2am = datetime(2026, 12, 22, 2, 0, tzinfo=timezone.utc)  # 21:00 EST on Dec 21
    assert branch_local_today(ny_branch, now_utc=utc_2am) == date(2026, 12, 21)


def test_queue_view_permissions() -> None:
    """Verify public, authenticated, and staff permissions on queue views."""
    assert PublicQueueBoardView.permission_classes == [AllowAny]
    assert QueueTicketDetailView.permission_classes == [AllowAny]
    assert JoinWalkInQueueView.permission_classes == [IsAuthenticated]
    assert AppointmentCheckInView.permission_classes == [IsAuthenticated]
    assert StaffQueueBoardView.permission_classes == [IsProviderOrStaffOrAdmin]
    assert StaffCallNextView.permission_classes == [IsProviderOrStaffOrAdmin]
    assert StaffQueueActionView.permission_classes == [IsProviderOrStaffOrAdmin]


@pytest.mark.django_db
def test_walkin_priority_checkin_and_staff_lifecycle() -> None:
    """Scheduled check-ins take priority over walk-ins and sync Appointment status."""
    location = Location.objects.create(
        name="Downtown",
        slug="downtown",
        timezone="UTC",
        max_walkin_queue_size=2,
        checkin_window_minutes=30,
    )
    service = Service.objects.create(
        location=location, name="Consult", duration_minutes=20, queue_prefix="A"
    )
    staff_user = User.objects.create_user(
        email="staff@example.com",
        password="StrongPassword123!",
        full_name="Desk Staff",
        role=User.Role.STAFF,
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

    walkin_user = User.objects.create_user(
        email="walkin@example.com", password="StrongPassword123!", full_name="Walk In"
    )
    sched_user = User.objects.create_user(
        email="sched@example.com", password="StrongPassword123!", full_name="Scheduled"
    )

    now = datetime.now(timezone.utc)
    appt = Appointment.objects.create(
        customer=sched_user,
        provider=provider,
        service=service,
        location=location,
        start_at=now + timedelta(minutes=10),
        end_at=now + timedelta(minutes=30),
        status=Appointment.Status.CONFIRMED,
    )

    # Walk-in joins first (A-001)
    walkin_entry = join_walkin_queue(
        location_slug="downtown", service_id=service.id, actor=walkin_user
    )
    assert walkin_entry.token_number == "A-001"
    assert walkin_entry.priority_score == 0

    # Scheduled customer checks in second (A-002, priority=100)
    client = APIClient()
    client.force_authenticate(user=sched_user)
    checkin_resp = client.post(
        reverse("queue-checkin"),
        {"reference_code": appt.reference_code},
        format="json",
    )
    assert checkin_resp.status_code == status.HTTP_201_CREATED
    sched_entry_id = checkin_resp.json()["id"]
    assert checkin_resp.json()["token_number"] == "A-002"
    assert checkin_resp.json()["position"] == 1  # ahead of walk-in

    # Capacity cap = 2 rejects a 3rd waiting entry
    with pytest.raises(QueueCapacityError):
        join_walkin_queue(
            location_slug="downtown", service_id=service.id, actor=walkin_user
        )

    # Staff calls next -> scheduled customer (A-002) is called first
    client.force_authenticate(user=staff_user)
    call_resp = client.post(
        reverse("staff-queue-call-next", kwargs={"slug": "downtown"}),
        {"counter_label": "Counter 1"},
        format="json",
    )
    assert call_resp.status_code == status.HTTP_200_OK
    assert call_resp.json()["id"] == sched_entry_id
    assert call_resp.json()["status"] == QueueEntry.Status.CALLED

    # Start -> Complete syncs linked Appointment status
    assert (
        client.post(
            reverse("staff-queue-start", kwargs={"pk": sched_entry_id})
        ).status_code
        == status.HTTP_200_OK
    )
    appt.refresh_from_db()
    assert appt.status == Appointment.Status.IN_SERVICE

    assert (
        client.post(
            reverse("staff-queue-complete", kwargs={"pk": sched_entry_id})
        ).status_code
        == status.HTTP_200_OK
    )
    appt.refresh_from_db()
    assert appt.status == Appointment.Status.COMPLETED
