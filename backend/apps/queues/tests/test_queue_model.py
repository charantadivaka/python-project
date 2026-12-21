"""Tests for QueueEntry model, daily token uniqueness, and state transitions."""
from datetime import date, datetime, timedelta, timezone

import pytest
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction

from apps.organizations.models import Location, Service
from apps.queues.models import QueueEntry


def test_queue_state_machine_transitions() -> None:
    """Verify valid queue transitions succeed and invalid/terminal ones raise ValidationError."""
    entry = QueueEntry(status=QueueEntry.Status.WAITING)
    assert entry.can_transition_to(QueueEntry.Status.CALLED)
    assert entry.can_transition_to(QueueEntry.Status.CANCELLED)
    assert not entry.can_transition_to(QueueEntry.Status.COMPLETED)

    with pytest.raises(ValidationError):
        entry.assert_transition(QueueEntry.Status.COMPLETED)

    entry.status = QueueEntry.Status.CALLED
    assert entry.can_transition_to(QueueEntry.Status.IN_SERVICE)
    assert entry.can_transition_to(QueueEntry.Status.SKIPPED)
    assert entry.can_transition_to(QueueEntry.Status.NO_SHOW)

    entry.status = QueueEntry.Status.SKIPPED
    assert entry.can_transition_to(QueueEntry.Status.WAITING)
    assert entry.can_transition_to(QueueEntry.Status.CALLED)

    entry.status = QueueEntry.Status.COMPLETED
    assert entry.ALLOWED_TRANSITIONS[entry.status] == set()
    with pytest.raises(ValidationError):
        entry.assert_transition(QueueEntry.Status.WAITING)


def test_queue_entry_duration_constraints_and_admin() -> None:
    """Verify service_duration_seconds calculation, unique constraint, and Admin entry."""
    started = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)
    completed = started + timedelta(minutes=18)
    entry = QueueEntry(service_started_at=started, completed_at=completed)
    assert entry.service_duration_seconds == 18 * 60

    constraints = {c.name: c for c in QueueEntry._meta.constraints}
    assert isinstance(
        constraints.get("uq_queue_location_date_token"),
        models.UniqueConstraint,
    )

    admin.autodiscover()
    assert QueueEntry in admin.site._registry


@pytest.mark.django_db
def test_queue_token_unique_per_location_and_date() -> None:
    """Duplicate (location, queue_date, token_number) is rejected; next day allows reuse."""
    loc = Location.objects.create(
        name="Downtown", slug="downtown", timezone="America/New_York"
    )
    svc = Service.objects.create(
        location=loc, name="Consult", duration_minutes=30, queue_prefix="A"
    )
    day_1 = date(2026, 12, 22)
    day_2 = date(2026, 12, 23)

    QueueEntry.objects.create(
        location=loc,
        service=svc,
        customer_name="Alice",
        queue_date=day_1,
        token_number="A-001",
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            QueueEntry.objects.create(
                location=loc,
                service=svc,
                customer_name="Bob",
                queue_date=day_1,
                token_number="A-001",
            )

    next_day_entry = QueueEntry.objects.create(
        location=loc,
        service=svc,
        customer_name="Charlie",
        queue_date=day_2,
        token_number="A-001",
    )
    assert next_day_entry.token_number == "A-001"
