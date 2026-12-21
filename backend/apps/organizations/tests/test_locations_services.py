"""Tests for branch locations and service catalog."""
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import IsAdmin
from apps.organizations.models import Location, Service
from apps.organizations.serializers import LocationSerializer, ServiceSerializer
from apps.organizations.views import (
    AdminLocationViewSet,
    AdminServiceViewSet,
    PublicLocationListView,
)


def test_service_total_slot_minutes_property() -> None:
    """Total slot duration includes buffer before, service duration, and buffer after."""
    location = Location(name="Downtown", slug="downtown", timezone="America/New_York")
    service = Service(
        location=location,
        name="Consultation",
        duration_minutes=30,
        buffer_before_minutes=5,
        buffer_after_minutes=10,
    )
    assert service.total_slot_minutes == 45


def test_location_serializer_validates_iana_timezone() -> None:
    """LocationSerializer timezone validator accepts valid IANA names and rejects invalid ones."""
    serializer = LocationSerializer()
    assert serializer.validate_timezone("Europe/London") == "Europe/London"
    with pytest.raises(ValidationError):
        serializer.validate_timezone("Invalid/Zone")


def test_service_model_and_prefix_validation() -> None:
    """Service validates duration/price bounds and normalizes queue_prefix."""
    assert ServiceSerializer().validate_queue_prefix(" b1 ") == "B1"

    bad_service = Service(
        name="Quick",
        duration_minutes=2,
        price=Decimal("-5.00"),
    )
    with pytest.raises(ValidationError) as exc_info:
        bad_service.clean_fields(exclude=["location"])
    assert "duration_minutes" in exc_info.value.message_dict
    assert "price" in exc_info.value.message_dict


def test_view_permission_classes() -> None:
    """Public location views allow AllowAny while admin viewsets require IsAdmin."""
    assert PublicLocationListView.permission_classes == [AllowAny]
    assert AdminLocationViewSet.permission_classes == [IsAdmin]
    assert AdminServiceViewSet.permission_classes == [IsAdmin]


@pytest.mark.django_db
def test_public_and_admin_location_service_apis() -> None:
    """Public endpoints show only active records; admin CRUD requires ADMIN role."""
    admin_user = User.objects.create_user(
        email="admin@example.com",
        password="StrongPassword123!",
        full_name="Org Admin",
        role=User.Role.ADMIN,
    )
    customer_user = User.objects.create_user(
        email="cust@example.com",
        password="StrongPassword123!",
        full_name="Customer One",
        role=User.Role.CUSTOMER,
    )

    active_loc = Location.objects.create(
        name="Downtown Branch",
        slug="downtown",
        timezone="America/New_York",
        is_active=True,
    )
    Location.objects.create(
        name="Closed Branch",
        slug="closed",
        timezone="UTC",
        is_active=False,
    )
    Service.objects.create(
        location=active_loc,
        name="General Consult",
        duration_minutes=30,
        price=Decimal("25.00"),
        is_active=True,
    )
    Service.objects.create(
        location=active_loc,
        name="Hidden Service",
        duration_minutes=15,
        is_active=False,
    )

    client = APIClient()

    # Public location list returns only active branches
    loc_resp = client.get(reverse("location-list"))
    assert loc_resp.status_code == status.HTTP_200_OK
    results = loc_resp.json()["results"]
    assert len(results) == 1
    assert results[0]["slug"] == "downtown"

    # Public service list returns only active services for the branch
    svc_resp = client.get(reverse("location-services", kwargs={"slug": "downtown"}))
    assert svc_resp.status_code == status.HTTP_200_OK
    svc_results = svc_resp.json()["results"]
    assert len(svc_results) == 1
    assert svc_results[0]["name"] == "General Consult"

    # Customer cannot create a branch via admin API
    client.force_authenticate(user=customer_user)
    forbidden_resp = client.post(
        reverse("admin-location-list"),
        {"name": "Uptown", "slug": "uptown", "timezone": "UTC"},
        format="json",
    )
    assert forbidden_resp.status_code == status.HTTP_403_FORBIDDEN

    # Admin can create a branch and service
    client.force_authenticate(user=admin_user)
    create_loc = client.post(
        reverse("admin-location-list"),
        {"name": "Uptown", "slug": "uptown", "timezone": "America/Chicago"},
        format="json",
    )
    assert create_loc.status_code == status.HTTP_201_CREATED
    uptown_id = create_loc.json()["id"]

    create_svc = client.post(
        reverse("admin-service-list"),
        {
            "location": uptown_id,
            "name": "Express Checkup",
            "duration_minutes": 15,
            "buffer_after_minutes": 5,
            "queue_prefix": "b",
            "price": "15.00",
        },
        format="json",
    )
    assert create_svc.status_code == status.HTTP_201_CREATED
    assert create_svc.json()["queue_prefix"] == "B"
    assert create_svc.json()["total_slot_minutes"] == 20
