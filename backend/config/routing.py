"""WebSocket URL routing for Django Channels."""
from apps.queues.routing import websocket_urlpatterns as queue_ws_urlpatterns

websocket_urlpatterns: list = [
    *queue_ws_urlpatterns,
]
