"""Public and customer-facing queue API routes."""
from django.urls import path

from apps.queues.views import (
    AppointmentCheckInView,
    JoinWalkInQueueView,
    PublicQueueBoardView,
    QueueTicketCancelView,
    QueueTicketDetailView,
)

urlpatterns = [
    path("join/", JoinWalkInQueueView.as_view(), name="queue-join"),
    path("checkin/", AppointmentCheckInView.as_view(), name="queue-checkin"),
    path("ticket/<uuid:pk>/", QueueTicketDetailView.as_view(), name="queue-ticket-detail"),
    path(
        "ticket/<uuid:pk>/cancel/",
        QueueTicketCancelView.as_view(),
        name="queue-ticket-cancel",
    ),
    path("<slug:slug>/board/", PublicQueueBoardView.as_view(), name="queue-board"),
]
