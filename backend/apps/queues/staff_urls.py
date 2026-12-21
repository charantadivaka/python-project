"""Staff and provider desk queue management routes."""
from django.urls import path

from apps.queues.views import (
    StaffCallNextView,
    StaffQueueActionView,
    StaffQueueBoardView,
    StaffTodayAppointmentsView,
)

urlpatterns = [
    path("queues/<slug:slug>/", StaffQueueBoardView.as_view(), name="staff-queue-board"),
    path(
        "queues/<slug:slug>/call-next/",
        StaffCallNextView.as_view(),
        name="staff-queue-call-next",
    ),
    path(
        "queues/<uuid:pk>/start/",
        StaffQueueActionView.as_view(action_name="start"),
        name="staff-queue-start",
    ),
    path(
        "queues/<uuid:pk>/complete/",
        StaffQueueActionView.as_view(action_name="complete"),
        name="staff-queue-complete",
    ),
    path(
        "queues/<uuid:pk>/skip/",
        StaffQueueActionView.as_view(action_name="skip"),
        name="staff-queue-skip",
    ),
    path(
        "queues/<uuid:pk>/recall/",
        StaffQueueActionView.as_view(action_name="recall"),
        name="staff-queue-recall",
    ),
    path(
        "queues/<uuid:pk>/no-show/",
        StaffQueueActionView.as_view(action_name="no_show"),
        name="staff-queue-no-show",
    ),
    path(
        "appointments/<slug:slug>/",
        StaffTodayAppointmentsView.as_view(),
        name="staff-today-appointments",
    ),
]
