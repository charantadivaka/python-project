"""Async WebSocket consumer and on_commit broadcast tests."""
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from channels.testing import WebsocketCommunicator
from django.test import override_settings
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User
from apps.organizations.models import Location, Service
from apps.queues.services import call_next_entry, join_walkin_queue
from config.asgi import application

IN_MEMORY_CHANNELS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}

WS_HEADERS = [
    (b"host", b"localhost"),
    (b"origin", b"http://localhost"),
]


@pytest.mark.asyncio
async def test_staff_websocket_rejects_unauthenticated_and_customer_tokens() -> None:
    """StaffQueueConsumer closes unauthenticated connections (4401) and CUSTOMERs (4403)."""
    with override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNELS):
        # Missing token -> 4401
        anon_comm = WebsocketCommunicator(
            application, "/ws/staff/downtown/", headers=WS_HEADERS
        )
        connected, code = await anon_comm.connect()
        assert not connected
        assert code == 4401
        await anon_comm.disconnect()

        # Customer JWT -> forbidden (4403)
        customer = SimpleNamespace(
            id=uuid.uuid4(),
            role=User.Role.CUSTOMER,
            is_superuser=False,
            is_active=True,
        )
        token = AccessToken()
        token["user_id"] = str(customer.id)

        with patch("apps.queues.consumers._get_user_by_id", return_value=customer):
            cust_comm = WebsocketCommunicator(
                application,
                f"/ws/staff/downtown/?token={str(token)}",
                headers=WS_HEADERS,
            )
            connected, code = await cust_comm.connect()
            assert not connected
            assert code == 4403
            await cust_comm.disconnect()


@pytest.mark.asyncio
async def test_queue_board_consumer_snapshot_and_ping_pong() -> None:
    """QueueBoardConsumer sends initial snapshot and answers ping with pong."""
    mock_snapshot = {
        "location": "downtown",
        "location_name": "Downtown Clinic",
        "timezone": "America/New_York",
        "queue_date": "2026-12-22",
        "active_counters": 1,
        "now_serving": [],
        "waiting": [],
        "skipped": [],
    }
    with (
        override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNELS),
        patch(
            "apps.queues.consumers.get_board_snapshot_by_slug",
            return_value=mock_snapshot,
        ),
    ):
        comm = WebsocketCommunicator(
            application, "/ws/queue/downtown/", headers=WS_HEADERS
        )
        connected, _ = await comm.connect()
        assert connected

        initial = await comm.receive_json_from()
        assert initial == {"type": "board.snapshot", "payload": mock_snapshot}

        await comm.send_json_to({"type": "ping"})
        pong = await comm.receive_json_from()
        assert pong == {"type": "pong"}

        await comm.disconnect()


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_on_commit_broadcast_delivers_board_and_ticket_updates() -> None:
    """Calling next ticket commits DB changes and pushes live WS updates to board & ticket."""
    from channels.db import database_sync_to_async

    def setup_data():
        loc = Location.objects.create(
            name="Downtown", slug="downtown", timezone="UTC"
        )
        svc = Service.objects.create(
            location=loc, name="Consult", duration_minutes=20, queue_prefix="A"
        )
        staff = User.objects.create_user(
            email="staff@example.com",
            password="StrongPassword123!",
            full_name="Staff",
            role=User.Role.STAFF,
        )
        cust = User.objects.create_user(
            email="cust@example.com",
            password="StrongPassword123!",
            full_name="Customer",
        )
        entry = join_walkin_queue(
            location_slug="downtown", service_id=svc.id, actor=cust
        )
        return loc, staff, entry

    with override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNELS):
        _, staff, entry = await database_sync_to_async(setup_data)()

        board_comm = WebsocketCommunicator(
            application, "/ws/queue/downtown/", headers=WS_HEADERS
        )
        ticket_comm = WebsocketCommunicator(
            application, f"/ws/queue/ticket/{entry.id}/", headers=WS_HEADERS
        )

        assert (await board_comm.connect())[0]
        assert (await ticket_comm.connect())[0]
        await board_comm.receive_json_from()  # initial snapshot
        await ticket_comm.receive_json_from()  # initial snapshot

        await database_sync_to_async(call_next_entry)(
            location_slug="downtown",
            staff_user=staff,
            counter_label="Desk 2",
        )

        board_msg = await board_comm.receive_json_from()
        ticket_msg = await ticket_comm.receive_json_from()

        assert board_msg["type"] == "board.update"
        assert board_msg["payload"]["now_serving"][0]["token_number"] == "A-001"
        assert ticket_msg["type"] == "ticket.update"
        assert ticket_msg["payload"]["status"] == "CALLED"
        assert ticket_msg["payload"]["counter_label"] == "Desk 2"

        await board_comm.disconnect()
        await ticket_comm.disconnect()
