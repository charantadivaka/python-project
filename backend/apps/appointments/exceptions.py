"""Domain exceptions for appointment booking and lifecycle transitions."""
from rest_framework import status


class BookingError(Exception):
    """Base error mapped cleanly to DRF JSON responses."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "booking_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class SlotConflictError(BookingError):
    """Raised when a slot is held, overlapping, or violates DB exclusion constraints."""

    status_code = status.HTTP_409_CONFLICT
    code = "slot_conflict"


class InvalidBookingWindowError(BookingError):
    """Raised when a requested booking violates availability, lead time, or policy."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "invalid_booking_window"


class AppointmentPermissionError(BookingError):
    """Raised when a user attempts an unauthorized action on an appointment."""

    status_code = status.HTTP_403_FORBIDDEN
    code = "permission_denied"
