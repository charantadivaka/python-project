"""Appointment API URL routing."""
from django.urls import path

from apps.appointments.views import (
    AppointmentCancelView,
    AppointmentCreateView,
    AppointmentDetailView,
    AppointmentRescheduleView,
    HoldSlotView,
    MyAppointmentListView,
)

urlpatterns = [
    path("hold/", HoldSlotView.as_view(), name="appointment-hold"),
    path("my/", MyAppointmentListView.as_view(), name="appointment-my-list"),
    path("", AppointmentCreateView.as_view(), name="appointment-create"),
    path("<uuid:pk>/", AppointmentDetailView.as_view(), name="appointment-detail"),
    path("<uuid:pk>/cancel/", AppointmentCancelView.as_view(), name="appointment-cancel"),
    path(
        "<uuid:pk>/reschedule/",
        AppointmentRescheduleView.as_view(),
        name="appointment-reschedule",
    ),
]
