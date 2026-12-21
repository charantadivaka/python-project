"""Views for public provider directory and schedule management."""
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from rest_framework import generics, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import IsAdmin, IsProviderOrStaffOrAdmin
from apps.organizations.models import Location, Service
from apps.scheduling.models import AvailabilityRule, Provider, TimeOff
from apps.scheduling.serializers import (
    AvailabilityRuleSerializer,
    ProviderAdminSerializer,
    ProviderPublicSerializer,
    SlotQuerySerializer,
    TimeOffSerializer,
)
from apps.scheduling.slot_engine import compute_available_slots


class PublicLocationProviderListView(generics.ListAPIView):
    """List active providers at a branch, optionally filtered by service ID."""

    permission_classes = [AllowAny]
    serializer_class = ProviderPublicSerializer

    def get_queryset(self) -> QuerySet[Provider]:
        location = get_object_or_404(
            Location,
            slug=self.kwargs["slug"],
            is_active=True,
        )
        queryset = (
            Provider.objects.filter(location=location, is_active=True)
            .select_related("location")
            .prefetch_related("services")
        )
        service_id = self.request.query_params.get("service")
        if service_id:
            queryset = queryset.filter(services__id=service_id, services__is_active=True)
        return queryset.distinct()


class AdminProviderViewSet(viewsets.ModelViewSet):
    """Admin CRUD operations for provider profiles."""

    permission_classes = [IsAdmin]
    serializer_class = ProviderAdminSerializer

    def get_queryset(self) -> QuerySet[Provider]:
        queryset = Provider.objects.select_related("location", "user").prefetch_related(
            "services"
        )
        location_id = self.request.query_params.get("location")
        if location_id:
            queryset = queryset.filter(location_id=location_id)
        return queryset


class _BaseProviderScopedScheduleViewSet(viewsets.ModelViewSet):
    """Allow Admin/Staff to manage all schedules, and Providers only their own."""

    permission_classes = [IsProviderOrStaffOrAdmin]

    def _is_provider_only(self) -> bool:
        user = self.request.user
        return (
            user.role == User.Role.PROVIDER
            and not user.is_superuser
        )

    def _scope_queryset(self, queryset: QuerySet) -> QuerySet:
        if self._is_provider_only():
            return queryset.filter(provider__user=self.request.user)
        provider_id = self.request.query_params.get("provider")
        if provider_id:
            return queryset.filter(provider_id=provider_id)
        return queryset

    def perform_create(self, serializer) -> None:
        provider = serializer.validated_data["provider"]
        if self._is_provider_only() and provider.user_id != self.request.user.id:
            raise PermissionDenied("Providers can only manage their own schedule.")
        serializer.save()

    def perform_update(self, serializer) -> None:
        provider = serializer.validated_data.get(
            "provider", serializer.instance.provider
        )
        if self._is_provider_only() and provider.user_id != self.request.user.id:
            raise PermissionDenied("Providers can only manage their own schedule.")
        serializer.save()


class AvailabilityRuleViewSet(_BaseProviderScopedScheduleViewSet):
    """CRUD operations for provider weekly availability rules."""

    serializer_class = AvailabilityRuleSerializer

    def get_queryset(self) -> QuerySet[AvailabilityRule]:
        return self._scope_queryset(
            AvailabilityRule.objects.select_related("provider", "provider__location")
        )


class TimeOffViewSet(_BaseProviderScopedScheduleViewSet):
    """CRUD operations for provider time-off exceptions."""

    serializer_class = TimeOffSerializer

    def get_queryset(self) -> QuerySet[TimeOff]:
        return self._scope_queryset(
            TimeOff.objects.select_related("provider", "provider__location")
        )


class AvailableSlotsView(APIView):
    """Return available appointment slots for a branch, service, and local date."""

    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        query_serializer = SlotQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        location = get_object_or_404(
            Location,
            slug=params["location"],
            is_active=True,
        )
        service = get_object_or_404(
            Service,
            id=params["service"],
            location=location,
            is_active=True,
        )

        slots = compute_available_slots(
            location=location,
            service=service,
            target_date=params["date"],
            provider_id=params.get("provider"),
        )

        return Response(
            {
                "location": location.slug,
                "timezone": location.timezone,
                "service": str(service.id),
                "date": params["date"].isoformat(),
                "slots": [
                    {
                        "provider_id": slot.provider_id,
                        "provider_name": slot.provider_name,
                        "start_at": slot.start_at.isoformat().replace("+00:00", "Z"),
                        "end_at": slot.end_at.isoformat().replace("+00:00", "Z"),
                        "local_start": slot.local_start,
                        "local_end": slot.local_end,
                    }
                    for slot in slots
                ],
            },
            status=status.HTTP_200_OK,
        )
