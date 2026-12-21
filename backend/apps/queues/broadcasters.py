"""Transaction-safe WebSocket group broadcasts for live queue updates."""
import logging
from uuid import UUID

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from apps.organizations.models import Location
from apps.queues.snapshots import build_board_snapshot, get_ticket_snapshot

logger = logging.getLogger(__name__)


def board_group_name(location_slug: str) -> str:
    return f"queue_board_{location_slug}"


def ticket_group_name(ticket_id: str) -> str:
    return f"queue_ticket_{ticket_id}"


def staff_group_name(location_slug: str) -> str:
    return f"queue_staff_{location_slug}"


def _emit_queue_broadcast(
    location_id: UUID,
    affected_ticket_ids: list[str] | None = None,
) -> None:
    """Compute latest board + ticket snapshots and push to Channels groups."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return

    location = Location.objects.filter(id=location_id, is_active=True).first()
    if location is None:
        return

    board_payload = build_board_snapshot(location)
    board_event = {
        "type": "queue_update",
        "data": {"type": "board.update", "payload": board_payload},
    }

    try:
        async_to_sync(channel_layer.group_send)(
            board_group_name(location.slug),
            board_event,
        )
        async_to_sync(channel_layer.group_send)(
            staff_group_name(location.slug),
            board_event,
        )

        # Broadcast updated live position/ETA to active tickets on the board
        active_ticket_map: dict[str, dict] = {}
        for ticket in (
            board_payload["now_serving"]
            + board_payload["waiting"]
            + board_payload["skipped"]
        ):
            active_ticket_map[str(ticket["id"])] = ticket

        for tid, ticket_data in active_ticket_map.items():
            async_to_sync(channel_layer.group_send)(
                ticket_group_name(tid),
                {
                    "type": "queue_update",
                    "data": {"type": "ticket.update", "payload": ticket_data},
                },
            )

        # Also notify any explicitly affected tickets that transitioned to terminal states
        for tid in affected_ticket_ids or []:
            if tid in active_ticket_map:
                continue
            ticket_data = get_ticket_snapshot(tid)
            if ticket_data is not None:
                async_to_sync(channel_layer.group_send)(
                    ticket_group_name(tid),
                    {
                        "type": "queue_update",
                        "data": {"type": "ticket.update", "payload": ticket_data},
                    },
                )
    except Exception as exc:
        logger.warning("Failed to broadcast queue update over Channels: %s", exc)


def schedule_queue_broadcast(
    location_id: UUID,
    affected_ticket_ids: list[str] | None = None,
) -> None:
    """Emit WebSocket queue updates strictly after the enclosing DB transaction commits."""
    ticket_list = list(affected_ticket_ids or [])
    transaction.on_commit(
        lambda: _emit_queue_broadcast(location_id, ticket_list)
    )
