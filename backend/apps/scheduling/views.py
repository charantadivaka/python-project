"""Views for public provider directory and schedule management."""
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from rest_framework import generics, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny

from apps.accounts.models import User
from apps.accounts.permissions import IsAdmin, IsProviderOrStaffOrAdmin
from apps.organizations.models import Location
from apps.scheduling.models import AvailabilityRule, Provider, TimeOff
from apps.scheduling.serializers import (
    AvailabilityRuleSerializer,
    ProviderAdminSerializer,
    ProviderPublicSerializer,
    TimeOffSerializer,
)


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
