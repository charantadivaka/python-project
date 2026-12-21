"""Tests for custom User model, RBAC permissions, and JWT auth endpoints."""
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import (
    IsAdmin,
    IsCustomer,
    IsProviderOrStaffOrAdmin,
    IsSelfOrAdmin,
    IsStaffOrAdmin,
)
from apps.accounts.serializers import RegisterSerializer
from apps.core.validators import validate_iana_timezone


def _fake_request(role: str | None, *, authenticated: bool = True, superuser: bool = False):
    user = SimpleNamespace(
        is_authenticated=authenticated,
        role=role,
        is_superuser=superuser,
    )
    return SimpleNamespace(user=user)


def test_validate_iana_timezone() -> None:
    """Valid IANA timezones pass and invalid names raise ValidationError."""
    assert validate_iana_timezone("America/New_York") == "America/New_York"
    assert validate_iana_timezone("UTC") == "UTC"
    with pytest.raises(ValidationError):
        validate_iana_timezone("Mars/Olympus_Mons")


def test_rbac_permission_classes() -> None:
    """Verify RBAC permission boundaries across all user roles."""
    anon = _fake_request(None, authenticated=False)
    customer = _fake_request(User.Role.CUSTOMER)
    provider = _fake_request(User.Role.PROVIDER)
    staff = _fake_request(User.Role.STAFF)
    admin = _fake_request(User.Role.ADMIN)
    view = MagicMock()

    assert not IsAdmin().has_permission(anon, view)
    assert not IsAdmin().has_permission(staff, view)
    assert IsAdmin().has_permission(admin, view)

    assert not IsStaffOrAdmin().has_permission(customer, view)
    assert not IsStaffOrAdmin().has_permission(provider, view)
    assert IsStaffOrAdmin().has_permission(staff, view)
    assert IsStaffOrAdmin().has_permission(admin, view)

    assert not IsProviderOrStaffOrAdmin().has_permission(customer, view)
    assert IsProviderOrStaffOrAdmin().has_permission(provider, view)
    assert IsProviderOrStaffOrAdmin().has_permission(staff, view)
    assert IsProviderOrStaffOrAdmin().has_permission(admin, view)

    assert IsCustomer().has_permission(customer, view)
    assert not IsCustomer().has_permission(staff, view)

    owner_obj = customer.user
    other_obj = staff.user
    assert IsSelfOrAdmin().has_object_permission(customer, view, owner_obj)
    assert not IsSelfOrAdmin().has_object_permission(customer, view, other_obj)
    assert IsSelfOrAdmin().has_object_permission(admin, view, owner_obj)


def test_register_serializer_ignores_role_escalation_attempts() -> None:
    """Role field is not writable on RegisterSerializer."""
    serializer = RegisterSerializer(
        data={
            "email": "alice@example.com",
            "full_name": "Alice",
            "password": "StrongPassword123!",
            "role": User.Role.ADMIN,
        }
    )
    assert "role" not in serializer.fields


@pytest.mark.django_db
def test_customer_registration_login_refresh_and_me_flow() -> None:
    """End-to-end register -> login -> refresh -> GET/PATCH /me/ flow."""
    client = APIClient()

    register_resp = client.post(
        reverse("auth-register"),
        {
            "email": "Customer@Example.com",
            "full_name": "Jane Doe",
            "phone_number": "+15551234567",
            "password": "StrongPassword123!",
            "timezone": "America/New_York",
        },
        format="json",
    )
    assert register_resp.status_code == status.HTTP_201_CREATED
    body = register_resp.json()
    assert body["user"]["email"] == "customer@example.com"
    assert body["user"]["role"] == User.Role.CUSTOMER
    assert "access" in body and "refresh" in body

    # Duplicate email (case-insensitive) is rejected
    dup_resp = client.post(
        reverse("auth-register"),
        {
            "email": "customer@example.com",
            "full_name": "Jane Duplicate",
            "password": "StrongPassword123!",
        },
        format="json",
    )
    assert dup_resp.status_code == status.HTTP_400_BAD_REQUEST

    # Login returns tokens and user profile
    login_resp = client.post(
        reverse("auth-token"),
        {"email": "CUSTOMER@example.com", "password": "StrongPassword123!"},
        format="json",
    )
    assert login_resp.status_code == status.HTTP_200_OK
    access_token = login_resp.json()["access"]
    refresh_token = login_resp.json()["refresh"]

    # Unauthenticated /me/ fails
    assert client.get(reverse("auth-me")).status_code == status.HTTP_401_UNAUTHORIZED

    # Authenticated /me/ returns and updates profile without allowing role change
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    me_resp = client.get(reverse("auth-me"))
    assert me_resp.status_code == status.HTTP_200_OK
    assert me_resp.json()["email"] == "customer@example.com"

    patch_resp = client.patch(
        reverse("auth-me"),
        {
            "full_name": "Jane Updated",
            "sms_notifications_enabled": False,
            "role": User.Role.ADMIN,
        },
        format="json",
    )
    assert patch_resp.status_code == status.HTTP_200_OK
    assert patch_resp.json()["full_name"] == "Jane Updated"
    assert patch_resp.json()["sms_notifications_enabled"] is False
    assert patch_resp.json()["role"] == User.Role.CUSTOMER

    # Token refresh returns a fresh access token
    refresh_resp = client.post(
        reverse("auth-token-refresh"),
        {"refresh": refresh_token},
        format="json",
    )
    assert refresh_resp.status_code == status.HTTP_200_OK
    assert "access" in refresh_resp.json()
