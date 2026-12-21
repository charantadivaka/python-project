"""Appointment model with PostgreSQL GiST exclusion constraint."""
import secrets
import uuid
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.backends.postgresql.psycopg_any import DateTimeTZRange

from apps.organizations.models import Location, Service
from apps.scheduling.models import Provider

ACTIVE_APPOINTMENT_STATUSES = (
    "PENDING",
    "CONFIRMED",
    "CHECKED_IN",
    "IN_SERVICE",
)

_REF_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_reference_code() -> str:
    """Generate a readable unique appointment reference code (e.g. APT-9F4K2M)."""
    suffix = "".join(secrets.choice(_REF_ALPHABET) for _ in range(6))
    return f"APT-{suffix}"


def compute_effective_range(
    start_at: datetime,
    end_at: datetime,
    *,
    buffer_before_minutes: int = 0,
    buffer_after_minutes: int = 0,
) -> DateTimeTZRange:
    """Build half-open [start - buffer_before, end + buffer_after) UTC range."""
    lower = start_at - timedelta(minutes=buffer_before_minutes)
    upper = end_at + timedelta(minutes=buffer_after_minutes)
    return DateTimeTZRange(lower, upper, "[)")


class Appointment(models.Model):
    """Scheduled customer appointment guarded against overlapping provider bookings."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        CHECKED_IN = "CHECKED_IN", "Checked In"
        IN_SERVICE = "IN_SERVICE", "In Service"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No Show"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference_code = models.CharField(
        max_length=12,
        unique=True,
        default=generate_reference_code,
        editable=False,
        db_index=True,
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    provider = models.ForeignKey(
        Provider,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    service = models.ForeignKey(
        Service,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    start_at = models.DateTimeField(db_index=True)
    end_at = models.DateTimeField()
    effective_range = DateTimeRangeField(
        help_text="Half-open [start - buffer_before, end + buffer_after) range.",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CONFIRMED,
        db_index=True,
    )
    notes = models.TextField(blank=True)

    rescheduled_from = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rescheduled_to",
    )
    cancellation_reason = models.CharField(max_length=255, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    reminder_24h_sent_at = models.DateTimeField(null=True, blank=True)
    reminder_1h_sent_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_at"]
        indexes = [
            models.Index(fields=["location", "start_at"], name="idx_appt_location_start"),
            models.Index(fields=["customer", "start_at"], name="idx_appt_customer_start"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start_at__lt=models.F("end_at")),
                name="ck_appointment_start_lt_end",
            ),
            ExclusionConstraint(
                name="ex_no_overlapping_active_appointments",
                expressions=[
                    ("provider", RangeOperators.EQUAL),
                    ("effective_range", RangeOperators.OVERLAPS),
                ],
                condition=models.Q(status__in=ACTIVE_APPOINTMENT_STATUSES),
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.start_at and self.end_at and self.start_at >= self.end_at:
            raise ValidationError({"end_at": "end_at must be strictly after start_at."})
        if self.service_id and self.location_id and self.service.location_id != self.location_id:
            raise ValidationError(
                {"service": "Selected service does not belong to the chosen branch."}
            )
        if self.provider_id and self.location_id and self.provider.location_id != self.location_id:
            raise ValidationError(
                {"provider": "Selected provider does not belong to the chosen branch."}
            )

    def save(self, *args, **kwargs) -> None:
        if self.effective_range is None and self.start_at and self.end_at:
            buffer_before = self.service.buffer_before_minutes if self.service_id else 0
            buffer_after = self.service.buffer_after_minutes if self.service_id else 0
            self.effective_range = compute_effective_range(
                self.start_at,
                self.end_at,
                buffer_before_minutes=buffer_before,
                buffer_after_minutes=buffer_after,
            )
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.reference_code} ({self.status}) @ {self.start_at.isoformat()}"
