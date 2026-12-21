"""Live queue entry model, daily token uniqueness, and transition state machine."""
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.appointments.models import Appointment
from apps.core.validators import phone_validator
from apps.organizations.models import Location, Service
from apps.scheduling.models import Provider


class QueueEntry(models.Model):
    """Represents a scheduled check-in or walk-in customer in a branch's daily queue."""

    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        CALLED = "CALLED", "Called"
        IN_SERVICE = "IN_SERVICE", "In Service"
        SKIPPED = "SKIPPED", "Skipped"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No Show"

    ACTIVE_STATUSES = (
        Status.WAITING,
        Status.CALLED,
        Status.IN_SERVICE,
    )

    ALLOWED_TRANSITIONS: dict[str, set[str]] = {
        Status.WAITING: {Status.CALLED, Status.CANCELLED},
        Status.CALLED: {
            Status.IN_SERVICE,
            Status.SKIPPED,
            Status.NO_SHOW,
            Status.CANCELLED,
        },
        Status.IN_SERVICE: {Status.COMPLETED, Status.CANCELLED},
        Status.SKIPPED: {
            Status.WAITING,
            Status.CALLED,
            Status.NO_SHOW,
            Status.CANCELLED,
        },
        Status.COMPLETED: set(),
        Status.CANCELLED: set(),
        Status.NO_SHOW: set(),
    }

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name="queue_entries",
    )
    service = models.ForeignKey(
        Service,
        on_delete=models.PROTECT,
        related_name="queue_entries",
    )
    provider = models.ForeignKey(
        Provider,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="queue_entries",
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="queue_entries",
    )
    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="queue_entry",
    )

    customer_name = models.CharField(max_length=150)
    customer_phone = models.CharField(
        max_length=20,
        blank=True,
        validators=[phone_validator],
    )
    queue_date = models.DateField(db_index=True)
    token_number = models.CharField(max_length=12)
    priority_score = models.IntegerField(
        default=0,
        help_text="Higher priority is called earlier (e.g. checked-in appointments=100).",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.WAITING,
        db_index=True,
    )
    counter_label = models.CharField(max_length=50, blank=True)
    recall_count = models.PositiveSmallIntegerField(default=0)

    joined_at = models.DateTimeField(auto_now_add=True)
    called_at = models.DateTimeField(null=True, blank=True)
    service_started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-priority_score", "joined_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["location", "queue_date", "token_number"],
                name="uq_queue_location_date_token",
            )
        ]
        indexes = [
            models.Index(
                fields=["location", "queue_date", "status", "-priority_score", "joined_at"],
                name="idx_queue_board_order",
            )
        ]

    def can_transition_to(self, target_status: str) -> bool:
        """Return True if transitioning from current status to target_status is allowed."""
        return target_status in self.ALLOWED_TRANSITIONS.get(self.status, set())

    def assert_transition(self, target_status: str) -> None:
        """Raise ValidationError if transitioning to target_status is invalid."""
        if not self.can_transition_to(target_status):
            raise ValidationError(
                f"Cannot transition queue entry from '{self.status}' to '{target_status}'."
            )

    @property
    def service_duration_seconds(self) -> int | None:
        """Elapsed service duration in seconds once completed."""
        if self.service_started_at and self.completed_at:
            delta = (self.completed_at - self.service_started_at).total_seconds()
            return max(0, int(delta))
        return None

    def clean(self) -> None:
        super().clean()
        if self.service_id and self.location_id and self.service.location_id != self.location_id:
            raise ValidationError(
                {"service": "Queue service must belong to the same branch location."}
            )
        if self.provider_id and self.location_id and self.provider.location_id != self.location_id:
            raise ValidationError(
                {"provider": "Assigned provider must belong to the same branch location."}
            )

    def __str__(self) -> str:
        return f"{self.token_number} ({self.status}) @ {self.location.name} [{self.queue_date}]"
