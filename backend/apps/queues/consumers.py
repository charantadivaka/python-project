"""Django Channels async WebSocket consumers for live queue boards, tickets, and staff desks."""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User
from apps.queues.broadcasters import (
    board_group_name,
    staff_group_name,
    ticket_group_name,
)
from apps.queues.snapshots import get_board_snapshot_by_slug, get_ticket_snapshot


def _extract_bearer_or_query_token(scope: dict) -> str | None:
    """Extract JWT access token from ?token=... query param or Authorization header."""
    raw_qs = scope.get("query_string", b"").decode("utf-8", errors="ignore")
    query_params = parse_qs(raw_qs)
    token_values = query_params.get("token")
    if token_values and token_values[0]:
        return token_values[0]

    for header_name, header_value in scope.get("headers", []):
        if header_name.lower() == b"authorization":
            decoded = header_value.decode("utf-8", errors="ignore")
            if decoded.lower().startswith("bearer "):
                return decoded[7:].strip()
    return None


@database_sync_to_async
def _get_user_by_id(user_id: str) -> User | None:
    return User.objects.filter(id=user_id, is_active=True).first()


class _HeartbeatJsonConsumer(AsyncJsonWebsocketConsumer):
    """Base consumer supporting heartbeat pings and group update forwarding."""

    async def receive_json(self, content: dict, **kwargs) -> None:
        if content.get("type") == "ping":
            await self.send_json({"type": "pong"})

    async def queue_update(self, event: dict) -> None:
        await self.send_json(event["data"])


class QueueBoardConsumer(_HeartbeatJsonConsumer):
    """Live public lobby display board room per branch slug."""

    async def connect(self) -> None:
        self.location_slug = self.scope["url_route"]["kwargs"]["location_slug"]
        self.group_name = board_group_name(self.location_slug)

        snapshot = await database_sync_to_async(get_board_snapshot_by_slug)(
            self.location_slug
        )
        if snapshot is None:
            await self.close(code=4404)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"type": "board.snapshot", "payload": snapshot})

    async def disconnect(self, code: int) -> None:
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)


class QueueTicketConsumer(_HeartbeatJsonConsumer):
    """Live mobile queue tracker room for a single QueueEntry UUID."""

    async def connect(self) -> None:
        self.ticket_id = str(self.scope["url_route"]["kwargs"]["ticket_id"])
        self.group_name = ticket_group_name(self.ticket_id)

        snapshot = await database_sync_to_async(get_ticket_snapshot)(self.ticket_id)
        if snapshot is None:
            await self.close(code=4404)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"type": "ticket.snapshot", "payload": snapshot})

    async def disconnect(self, code: int) -> None:
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)


class StaffQueueConsumer(_HeartbeatJsonConsumer):
    """JWT-authenticated live desk console stream for staff, providers, and admins."""

    async def connect(self) -> None:
        token_str = _extract_bearer_or_query_token(self.scope)
        if not token_str:
            await self.close(code=4401)
            return

        try:
            token = AccessToken(token_str)
            user_id = str(token["user_id"])
        except (TokenError, KeyError):
            await self.close(code=4401)
            return

        user = await _get_user_by_id(user_id)
        if user is None:
            await self.close(code=4401)
            return

        is_privileged = (
            user.role in {User.Role.STAFF, User.Role.PROVIDER, User.Role.ADMIN}
            or user.is_superuser
        )
        if not is_privileged:
            await self.close(code=4403)
            return

        self.location_slug = self.scope["url_route"]["kwargs"]["location_slug"]
        self.group_name = staff_group_name(self.location_slug)

        snapshot = await database_sync_to_async(get_board_snapshot_by_slug)(
            self.location_slug
        )
        if snapshot is None:
            await self.close(code=4404)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"type": "board.snapshot", "payload": snapshot})

    async def disconnect(self, code: int) -> None:
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
