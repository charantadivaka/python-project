"""Appointment API URL routing."""
from django.urls import path

from apps.appointments.views import (
    AppointmentCreateView,
    AppointmentDetailView,
    HoldSlotView,
    MyAppointmentListView,
)

urlpatterns = [
    path("hold/", HoldSlotView.as_view(), name="appointment-hold"),
    path("my/", MyAppointmentListView.as_view(), name="appointment-my-list"),
    path("", AppointmentCreateView.as_view(), name="appointment-create"),
    path("<uuid:pk>/", AppointmentDetailView.as_view(), name="appointment-detail"),
]
