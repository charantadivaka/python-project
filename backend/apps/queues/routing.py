"""WebSocket URL patterns for live queue tracking."""
from django.urls import re_path

from apps.queues.consumers import (
    QueueBoardConsumer,
    QueueTicketConsumer,
    StaffQueueConsumer,
)

websocket_urlpatterns = [
    re_path(
        r"^ws/queue/ticket/(?P<ticket_id>[0-9a-f-]+)/$",
        QueueTicketConsumer.as_asgi(),
    ),
    re_path(
        r"^ws/queue/(?P<location_slug>[-a-zA-Z0-9_]+)/$",
        QueueBoardConsumer.as_asgi(),
    ),
    re_path(
        r"^ws/staff/(?P<location_slug>[-a-zA-Z0-9_]+)/$",
        StaffQueueConsumer.as_asgi(),
    ),
]
