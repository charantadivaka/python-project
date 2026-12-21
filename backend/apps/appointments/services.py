"""Atomic booking services enforcing 3-layer double-booking protection."""
from datetime import datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404

from apps.accounts.models import User
from apps.appointments.exceptions import (
    AppointmentPermissionError,
    InvalidBookingWindowError,
    SlotConflictError,
)
from apps.appointments.locks import (
    SlotHoldResult,
    acquire_slot_hold,
    release_slot_hold,
    verify_slot_hold_for_booking,
)
from apps.appointments.models import (
    ACTIVE_APPOINTMENT_STATUSES,
    Appointment,
    compute_effective_range,
)
from apps.core.audit import record_audit_event
from apps.notifications.models import NotificationLog
from apps.notifications.tasks import schedule_appointment_notification
from apps.organizations.models import Service
from apps.scheduling.models import AvailabilityRule, Provider, TimeOff
from apps.scheduling.slot_engine import local_window_to_utc


def _validate_provider_and_service_window(
    *,
    provider: Provider,
    service: Service,
    start_at: datetime,
    now_utc: datetime | None = None,
):
    """Validate branch alignment, future time, weekly rules, time-off, and DB overlaps."""
    location = provider.location
    if not location.is_active or not provider.is_active or not service.is_active:
        raise InvalidBookingWindowError("Selected branch, service, or provider is inactive.")
    if service.location_id != location.id:
        raise InvalidBookingWindowError(
            "Selected service does not belong to the provider's branch."
        )
    if not provider.services.filter(id=service.id).exists():
        raise InvalidBookingWindowError("Selected provider does not offer this service.")

    utc_start = start_at.astimezone(timezone.utc)
    effective_now = now_utc or datetime.now(timezone.utc)
    if utc_start <= effective_now:
        raise InvalidBookingWindowError("Cannot book an appointment in the past.")

    utc_end = utc_start + timedelta(minutes=service.duration_minutes)
    effective_range = compute_effective_range(
        utc_start,
        utc_end,
        buffer_before_minutes=service.buffer_before_minutes,
        buffer_after_minutes=service.buffer_after_minutes,
    )

    tz = ZoneInfo(location.timezone)
    local_start = utc_start.astimezone(tz)
    local_date = local_start.date()

    # Verify effective range sits inside an active AvailabilityRule for that branch-local date
    matching_rules = AvailabilityRule.objects.filter(
        provider=provider,
        day_of_week=local_date.weekday(),
        is_active=True,
    )
    fits_rule = False
    for rule in matching_rules:
        utc_window = local_window_to_utc(
            local_date,
            rule.start_time,
            rule.end_time,
            location.timezone,
        )
        if (
            utc_window is not None
            and effective_range.lower >= utc_window.start
            and effective_range.upper <= utc_window.end
        ):
            fits_rule = True
            break

    if not fits_rule:
        raise InvalidBookingWindowError(
            "Requested time falls outside the provider's working hours."
        )

    if TimeOff.objects.filter(
        provider=provider,
        start_at__lt=effective_range.upper,
        end_at__gt=effective_range.lower,
    ).exists():
        raise SlotConflictError("Provider has scheduled time off during this slot.")

    if Appointment.objects.filter(
        provider=provider,
        status__in=ACTIVE_APPOINTMENT_STATUSES,
        effective_range__overlap=effective_range,
    ).exists():
        raise SlotConflictError("This time slot has already been booked.")

    return utc_start, utc_end, effective_range


def hold_slot(
    *,
    user: User,
    provider_id: UUID,
    service_id: UUID,
    start_at: datetime,
) -> SlotHoldResult:
    """Validate slot availability and place a short-lived Redis hold for the user."""
    provider = get_object_or_404(
        Provider.objects.select_related("location"),
        id=provider_id,
    )
    service = get_object_or_404(Service, id=service_id)

    utc_start, utc_end, _ = _validate_provider_and_service_window(
        provider=provider,
        service=service,
        start_at=start_at,
    )

    return acquire_slot_hold(
        provider_id=provider.id,
        start_at=utc_start,
        end_at=utc_end,
        user_id=user.id,
    )


@transaction.atomic
def create_appointment(
    *,
    customer: User,
    provider_id: UUID,
    service_id: UUID,
    start_at: datetime,
    notes: str = "",
    hold_token: str | None = None,
) -> Appointment:
    """Create a confirmed appointment using pessimistic DB locking + GiST exclusion constraint."""
    provider = get_object_or_404(
        Provider.objects.select_for_update().select_related("location"),
        id=provider_id,
    )
    service = get_object_or_404(Service, id=service_id)

    utc_start, utc_end, effective_range = _validate_provider_and_service_window(
        provider=provider,
        service=service,
        start_at=start_at,
    )

    verify_slot_hold_for_booking(
        provider_id=provider.id,
        start_at=utc_start,
        user_id=customer.id,
        hold_token=hold_token,
    )

    try:
        appointment = Appointment.objects.create(
            customer=customer,
            provider=provider,
            service=service,
            location=provider.location,
            start_at=utc_start,
            end_at=utc_end,
            effective_range=effective_range,
            status=Appointment.Status.CONFIRMED,
            notes=notes,
        )
    except IntegrityError as exc:
        raise SlotConflictError(
            "This slot was just booked by another customer."
        ) from exc

    if hold_token:
        transaction.on_commit(
            lambda: release_slot_hold(
                provider_id=provider.id,
                start_at=utc_start,
                hold_token=hold_token,
            )
        )

    schedule_appointment_notification(
        appointment.id, NotificationLog.EventType.BOOKING_CONFIRMED
    )
    return appointment


MODIFIABLE_APPOINTMENT_STATUSES = {
    Appointment.Status.PENDING,
    Appointment.Status.CONFIRMED,
    Appointment.Status.CHECKED_IN,
}


def _authorize_and_check_policy(
    appointment: Appointment,
    actor: User,
    *,
    now_utc: datetime | None = None,
) -> datetime:
    """Enforce ownership, modifiable status, and customer cutoff policy."""
    is_privileged = (
        actor.role in {User.Role.STAFF, User.Role.PROVIDER, User.Role.ADMIN}
        or actor.is_superuser
    )
    if not is_privileged and appointment.customer_id != actor.id:
        raise AppointmentPermissionError(
            "You do not have permission to modify this appointment."
        )

    if appointment.status not in MODIFIABLE_APPOINTMENT_STATUSES:
        raise InvalidBookingWindowError(
            f"Appointments with status '{appointment.status}' cannot be modified.",
            code="invalid_status",
        )

    effective_now = now_utc or datetime.now(timezone.utc)
    cutoff = timedelta(minutes=settings.APPOINTMENT_CANCELLATION_CUTOFF_MINUTES)
    if not is_privileged and (appointment.start_at - effective_now) < cutoff:
        raise InvalidBookingWindowError(
            "Changes must be made at least "
            f"{settings.APPOINTMENT_CANCELLATION_CUTOFF_MINUTES} minutes before start time.",
            code="cutoff_exceeded",
        )

    return effective_now


@transaction.atomic
def cancel_appointment(
    *,
    appointment_id: UUID,
    actor: User,
    reason: str = "",
    now_utc: datetime | None = None,
) -> Appointment:
    """Cancel an appointment and release its slot if within allowed policy."""
    appointment = get_object_or_404(
        Appointment.objects.select_for_update().select_related(
            "location", "service", "provider", "customer"
        ),
        id=appointment_id,
    )
    effective_now = _authorize_and_check_policy(
        appointment, actor, now_utc=now_utc
    )

    appointment.status = Appointment.Status.CANCELLED
    appointment.cancellation_reason = reason.strip()
    appointment.cancelled_at = effective_now
    appointment.save(update_fields=["status", "cancellation_reason", "cancelled_at", "updated_at"])
    record_audit_event(
        actor=actor,
        action="APPOINTMENT_CANCELLED",
        entity_type="Appointment",
        entity_id=appointment.id,
        metadata={
            "reference_code": appointment.reference_code,
            "reason": appointment.cancellation_reason,
        },
    )
    schedule_appointment_notification(
        appointment.id, NotificationLog.EventType.CANCELLED
    )
    return appointment


@transaction.atomic
def reschedule_appointment(
    *,
    appointment_id: UUID,
    actor: User,
    new_start_at: datetime,
    new_provider_id: UUID | None = None,
    hold_token: str | None = None,
    now_utc: datetime | None = None,
) -> Appointment:
    """Atomically swap an appointment to a new slot, rolling back if the target conflicts."""
    existing = get_object_or_404(
        Appointment.objects.select_for_update().select_related(
            "location", "service", "provider", "customer"
        ),
        id=appointment_id,
    )
    effective_now = _authorize_and_check_policy(existing, actor, now_utc=now_utc)

    target_provider_id = new_provider_id or existing.provider_id
    target_provider = get_object_or_404(
        Provider.objects.select_for_update().select_related("location"),
        id=target_provider_id,
    )

    # Cancel original first inside the atomic block so moving onto an adjacent/overlapping
    # time with the same provider is allowed, and any failure rolls this back automatically.
    existing.status = Appointment.Status.CANCELLED
    existing.cancellation_reason = "Rescheduled to a new time slot."
    existing.cancelled_at = effective_now
    existing.save(
        update_fields=["status", "cancellation_reason", "cancelled_at", "updated_at"]
    )

    utc_start, utc_end, effective_range = _validate_provider_and_service_window(
        provider=target_provider,
        service=existing.service,
        start_at=new_start_at,
        now_utc=effective_now,
    )

    verify_slot_hold_for_booking(
        provider_id=target_provider.id,
        start_at=utc_start,
        user_id=existing.customer_id,
        hold_token=hold_token,
    )

    try:
        replacement = Appointment.objects.create(
            customer=existing.customer,
            provider=target_provider,
            service=existing.service,
            location=target_provider.location,
            start_at=utc_start,
            end_at=utc_end,
            effective_range=effective_range,
            status=Appointment.Status.CONFIRMED,
            notes=existing.notes,
            rescheduled_from=existing,
        )
    except IntegrityError as exc:
        raise SlotConflictError(
            "Target slot is no longer available; original appointment was preserved."
        ) from exc

    if hold_token:
        transaction.on_commit(
            lambda: release_slot_hold(
                provider_id=target_provider.id,
                start_at=utc_start,
                hold_token=hold_token,
            )
        )

    schedule_appointment_notification(
        replacement.id, NotificationLog.EventType.RESCHEDULED
    )
    record_audit_event(
        actor=actor,
        action="APPOINTMENT_RESCHEDULED",
        entity_type="Appointment",
        entity_id=replacement.id,
        metadata={
            "previous_appointment_id": str(existing.id),
            "new_reference_code": replacement.reference_code,
        },
    )
    return replacement
