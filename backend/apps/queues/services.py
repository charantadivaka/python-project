"""Atomic queue operations: token generation, walk-ins, check-in, and desk controls."""
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404

from apps.accounts.models import User
from apps.appointments.exceptions import AppointmentPermissionError
from apps.appointments.models import Appointment
from apps.core.audit import record_audit_event
from apps.notifications.tasks import schedule_queue_notifications
from apps.organizations.models import Location, Service
from apps.queues.broadcasters import schedule_queue_broadcast
from apps.queues.eta import branch_local_today
from apps.queues.exceptions import (
    InvalidQueueTransitionError,
    QueueCapacityError,
    QueueCheckInError,
)
from apps.queues.models import QueueEntry
from apps.scheduling.models import Provider

SCHEDULED_CHECKIN_PRIORITY = 100
WALKIN_PRIORITY = 0


def _is_privileged(user: User) -> bool:
    return bool(
        user.role in {User.Role.STAFF, User.Role.PROVIDER, User.Role.ADMIN}
        or user.is_superuser
    )


def _generate_next_token(location: Location, service: Service, queue_date: date) -> str:
    """Generate the next sequential daily token (e.g. A-001) under a locked Location."""
    prefix = service.queue_prefix.upper()
    existing_tokens = QueueEntry.objects.filter(
        location=location,
        queue_date=queue_date,
        token_number__startswith=f"{prefix}-",
    ).values_list("token_number", flat=True)

    max_seq = 0
    for tok in existing_tokens:
        try:
            seq = int(tok.split("-")[-1])
            if seq > max_seq:
                max_seq = seq
        except (ValueError, IndexError):
            continue

    return f"{prefix}-{max_seq + 1:03d}"


@transaction.atomic
def join_walkin_queue(
    *,
    location_slug: str,
    service_id: UUID,
    actor: User,
    customer_name: str = "",
    customer_phone: str = "",
    preferred_provider_id: UUID | None = None,
    now_utc: datetime | None = None,
) -> QueueEntry:
    """Add a walk-in customer to today's branch queue with an atomic token."""
    location = get_object_or_404(
        Location.objects.select_for_update(),
        slug=location_slug,
        is_active=True,
    )
    service = get_object_or_404(
        Service,
        id=service_id,
        location=location,
        is_active=True,
    )
    if not service.is_walkin_enabled:
        raise QueueCheckInError("Walk-in queue is disabled for this service.")

    today = branch_local_today(location, now_utc=now_utc)
    active_count = QueueEntry.objects.filter(
        location=location,
        queue_date=today,
        status__in=[QueueEntry.Status.WAITING, QueueEntry.Status.CALLED],
    ).count()
    if active_count >= location.max_walkin_queue_size:
        raise QueueCapacityError("The walk-in queue is currently at full capacity.")

    provider = None
    if preferred_provider_id:
        provider = get_object_or_404(
            Provider,
            id=preferred_provider_id,
            location=location,
            is_active=True,
        )

    is_staff_actor = _is_privileged(actor)
    resolved_name = customer_name.strip() or actor.full_name
    resolved_phone = customer_phone.strip() or actor.phone_number
    linked_customer = None if (is_staff_actor and customer_name.strip()) else actor

    token = _generate_next_token(location, service, today)
    entry = QueueEntry.objects.create(
        location=location,
        service=service,
        provider=provider,
        customer=linked_customer,
        customer_name=resolved_name,
        customer_phone=resolved_phone,
        queue_date=today,
        token_number=token,
        priority_score=WALKIN_PRIORITY,
        status=QueueEntry.Status.WAITING,
    )
    schedule_queue_broadcast(location.id, [str(entry.id)])
    return entry


@transaction.atomic
def checkin_appointment(
    *,
    reference_code: str,
    actor: User,
    now_utc: datetime | None = None,
) -> QueueEntry:
    """Check in a confirmed appointment into the branch queue with priority."""
    appointment = get_object_or_404(
        Appointment.objects.select_for_update().select_related(
            "location", "service", "provider", "customer"
        ),
        reference_code=reference_code.strip().upper(),
    )

    is_staff = _is_privileged(actor)
    if not is_staff and appointment.customer_id != actor.id:
        raise AppointmentPermissionError(
            "You do not have permission to check in this appointment."
        )

    existing_entry = QueueEntry.objects.filter(appointment=appointment).first()
    if existing_entry is not None:
        return existing_entry

    if appointment.status != Appointment.Status.CONFIRMED:
        raise QueueCheckInError(
            f"Cannot check in an appointment with status '{appointment.status}'."
        )

    effective_now = now_utc or datetime.now(timezone.utc)
    location = Location.objects.select_for_update().get(id=appointment.location_id)
    window_open = appointment.start_at - timedelta(
        minutes=location.checkin_window_minutes
    )
    if not is_staff and effective_now < window_open:
        raise QueueCheckInError(
            f"Check-in opens {location.checkin_window_minutes} minutes before start time."
        )

    today = branch_local_today(location, now_utc=effective_now)
    token = _generate_next_token(location, appointment.service, today)

    appointment.status = Appointment.Status.CHECKED_IN
    appointment.save(update_fields=["status", "updated_at"])

    entry = QueueEntry.objects.create(
        location=location,
        service=appointment.service,
        provider=appointment.provider,
        customer=appointment.customer,
        appointment=appointment,
        customer_name=appointment.customer.full_name,
        customer_phone=appointment.customer.phone_number,
        queue_date=today,
        token_number=token,
        priority_score=SCHEDULED_CHECKIN_PRIORITY,
        status=QueueEntry.Status.WAITING,
    )
    schedule_queue_broadcast(location.id, [str(entry.id)])
    return entry


def _transition_entry(
    entry: QueueEntry,
    target_status: str,
) -> None:
    try:
        entry.assert_transition(target_status)
    except ValidationError as exc:
        raise InvalidQueueTransitionError(exc.messages[0]) from exc
    entry.status = target_status


@transaction.atomic
def call_next_entry(
    *,
    location_slug: str,
    staff_user: User,
    service_id: UUID | None = None,
    counter_label: str = "",
    now_utc: datetime | None = None,
) -> QueueEntry:
    """Pop the highest-priority WAITING entry at the branch and mark it CALLED."""
    location = get_object_or_404(
        Location.objects.select_for_update(),
        slug=location_slug,
        is_active=True,
    )
    today = branch_local_today(location, now_utc=now_utc)
    qs = QueueEntry.objects.select_for_update().filter(
        location=location,
        queue_date=today,
        status=QueueEntry.Status.WAITING,
    )
    if service_id:
        qs = qs.filter(service_id=service_id)

    next_entry = qs.order_by("-priority_score", "joined_at").first()
    if next_entry is None:
        raise InvalidQueueTransitionError("No waiting customers in the queue.")

    _transition_entry(next_entry, QueueEntry.Status.CALLED)
    next_entry.called_at = now_utc or datetime.now(timezone.utc)
    next_entry.recall_count += 1
    if counter_label:
        next_entry.counter_label = counter_label.strip()

    provider_profile = getattr(staff_user, "provider_profile", None)
    if (
        next_entry.provider_id is None
        and provider_profile is not None
        and provider_profile.location_id == location.id
    ):
        next_entry.provider = provider_profile

    next_entry.save(
        update_fields=[
            "status",
            "called_at",
            "recall_count",
            "counter_label",
            "provider",
            "updated_at",
        ]
    )
    schedule_queue_broadcast(location.id, [str(next_entry.id)])
    schedule_queue_notifications(next_entry.id)
    return next_entry


@transaction.atomic
def start_queue_service(
    *,
    entry_id: UUID,
    actor: User,
    now_utc: datetime | None = None,
) -> QueueEntry:
    """Transition a CALLED queue entry to IN_SERVICE."""
    entry = get_object_or_404(
        QueueEntry.objects.select_for_update().select_related("appointment"),
        id=entry_id,
    )
    _transition_entry(entry, QueueEntry.Status.IN_SERVICE)
    entry.service_started_at = now_utc or datetime.now(timezone.utc)
    entry.save(update_fields=["status", "service_started_at", "updated_at"])

    if entry.appointment_id:
        entry.appointment.status = Appointment.Status.IN_SERVICE
        entry.appointment.save(update_fields=["status", "updated_at"])

    schedule_queue_broadcast(entry.location_id, [str(entry.id)])
    return entry


@transaction.atomic
def complete_queue_service(
    *,
    entry_id: UUID,
    actor: User,
    now_utc: datetime | None = None,
) -> QueueEntry:
    """Transition an IN_SERVICE queue entry to COMPLETED."""
    entry = get_object_or_404(
        QueueEntry.objects.select_for_update().select_related("appointment"),
        id=entry_id,
    )
    _transition_entry(entry, QueueEntry.Status.COMPLETED)
    entry.completed_at = now_utc or datetime.now(timezone.utc)
    entry.save(update_fields=["status", "completed_at", "updated_at"])

    if entry.appointment_id:
        entry.appointment.status = Appointment.Status.COMPLETED
        entry.appointment.save(update_fields=["status", "updated_at"])

    schedule_queue_broadcast(entry.location_id, [str(entry.id)])
    return entry


@transaction.atomic
def skip_queue_entry(*, entry_id: UUID, actor: User) -> QueueEntry:
    """Transition a CALLED entry to SKIPPED."""
    entry = get_object_or_404(QueueEntry.objects.select_for_update(), id=entry_id)
    _transition_entry(entry, QueueEntry.Status.SKIPPED)
    entry.save(update_fields=["status", "updated_at"])
    schedule_queue_broadcast(entry.location_id, [str(entry.id)])
    return entry


@transaction.atomic
def recall_queue_entry(
    *,
    entry_id: UUID,
    actor: User,
    counter_label: str = "",
    now_utc: datetime | None = None,
) -> QueueEntry:
    """Recall a SKIPPED or CALLED queue entry."""
    entry = get_object_or_404(QueueEntry.objects.select_for_update(), id=entry_id)
    if entry.status == QueueEntry.Status.SKIPPED:
        _transition_entry(entry, QueueEntry.Status.CALLED)
    elif entry.status != QueueEntry.Status.CALLED:
        raise InvalidQueueTransitionError(
            f"Cannot recall queue entry with status '{entry.status}'."
        )

    entry.called_at = now_utc or datetime.now(timezone.utc)
    entry.recall_count += 1
    if counter_label:
        entry.counter_label = counter_label.strip()
    entry.save(
        update_fields=["status", "called_at", "recall_count", "counter_label", "updated_at"]
    )
    schedule_queue_broadcast(entry.location_id, [str(entry.id)])
    schedule_queue_notifications(entry.id)
    return entry


@transaction.atomic
def mark_queue_no_show(*, entry_id: UUID, actor: User) -> QueueEntry:
    """Transition a CALLED or SKIPPED entry (and linked appointment) to NO_SHOW."""
    entry = get_object_or_404(
        QueueEntry.objects.select_for_update().select_related("appointment"),
        id=entry_id,
    )
    _transition_entry(entry, QueueEntry.Status.NO_SHOW)
    entry.save(update_fields=["status", "updated_at"])

    if entry.appointment_id:
        entry.appointment.status = Appointment.Status.NO_SHOW
        entry.appointment.save(update_fields=["status", "updated_at"])

    record_audit_event(
        actor=actor,
        action="QUEUE_NO_SHOW",
        entity_type="QueueEntry",
        entity_id=entry.id,
        metadata={"token_number": entry.token_number, "location": entry.location.slug},
    )
    schedule_queue_broadcast(entry.location_id, [str(entry.id)])
    return entry


@transaction.atomic
def cancel_queue_entry(*, entry_id: UUID, actor: User) -> QueueEntry:
    """Allow ticket owner or staff to cancel an active queue entry."""
    entry = get_object_or_404(QueueEntry.objects.select_for_update(), id=entry_id)
    if not _is_privileged(actor) and entry.customer_id != actor.id:
        raise AppointmentPermissionError(
            "You do not have permission to cancel this queue ticket."
        )
    _transition_entry(entry, QueueEntry.Status.CANCELLED)
    entry.save(update_fields=["status", "updated_at"])
    schedule_queue_broadcast(entry.location_id, [str(entry.id)])
    return entry
