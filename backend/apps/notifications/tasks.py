"""Idempotent Celery tasks for Email & SMS booking and reminder notifications."""
import logging
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from uuid import UUID

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.notifications.messages import (
    render_appointment_message,
    render_queue_called_message,
    render_queue_nearby_message,
)
from apps.notifications.models import NotificationLog
from apps.notifications.providers import deliver_email, deliver_sms
from apps.queues.eta import compute_ticket_position_and_eta
from apps.queues.models import QueueEntry

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_notification_task(
    self,
    *,
    channel: str,
    event_type: str,
    recipient_address: str,
    subject: str,
    body: str,
    idempotency_key: str,
    recipient_user_id: str | None = None,
    appointment_id: str | None = None,
    queue_entry_id: str | None = None,
) -> str:
    """Deliver a single Email or SMS notification idempotently."""
    with transaction.atomic():
        log, _ = NotificationLog.objects.select_for_update().get_or_create(
            idempotency_key=idempotency_key,
            defaults={
                "recipient_user_id": recipient_user_id,
                "appointment_id": appointment_id,
                "queue_entry_id": queue_entry_id,
                "channel": channel,
                "event_type": event_type,
                "recipient_address": recipient_address,
                "subject": subject,
                "body": body,
                "status": NotificationLog.Status.PENDING,
            },
        )
        if log.status in {
            NotificationLog.Status.SENT,
            NotificationLog.Status.SKIPPED,
        }:
            return log.status

        if not recipient_address:
            log.status = NotificationLog.Status.SKIPPED
            log.error_message = "Missing recipient address."
            log.save(update_fields=["status", "error_message"])
            return log.status

    try:
        if channel == NotificationLog.Channel.EMAIL:
            result = deliver_email(
                to_email=recipient_address,
                subject=subject,
                body=body,
            )
        elif channel == NotificationLog.Channel.SMS:
            result = deliver_sms(
                to_phone=recipient_address,
                body=body,
            )
        else:
            raise ValueError(f"Unsupported notification channel: {channel}")
    except Exception as exc:
        NotificationLog.objects.filter(id=log.id).update(
            status=NotificationLog.Status.FAILED,
            error_message=str(exc),
        )
        raise

    NotificationLog.objects.filter(id=log.id).update(
        status=NotificationLog.Status.SENT,
        provider_message_id=result.provider_message_id,
        error_message="",
        sent_at=timezone.now(),
    )
    return NotificationLog.Status.SENT


@shared_task(bind=True, max_retries=2)
def dispatch_appointment_event_task(
    self,
    appointment_id: str,
    event_type: str,
) -> int:
    """Fan out opted-in Email and SMS notifications for an appointment event."""
    appointment = (
        Appointment.objects.filter(id=appointment_id)
        .select_related("customer", "location", "service", "provider")
        .first()
    )
    if appointment is None:
        return 0

    # Skip stale confirmation/reminder deliveries if appointment is no longer confirmed
    if (
        event_type
        in {
            NotificationLog.EventType.BOOKING_CONFIRMED,
            NotificationLog.EventType.RESCHEDULED,
            NotificationLog.EventType.REMINDER_24H,
            NotificationLog.EventType.REMINDER_1H,
        }
        and appointment.status != Appointment.Status.CONFIRMED
    ):
        return 0

    subject, body = render_appointment_message(appointment, event_type)
    customer = appointment.customer
    dispatched = 0

    if customer.email_notifications_enabled and customer.email:
        send_notification_task.delay(
            channel=NotificationLog.Channel.EMAIL,
            event_type=event_type,
            recipient_address=customer.email,
            subject=subject,
            body=body,
            idempotency_key=f"appt:{appointment.id}:{event_type}:EMAIL",
            recipient_user_id=str(customer.id),
            appointment_id=str(appointment.id),
        )
        dispatched += 1

    if customer.sms_notifications_enabled and customer.phone_number:
        send_notification_task.delay(
            channel=NotificationLog.Channel.SMS,
            event_type=event_type,
            recipient_address=customer.phone_number,
            subject="",
            body=body,
            idempotency_key=f"appt:{appointment.id}:{event_type}:SMS",
            recipient_user_id=str(customer.id),
            appointment_id=str(appointment.id),
        )
        dispatched += 1

    return dispatched


def schedule_appointment_notification(
    appointment_id: UUID | str,
    event_type: str,
) -> None:
    """Enqueue appointment notifications strictly after DB transaction commit."""
    appt_id_str = str(appointment_id)

    def _enqueue() -> None:
        try:
            dispatch_appointment_event_task.delay(appt_id_str, event_type)
        except Exception as exc:
            logger.warning(
                "Unable to enqueue appointment notification (%s, %s): %s",
                appt_id_str,
                event_type,
                exc,
            )

    transaction.on_commit(_enqueue)


def reminder_windows(
    now_utc: datetime,
) -> tuple[tuple[datetime, datetime], tuple[datetime, datetime]]:
    """Compute (24h_window, 1h_window) UTC bounds around now_utc."""
    w24 = (
        now_utc + timedelta(hours=23, minutes=45),
        now_utc + timedelta(hours=24, minutes=15),
    )
    w1 = (
        now_utc + timedelta(minutes=45),
        now_utc + timedelta(minutes=75),
    )
    return w24, w1


@shared_task
def send_upcoming_appointment_reminders(now_iso: str | None = None) -> dict[str, int]:
    """Periodic task scanning CONFIRMED bookings for 24h and 1h Email/SMS reminders."""
    effective_now = (
        datetime.fromisoformat(now_iso).astimezone(dt_timezone.utc)
        if now_iso
        else datetime.now(dt_timezone.utc)
    )
    (w24_start, w24_end), (w1_start, w1_end) = reminder_windows(effective_now)
    reminded_24h = 0
    reminded_1h = 0

    with transaction.atomic():
        appts_24h = list(
            Appointment.objects.select_for_update(skip_locked=True).filter(
                status=Appointment.Status.CONFIRMED,
                reminder_24h_sent_at__isnull=True,
                start_at__gte=w24_start,
                start_at__lte=w24_end,
            )
        )
        for appt in appts_24h:
            appt.reminder_24h_sent_at = effective_now
            appt.save(update_fields=["reminder_24h_sent_at", "updated_at"])
            schedule_appointment_notification(
                appt.id, NotificationLog.EventType.REMINDER_24H
            )
            reminded_24h += 1

        appts_1h = list(
            Appointment.objects.select_for_update(skip_locked=True).filter(
                status=Appointment.Status.CONFIRMED,
                reminder_1h_sent_at__isnull=True,
                start_at__gte=w1_start,
                start_at__lte=w1_end,
            )
        )
        for appt in appts_1h:
            appt.reminder_1h_sent_at = effective_now
            appt.save(update_fields=["reminder_1h_sent_at", "updated_at"])
            schedule_appointment_notification(
                appt.id, NotificationLog.EventType.REMINDER_1H
            )
            reminded_1h += 1

    return {"reminded_24h": reminded_24h, "reminded_1h": reminded_1h}


@shared_task
def sweep_stale_appointments(now_iso: str | None = None) -> int:
    """Periodic task marking overdue un-checked-in CONFIRMED appointments as NO_SHOW."""
    effective_now = (
        datetime.fromisoformat(now_iso).astimezone(dt_timezone.utc)
        if now_iso
        else datetime.now(dt_timezone.utc)
    )
    grace = timedelta(minutes=settings.APPOINTMENT_NO_SHOW_GRACE_MINUTES)
    cutoff = effective_now - grace

    with transaction.atomic():
        stale = list(
            Appointment.objects.select_for_update(skip_locked=True).filter(
                status=Appointment.Status.CONFIRMED,
                start_at__lt=cutoff,
                queue_entry__isnull=True,
            )
        )
        for appt in stale:
            appt.status = Appointment.Status.NO_SHOW
            appt.save(update_fields=["status", "updated_at"])

    return len(stale)


def _fanout_queue_entry_notification(
    entry: QueueEntry,
    *,
    event_type: str,
    subject: str,
    body: str,
    idempotency_scope: str,
) -> int:
    """Send Email/SMS for a queue ticket respecting customer preferences or walk-in phone."""
    dispatched = 0
    customer = entry.customer

    if customer is not None:
        if customer.email_notifications_enabled and customer.email:
            send_notification_task.delay(
                channel=NotificationLog.Channel.EMAIL,
                event_type=event_type,
                recipient_address=customer.email,
                subject=subject,
                body=body,
                idempotency_key=f"queue:{entry.id}:{event_type}:{idempotency_scope}:EMAIL",
                recipient_user_id=str(customer.id),
                queue_entry_id=str(entry.id),
            )
            dispatched += 1

        sms_target = entry.customer_phone or customer.phone_number
        if customer.sms_notifications_enabled and sms_target:
            send_notification_task.delay(
                channel=NotificationLog.Channel.SMS,
                event_type=event_type,
                recipient_address=sms_target,
                subject="",
                body=body,
                idempotency_key=f"queue:{entry.id}:{event_type}:{idempotency_scope}:SMS",
                recipient_user_id=str(customer.id),
                queue_entry_id=str(entry.id),
            )
            dispatched += 1
    elif entry.customer_phone:
        send_notification_task.delay(
            channel=NotificationLog.Channel.SMS,
            event_type=event_type,
            recipient_address=entry.customer_phone,
            subject="",
            body=body,
            idempotency_key=f"queue:{entry.id}:{event_type}:{idempotency_scope}:SMS",
            queue_entry_id=str(entry.id),
        )
        dispatched += 1

    return dispatched


@shared_task(bind=True, max_retries=2)
def dispatch_queue_notifications_task(self, called_entry_id: str) -> dict[str, int]:
    """Notify the called ticket and the ticket now at waiting position #2."""
    called_entry = (
        QueueEntry.objects.filter(id=called_entry_id)
        .select_related("location", "service", "provider", "customer")
        .first()
    )
    if called_entry is None:
        return {"called": 0, "nearby": 0}

    called_count = 0
    nearby_count = 0

    if called_entry.status == QueueEntry.Status.CALLED:
        subj, body = render_queue_called_message(called_entry)
        called_count = _fanout_queue_entry_notification(
            called_entry,
            event_type=NotificationLog.EventType.QUEUE_CALLED,
            subject=subj,
            body=body,
            idempotency_scope=f"recall-{called_entry.recall_count}",
        )

    waiting_entries = list(
        QueueEntry.objects.filter(
            location_id=called_entry.location_id,
            queue_date=called_entry.queue_date,
            status=QueueEntry.Status.WAITING,
        )
        .select_related("location", "service", "provider", "customer")
        .order_by("-priority_score", "joined_at")[:2]
    )
    if len(waiting_entries) == 2:
        nearby_entry = waiting_entries[1]
        _, eta_minutes = compute_ticket_position_and_eta(nearby_entry)
        subj, body = render_queue_nearby_message(nearby_entry, eta_minutes)
        nearby_count = _fanout_queue_entry_notification(
            nearby_entry,
            event_type=NotificationLog.EventType.QUEUE_NEARBY,
            subject=subj,
            body=body,
            idempotency_scope="pos-2",
        )

    return {"called": called_count, "nearby": nearby_count}


def schedule_queue_notifications(called_entry_id: UUID | str) -> None:
    """Enqueue queue turn & proximity notifications strictly after DB commit."""
    entry_id_str = str(called_entry_id)

    def _enqueue() -> None:
        try:
            dispatch_queue_notifications_task.delay(entry_id_str)
        except Exception as exc:
            logger.warning(
                "Unable to enqueue queue notifications (%s): %s",
                entry_id_str,
                exc,
            )

    transaction.on_commit(_enqueue)
