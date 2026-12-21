"""REST API views for customer queues, lobby boards, and staff desk controls."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsProviderOrStaffOrAdmin
from apps.appointments.exceptions import BookingError
from apps.appointments.models import Appointment
from apps.appointments.serializers import AppointmentSerializer
from apps.organizations.models import Location
from apps.queues.eta import get_active_counter_count
from apps.queues.exceptions import QueueError
from apps.queues.models import QueueEntry
from apps.queues.serializers import (
    AppointmentCheckInSerializer,
    CallNextSerializer,
    QueueEntrySerializer,
    WalkInJoinSerializer,
)
from apps.queues.services import (
    branch_local_today,
    call_next_entry,
    cancel_queue_entry,
    checkin_appointment,
    complete_queue_service,
    join_walkin_queue,
    mark_queue_no_show,
    recall_queue_entry,
    skip_queue_entry,
    start_queue_service,
)


def _queue_error_response(exc: QueueError | BookingError) -> Response:
    return Response(
        {"detail": exc.message, "code": exc.code},
        status=exc.status_code,
    )


def build_board_snapshot(location: Location) -> dict:
    """Build serialized lobby board snapshot for REST and WebSocket delivery."""
    today = branch_local_today(location)
    entries = list(
        QueueEntry.objects.filter(location=location, queue_date=today)
        .select_related("location", "service", "provider")
        .order_by("-priority_score", "joined_at")
    )
    now_serving = [
        e
        for e in entries
        if e.status in {QueueEntry.Status.CALLED, QueueEntry.Status.IN_SERVICE}
    ]
    waiting = [e for e in entries if e.status == QueueEntry.Status.WAITING]
    skipped = [e for e in entries if e.status == QueueEntry.Status.SKIPPED]

    return {
        "location": location.slug,
        "location_name": location.name,
        "timezone": location.timezone,
        "queue_date": today.isoformat(),
        "active_counters": get_active_counter_count(location.id),
        "now_serving": QueueEntrySerializer(now_serving, many=True).data,
        "waiting": QueueEntrySerializer(waiting, many=True).data,
        "skipped": QueueEntrySerializer(skipped, many=True).data,
    }


class JoinWalkInQueueView(APIView):
    """Join a branch walk-in queue."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = WalkInJoinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            entry = join_walkin_queue(
                location_slug=data["location"],
                service_id=data["service"],
                actor=request.user,
                customer_name=data["customer_name"],
                customer_phone=data["customer_phone"],
                preferred_provider_id=data.get("provider"),
            )
        except (QueueError, BookingError) as exc:
            return _queue_error_response(exc)

        return Response(QueueEntrySerializer(entry).data, status=status.HTTP_201_CREATED)


class AppointmentCheckInView(APIView):
    """Check in a scheduled appointment by reference code into the live queue."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = AppointmentCheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            entry = checkin_appointment(
                reference_code=serializer.validated_data["reference_code"],
                actor=request.user,
            )
        except (QueueError, BookingError) as exc:
            return _queue_error_response(exc)

        return Response(QueueEntrySerializer(entry).data, status=status.HTTP_201_CREATED)


class QueueTicketDetailView(APIView):
    """Retrieve live queue position and ETA for a ticket UUID."""

    permission_classes = [AllowAny]

    def get(self, request: Request, pk) -> Response:
        entry = get_object_or_404(
            QueueEntry.objects.select_related("location", "service", "provider"),
            id=pk,
        )
        return Response(QueueEntrySerializer(entry).data, status=status.HTTP_200_OK)


class QueueTicketCancelView(APIView):
    """Cancel/leave an active queue ticket."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk) -> Response:
        try:
            entry = cancel_queue_entry(entry_id=pk, actor=request.user)
        except (QueueError, BookingError) as exc:
            return _queue_error_response(exc)
        return Response(QueueEntrySerializer(entry).data, status=status.HTTP_200_OK)


class PublicQueueBoardView(APIView):
    """Public lobby display snapshot for a branch."""

    permission_classes = [AllowAny]

    def get(self, request: Request, slug: str) -> Response:
        location = get_object_or_404(Location, slug=slug, is_active=True)
        return Response(build_board_snapshot(location), status=status.HTTP_200_OK)


class StaffQueueBoardView(APIView):
    """Staff/provider console queue board snapshot."""

    permission_classes = [IsProviderOrStaffOrAdmin]

    def get(self, request: Request, slug: str) -> Response:
        location = get_object_or_404(Location, slug=slug, is_active=True)
        return Response(build_board_snapshot(location), status=status.HTTP_200_OK)


class StaffCallNextView(APIView):
    """Call the next customer in the branch queue."""

    permission_classes = [IsProviderOrStaffOrAdmin]

    def post(self, request: Request, slug: str) -> Response:
        serializer = CallNextSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            entry = call_next_entry(
                location_slug=slug,
                staff_user=request.user,
                service_id=data.get("service"),
                counter_label=data["counter_label"],
            )
        except (QueueError, BookingError) as exc:
            return _queue_error_response(exc)

        return Response(QueueEntrySerializer(entry).data, status=status.HTTP_200_OK)


class StaffQueueActionView(APIView):
    """Execute a lifecycle action (start, complete, skip, recall, no-show) on a ticket."""

    permission_classes = [IsProviderOrStaffOrAdmin]
    action_name: str = ""

    def post(self, request: Request, pk) -> Response:
        try:
            if self.action_name == "start":
                entry = start_queue_service(entry_id=pk, actor=request.user)
            elif self.action_name == "complete":
                entry = complete_queue_service(entry_id=pk, actor=request.user)
            elif self.action_name == "skip":
                entry = skip_queue_entry(entry_id=pk, actor=request.user)
            elif self.action_name == "recall":
                counter_label = str(request.data.get("counter_label", ""))
                entry = recall_queue_entry(
                    entry_id=pk, actor=request.user, counter_label=counter_label
                )
            elif self.action_name == "no_show":
                entry = mark_queue_no_show(entry_id=pk, actor=request.user)
            else:
                return Response(status=status.HTTP_400_BAD_REQUEST)
        except (QueueError, BookingError) as exc:
            return _queue_error_response(exc)

        return Response(QueueEntrySerializer(entry).data, status=status.HTTP_200_OK)


class StaffTodayAppointmentsView(APIView):
    """List today's scheduled appointments at a branch for front-desk check-in."""

    permission_classes = [IsProviderOrStaffOrAdmin]

    def get(self, request: Request, slug: str) -> Response:
        location = get_object_or_404(Location, slug=slug, is_active=True)
        tz = ZoneInfo(location.timezone)
        today = branch_local_today(location)
        day_start = datetime.combine(today, datetime.min.time(), tzinfo=tz).astimezone(
            timezone.utc
        )
        day_end = day_start + timedelta(days=1)

        appointments = (
            Appointment.objects.filter(
                location=location,
                start_at__gte=day_start,
                start_at__lt=day_end,
            )
            .select_related("location", "service", "provider", "customer")
            .order_by("start_at")
        )
        return Response(
            {"results": AppointmentSerializer(appointments, many=True).data},
            status=status.HTTP_200_OK,
        )
