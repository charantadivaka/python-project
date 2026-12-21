"""Domain exceptions for queue management operations."""
from rest_framework import status


class QueueError(Exception):
    """Base domain error for queue operations."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "queue_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class QueueCapacityError(QueueError):
    """Raised when a branch walk-in queue reaches max_walkin_queue_size."""

    status_code = status.HTTP_409_CONFLICT
    code = "queue_full"


class InvalidQueueTransitionError(QueueError):
    """Raised when a queue state transition is not permitted."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "invalid_queue_transition"


class QueueCheckInError(QueueError):
    """Raised when appointment check-in violates status or window rules."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "checkin_not_allowed"
