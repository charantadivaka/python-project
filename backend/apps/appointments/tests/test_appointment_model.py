"""Tests for Appointment model, effective_range buffers, and GiST exclusion constraints."""
from datetime import datetime, timedelta, timezone
from importlib import import_module

import pytest
from django.contrib import admin
from django.contrib.postgres.constraints import ExclusionConstraint
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction

from apps.accounts.models import User
from apps.appointments.models import (
    ACTIVE_APPOINTMENT_STATUSES,
    Appointment,
    compute_effective_range,
    generate_reference_code,
)
from apps.organizations.models import Location, Service
from apps.scheduling.models import Provider


def test_generate_reference_code_format() -> None:
    """Reference codes follow APT-XXXXXX format."""
    code = generate_reference_code()
    assert code.startswith("APT-")
    assert len(code) == 10


def test_compute_effective_range_applies_buffers() -> None:
    """Effective range expands [start - buffer_before, end + buffer_after)."""
    start = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)
    end = datetime(2026, 12, 22, 10, 30, tzinfo=timezone.utc)

    effective = compute_effective_range(
        start,
        end,
        buffer_before_minutes=5,
        buffer_after_minutes=10,
    )
    assert effective.lower == start - timedelta(minutes=5)
    assert effective.upper == end + timedelta(minutes=10)
    assert effective.lower_inc is True
    assert effective.upper_inc is False


def test_appointment_clean_rejects_invalid_interval() -> None:
    """Appointment.clean raises ValidationError when start_at >= end_at."""
    start = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)
    appt = Appointment(start_at=start, end_at=start)
    with pytest.raises(ValidationError) as exc_info:
        appt.clean()
    assert "end_at" in exc_info.value.message_dict


def test_appointment_constraints_and_admin_registration() -> None:
    """Appointment declares CheckConstraint, ExclusionConstraint, and Admin entry."""
    constraints = {c.name: c for c in Appointment._meta.constraints}
    assert "ck_appointment_start_lt_end" in constraints
    assert isinstance(constraints["ck_appointment_start_lt_end"], models.CheckConstraint)

    exclusion = constraints.get("ex_no_overlapping_active_appointments")
    assert isinstance(exclusion, ExclusionConstraint)
    assert set(ACTIVE_APPOINTMENT_STATUSES) == {
        "PENDING",
        "CONFIRMED",
        "CHECKED_IN",
        "IN_SERVICE",
    }

    admin.autodiscover()
    assert Appointment in admin.site._registry


def test_appointments_migration_depends_on_btree_gist() -> None:
    """Ensure initial appointments migration explicitly depends on core.0001_enable_btree_gist."""
    migration_mod = import_module("apps.appointments.migrations.0001_initial")
    assert ("core", "0001_enable_btree_gist") in migration_mod.Migration.dependencies


@pytest.mark.django_db
def test_postgres_exclusion_constraint_blocks_overlapping_bookings() -> None:
    """PostgreSQL GiST exclusion constraint rejects overlapping active appointments."""
    customer = User.objects.create_user(
        email="cust@example.com",
        password="StrongPassword123!",
        full_name="Customer",
    )
    provider_user = User.objects.create_user(
        email="doc@example.com",
        password="StrongPassword123!",
        full_name="Dr. Doc",
        role=User.Role.PROVIDER,
    )
    location = Location.objects.create(
        name="Downtown", slug="downtown", timezone="America/New_York"
    )
    service = Service.objects.create(
        location=location,
        name="Consult",
        duration_minutes=30,
        buffer_after_minutes=5,
    )
    provider = Provider.objects.create(
        user=provider_user,
        location=location,
        display_name="Dr. Doc",
    )
    provider.services.add(service)

    start = datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)
    end = start + timedelta(minutes=30)

    first = Appointment.objects.create(
        customer=customer,
        provider=provider,
        service=service,
        location=location,
        start_at=start,
        end_at=end,
    )

    # Overlapping buffer window (15:32 starts inside [15:00, 15:35)) must fail at DB level
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Appointment.objects.create(
                customer=customer,
                provider=provider,
                service=service,
                location=location,
                start_at=start + timedelta(minutes=32),
                end_at=end + timedelta(minutes=32),
            )

    # Once first appointment is cancelled, the exact same slot becomes bookable again
    first.status = Appointment.Status.CANCELLED
    first.save(update_fields=["status"])

    rebooked = Appointment.objects.create(
        customer=customer,
        provider=provider,
        service=service,
        location=location,
        start_at=start,
        end_at=end,
    )
    assert rebooked.status == Appointment.Status.CONFIRMED
