"""Pure message formatting helpers for appointment and queue notifications."""
from zoneinfo import ZoneInfo

from apps.appointments.models import Appointment
from apps.notifications.models import NotificationLog
from apps.queues.models import QueueEntry


def format_appointment_local_time(appointment: Appointment) -> str:
    """Format appointment start time in the branch's IANA timezone."""
    tz = ZoneInfo(appointment.location.timezone)
    local_dt = appointment.start_at.astimezone(tz)
    return local_dt.strftime("%a %b %d, %Y at %I:%M %p %Z")


def render_appointment_message(
    appointment: Appointment,
    event_type: str,
) -> tuple[str, str]:
    """Build (subject, body) for an appointment lifecycle or reminder event."""
    when = format_appointment_local_time(appointment)
    ref = appointment.reference_code
    branch = appointment.location.name
    service = appointment.service.name
    provider = appointment.provider.display_name

    if event_type == NotificationLog.EventType.BOOKING_CONFIRMED:
        return (
            f"Booking Confirmed ({ref}) — {branch}",
            f"Your {service} with {provider} at {branch} is confirmed for {when}. "
            f"Reference code: {ref}.",
        )

    if event_type == NotificationLog.EventType.RESCHEDULED:
        return (
            f"Appointment Rescheduled ({ref}) — {branch}",
            f"Your {service} with {provider} at {branch} has been rescheduled to {when}. "
            f"New reference code: {ref}.",
        )

    if event_type == NotificationLog.EventType.CANCELLED:
        return (
            f"Appointment Cancelled ({ref}) — {branch}",
            f"Your {service} appointment ({ref}) at {branch} originally scheduled for {when} "
            "has been cancelled.",
        )

    if event_type == NotificationLog.EventType.REMINDER_24H:
        return (
            f"Reminder: Tomorrow's Appointment ({ref})",
            f"Reminder: You have {service} with {provider} at {branch} tomorrow ({when}). "
            f"Reference: {ref}.",
        )

    if event_type == NotificationLog.EventType.REMINDER_1H:
        return (
            f"Reminder: Appointment in 1 Hour ({ref})",
            f"Reminder: Your {service} with {provider} at {branch} starts at {when}. "
            f"Check in with reference {ref}.",
        )

    return (
        f"Appointment Update ({ref})",
        f"Update regarding your {service} appointment ({ref}) at {branch} on {when}.",
    )


def render_queue_called_message(entry: QueueEntry) -> tuple[str, str]:
    """Build (subject, body) when a queue ticket is called to a counter."""
    counter = (
        entry.counter_label
        or (entry.provider.display_name if entry.provider_id else "")
        or "the front desk"
    )
    return (
        f"Your Turn: Ticket {entry.token_number} — {entry.location.name}",
        f"Ticket {entry.token_number} for {entry.service.name} at {entry.location.name} "
        f"is now being called! Please proceed to {counter}.",
    )


def render_queue_nearby_message(
    entry: QueueEntry,
    eta_minutes: int,
) -> tuple[str, str]:
    """Build (subject, body) when a waiting ticket reaches position #2."""
    return (
        f"Almost Your Turn: Ticket {entry.token_number} — {entry.location.name}",
        f"Heads up! Ticket {entry.token_number} for {entry.service.name} at "
        f"{entry.location.name} is 2nd in line (estimated wait ~{eta_minutes} min).",
    )
