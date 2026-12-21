"""Notification audit log model with unique idempotency keys."""
import uuid

from django.conf import settings
from django.db import models

from apps.appointments.models import Appointment
from apps.queues.models import QueueEntry


class NotificationLog(models.Model):
    """Immutable audit record of Email/SMS notifications sent by the platform."""

    class Channel(models.TextChoices):
        EMAIL = "EMAIL", "Email"
        SMS = "SMS", "SMS"

    class EventType(models.TextChoices):
        BOOKING_CONFIRMED = "BOOKING_CONFIRMED", "Booking Confirmed"
        RESCHEDULED = "RESCHEDULED", "Appointment Rescheduled"
        CANCELLED = "CANCELLED", "Appointment Cancelled"
        REMINDER_24H = "REMINDER_24H", "24-Hour Reminder"
        REMINDER_1H = "REMINDER_1H", "1-Hour Reminder"
        QUEUE_CALLED = "QUEUE_CALLED", "Queue Turn Called"
        QUEUE_NEARBY = "QUEUE_NEARBY", "Queue Almost Up"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"
        SKIPPED = "SKIPPED", "Skipped"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )
    queue_entry = models.ForeignKey(
        QueueEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )
    channel = models.CharField(
        max_length=16,
        choices=Channel.choices,
        db_index=True,
    )
    event_type = models.CharField(
        max_length=32,
        choices=EventType.choices,
        db_index=True,
    )
    recipient_address = models.CharField(max_length=255)
    subject = models.CharField(max_length=255, blank=True)
    body = models.TextField()
    idempotency_key = models.CharField(max_length=128, unique=True, db_index=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    provider_message_id = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["recipient_user", "-created_at"],
                name="idx_notif_user_created",
            )
        ]

    def __str__(self) -> str:
        return f"[{self.channel}] {self.event_type} -> {self.recipient_address} ({self.status})"
