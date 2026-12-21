"""Provider profiles, weekly availability schedules, and time-off exceptions."""
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.organizations.models import Location, Service


class Provider(models.Model):
    """Staff member or specialist delivering services at a branch."""

    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        BUSY = "BUSY", "Busy"
        BREAK = "BREAK", "On Break"
        OFFLINE = "OFFLINE", "Offline"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="provider_profile",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name="providers",
    )
    services = models.ManyToManyField(
        Service,
        related_name="providers",
        blank=True,
    )
    display_name = models.CharField(max_length=150)
    bio = models.TextField(blank=True)
    avatar = models.FileField(upload_to="providers/avatars/", blank=True, null=True)
    is_accepting_walkins = models.BooleanField(default=True)
    current_status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.AVAILABLE,
        db_index=True,
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_name"]

    def __str__(self) -> str:
        return f"{self.display_name} @ {self.location.name}"


class AvailabilityRule(models.Model):
    """Recurring weekly working hours window for a provider."""

    class DayOfWeek(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.ForeignKey(
        Provider,
        on_delete=models.CASCADE,
        related_name="availability_rules",
    )
    day_of_week = models.PositiveSmallIntegerField(choices=DayOfWeek.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["day_of_week", "start_time"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start_time__lt=models.F("end_time")),
                name="ck_availability_start_lt_end",
            ),
            models.CheckConstraint(
                condition=models.Q(day_of_week__gte=0, day_of_week__lte=6),
                name="ck_availability_day_range",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError(
                {"end_time": "end_time must be strictly after start_time."}
            )

    def __str__(self) -> str:
        return (
            f"{self.provider.display_name} - "
            f"{self.get_day_of_week_display()} {self.start_time}-{self.end_time}"
        )


class TimeOff(models.Model):
    """One-off holiday, break, or unavailability window for a provider."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.ForeignKey(
        Provider,
        on_delete=models.CASCADE,
        related_name="time_off_blocks",
    )
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start_at__lt=models.F("end_at")),
                name="ck_timeoff_start_lt_end",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.start_at and self.end_at and self.start_at >= self.end_at:
            raise ValidationError(
                {"end_at": "end_at must be strictly after start_at."}
            )

    def __str__(self) -> str:
        return f"{self.provider.display_name} time-off ({self.start_at} - {self.end_at})"
