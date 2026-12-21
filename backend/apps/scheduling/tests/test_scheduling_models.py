"""Tests for provider profiles, availability rules, and time-off endpoints."""
from datetime import datetime, time, timezone

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import IsAdmin, IsProviderOrStaffOrAdmin
from apps.organizations.models import Location, Service
from apps.scheduling.models import AvailabilityRule, Provider, TimeOff
from apps.scheduling.views import (
    AdminProviderViewSet,
    AvailabilityRuleViewSet,
    PublicLocationProviderListView,
    TimeOffViewSet,
)


def test_availability_rule_clean_rejects_invalid_window() -> None:
    """AvailabilityRule.clean raises ValidationError when start_time >= end_time."""
    rule = AvailabilityRule(
        day_of_week=AvailabilityRule.DayOfWeek.MONDAY,
        start_time=time(17, 0),
        end_time=time(9, 0),
    )
    with pytest.raises(ValidationError):
        rule.clean()


def test_timeoff_clean_rejects_invalid_window() -> None:
    """TimeOff.clean raises ValidationError when start_at >= end_at."""
    block = TimeOff(
        start_at=datetime(2026, 12, 24, 14, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc),
    )
    with pytest.raises(ValidationError):
        block.clean()


def test_scheduling_view_permissions() -> None:
    """Verify permission classes on scheduling public and management views."""
    assert PublicLocationProviderListView.permission_classes == [AllowAny]
    assert AdminProviderViewSet.permission_classes == [IsAdmin]
    assert AvailabilityRuleViewSet.permission_classes == [IsProviderOrStaffOrAdmin]
    assert TimeOffViewSet.permission_classes == [IsProviderOrStaffOrAdmin]


@pytest.mark.django_db
def test_provider_branch_service_validation_and_scoped_schedule_apis() -> None:
    """Verify cross-branch service rejection, overlap protection, and provider scoping."""
    admin_user = User.objects.create_user(
        email="admin@example.com",
        password="StrongPassword123!",
        full_name="Admin",
        role=User.Role.ADMIN,
    )
    prov1_user = User.objects.create_user(
        email="dr.one@example.com",
        password="StrongPassword123!",
        full_name="Dr One",
        role=User.Role.PROVIDER,
    )
    prov2_user = User.objects.create_user(
        email="dr.two@example.com",
        password="StrongPassword123!",
        full_name="Dr Two",
        role=User.Role.PROVIDER,
    )

    downtown = Location.objects.create(
        name="Downtown", slug="downtown", timezone="America/New_York"
    )
    uptown = Location.objects.create(
        name="Uptown", slug="uptown", timezone="America/New_York"
    )
    svc_downtown = Service.objects.create(
        location=downtown, name="Consult", duration_minutes=30
    )
    svc_uptown = Service.objects.create(
        location=uptown, name="Lab Work", duration_minutes=15
    )

    client = APIClient()
    client.force_authenticate(user=admin_user)

    # Reject assigning Uptown service to a Downtown provider
    bad_prov = client.post(
        reverse("admin-provider-list"),
        {
            "user": str(prov1_user.id),
            "location": str(downtown.id),
            "services": [str(svc_uptown.id)],
            "display_name": "Dr. One",
        },
        format="json",
    )
    assert bad_prov.status_code == status.HTTP_400_BAD_REQUEST

    # Valid provider creation
    good_prov = client.post(
        reverse("admin-provider-list"),
        {
            "user": str(prov1_user.id),
            "location": str(downtown.id),
            "services": [str(svc_downtown.id)],
            "display_name": "Dr. One",
        },
        format="json",
    )
    assert good_prov.status_code == status.HTTP_201_CREATED
    prov1_id = good_prov.json()["id"]

    prov2 = Provider.objects.create(
        user=prov2_user,
        location=downtown,
        display_name="Dr. Two",
        is_active=True,
    )

    # Public directory filters by ?service=<id>
    pub_resp = client.get(
        reverse("location-providers", kwargs={"slug": "downtown"}),
        {"service": str(svc_downtown.id)},
    )
    assert pub_resp.status_code == status.HTTP_200_OK
    assert len(pub_resp.json()["results"]) == 1
    assert pub_resp.json()["results"][0]["id"] == prov1_id

    # Provider 1 can create own rule, cannot overlap, and cannot modify Provider 2
    client.force_authenticate(user=prov1_user)
    rule_ok = client.post(
        reverse("availability-rule-list"),
        {
            "provider": prov1_id,
            "day_of_week": AvailabilityRule.DayOfWeek.MONDAY,
            "start_time": "09:00:00",
            "end_time": "12:00:00",
        },
        format="json",
    )
    assert rule_ok.status_code == status.HTTP_201_CREATED

    rule_overlap = client.post(
        reverse("availability-rule-list"),
        {
            "provider": prov1_id,
            "day_of_week": AvailabilityRule.DayOfWeek.MONDAY,
            "start_time": "11:00:00",
            "end_time": "14:00:00",
        },
        format="json",
    )
    assert rule_overlap.status_code == status.HTTP_400_BAD_REQUEST

    rule_other = client.post(
        reverse("availability-rule-list"),
        {
            "provider": str(prov2.id),
            "day_of_week": AvailabilityRule.DayOfWeek.TUESDAY,
            "start_time": "09:00:00",
            "end_time": "12:00:00",
        },
        format="json",
    )
    assert rule_other.status_code == status.HTTP_403_FORBIDDEN
