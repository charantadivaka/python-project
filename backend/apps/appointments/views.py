"""API views for slot holds and double-booking-proof appointments."""
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.appointments.exceptions import BookingError
from apps.appointments.models import ACTIVE_APPOINTMENT_STATUSES, Appointment
from apps.appointments.serializers import (
    AppointmentCreateSerializer,
    AppointmentSerializer,
    SlotHoldCreateSerializer,
)
from apps.appointments.services import create_appointment, hold_slot


def _error_response(exc: BookingError) -> Response:
    return Response(
        {"detail": exc.message, "code": exc.code},
        status=exc.status_code,
    )


class HoldSlotView(APIView):
    """Acquire a short-lived soft hold on a slot before final booking confirmation."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = SlotHoldCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            hold = hold_slot(
                user=request.user,
                provider_id=data["provider"],
                service_id=data["service"],
                start_at=data["start_at"],
            )
        except BookingError as exc:
            return _error_response(exc)

        return Response(
            {
                "hold_token": hold.hold_token,
                "provider": hold.provider_id,
                "start_at": hold.start_at.isoformat().replace("+00:00", "Z"),
                "end_at": hold.end_at.isoformat().replace("+00:00", "Z"),
                "expires_at": hold.expires_at.isoformat().replace("+00:00", "Z"),
            },
            status=status.HTTP_201_CREATED,
        )


class AppointmentCreateView(APIView):
    """Create a confirmed appointment with pessimistic locking and DB exclusion check."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = AppointmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            appointment = create_appointment(
                customer=request.user,
                provider_id=data["provider"],
                service_id=data["service"],
                start_at=data["start_at"],
                notes=data["notes"],
                hold_token=data.get("hold_token") or None,
            )
        except BookingError as exc:
            return _error_response(exc)

        return Response(
            AppointmentSerializer(appointment).data,
            status=status.HTTP_201_CREATED,
        )


class MyAppointmentListView(generics.ListAPIView):
    """List appointments belonging to the currently authenticated customer."""

    permission_classes = [IsAuthenticated]
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        queryset = (
            Appointment.objects.filter(customer=self.request.user)
            .select_related("location", "service", "provider", "customer")
        )
        scope = self.request.query_params.get("scope")
        now = timezone.now()
        if scope == "upcoming":
            queryset = queryset.filter(
                status__in=ACTIVE_APPOINTMENT_STATUSES,
                end_at__gte=now,
            ).order_by("start_at")
        elif scope == "past":
            queryset = queryset.exclude(
                status__in=ACTIVE_APPOINTMENT_STATUSES,
                end_at__gte=now,
            ).order_by("-start_at")
        return queryset


class AppointmentDetailView(generics.RetrieveAPIView):
    """Retrieve a single appointment if the user is the owner or staff/provider/admin."""

    permission_classes = [IsAuthenticated]
    serializer_class = AppointmentSerializer
    queryset = Appointment.objects.select_related(
        "location", "service", "provider", "customer"
    )

    def get_object(self) -> Appointment:
        appointment = super().get_object()
        user = self.request.user
        is_privileged = (
            user.role in {User.Role.STAFF, User.Role.PROVIDER, User.Role.ADMIN}
            or user.is_superuser
        )
        if not is_privileged and appointment.customer_id != user.id:
            raise PermissionDenied("You do not have permission to view this appointment.")
        return appointment
