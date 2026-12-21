"""Shared validators across apps."""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

phone_validator = RegexValidator(
    regex=r"^\+?[1-9]\d{6,14}$",
    message="Phone number must be in E.164 format (e.g. +15551234567).",
)


def validate_iana_timezone(value: str) -> str:
    """Ensure the provided string is a valid IANA timezone name."""
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ValidationError(f"'{value}' is not a valid IANA timezone.") from exc
    return value
