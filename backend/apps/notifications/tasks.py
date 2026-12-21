"""Idempotent Celery tasks for Email & SMS booking and reminder notifications."""
import logging
from uuid import UUID

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.notifications.messages import render_appointment_message
from apps.notifications.models import NotificationLog
from apps.notifications.providers import deliver_email, deliver_sms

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
