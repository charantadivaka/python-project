"""Public catalog and admin management views for locations and services."""
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from rest_framework import generics, viewsets
from rest_framework.permissions import AllowAny

from apps.accounts.permissions import IsAdmin
from apps.core.audit import record_audit_event
from apps.organizations.models import Location, Service
from apps.organizations.serializers import LocationSerializer, ServiceSerializer


class PublicLocationListView(generics.ListAPIView):
    """List all active branch locations."""

    permission_classes = [AllowAny]
    serializer_class = LocationSerializer
    queryset = Location.objects.filter(is_active=True)


class PublicLocationDetailView(generics.RetrieveAPIView):
    """Retrieve a single active branch location by slug."""

    permission_classes = [AllowAny]
    serializer_class = LocationSerializer
    lookup_field = "slug"
    queryset = Location.objects.filter(is_active=True)


class PublicLocationServiceListView(generics.ListAPIView):
    """List active services offered at the specified active branch."""

    permission_classes = [AllowAny]
    serializer_class = ServiceSerializer

    def get_queryset(self) -> QuerySet[Service]:
        location = get_object_or_404(
            Location,
            slug=self.kwargs["slug"],
            is_active=True,
        )
        return Service.objects.filter(
            location=location,
            is_active=True,
        ).select_related("location")


class _AuditedAdminModelViewSet(viewsets.ModelViewSet):
    """Record AuditLog events on admin create/update/delete mutations."""

    audit_entity_type: str = ""

    def perform_create(self, serializer) -> None:
        instance = serializer.save()
        record_audit_event(
            actor=self.request.user,
            action=f"ADMIN_{self.audit_entity_type.upper()}_CREATED",
            entity_type=self.audit_entity_type,
            entity_id=instance.id,
        )

    def perform_update(self, serializer) -> None:
        instance = serializer.save()
        record_audit_event(
            actor=self.request.user,
            action=f"ADMIN_{self.audit_entity_type.upper()}_UPDATED",
            entity_type=self.audit_entity_type,
            entity_id=instance.id,
        )

    def perform_destroy(self, instance) -> None:
        entity_id = instance.id
        instance.delete()
        record_audit_event(
            actor=self.request.user,
            action=f"ADMIN_{self.audit_entity_type.upper()}_DELETED",
            entity_type=self.audit_entity_type,
            entity_id=entity_id,
        )


class AdminLocationViewSet(_AuditedAdminModelViewSet):
    """Admin CRUD operations for branch locations."""

    permission_classes = [IsAdmin]
    serializer_class = LocationSerializer
    queryset = Location.objects.all()
    audit_entity_type = "Location"


class AdminServiceViewSet(_AuditedAdminModelViewSet):
    """Admin CRUD operations for branch services."""

    permission_classes = [IsAdmin]
    serializer_class = ServiceSerializer
    audit_entity_type = "Service"

    def get_queryset(self) -> QuerySet[Service]:
        queryset = Service.objects.select_related("location").all()
        location_id = self.request.query_params.get("location")
        if location_id:
            queryset = queryset.filter(location_id=location_id)
        return queryset
