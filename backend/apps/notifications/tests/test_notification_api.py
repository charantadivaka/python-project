"""Tests for customer and admin notification history APIs."""
import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import IsAdmin
from apps.notifications.models import NotificationLog
from apps.notifications.views import AdminNotificationListView, MyNotificationListView


def test_notification_audit_view_permissions() -> None:
    """Customer notification view requires auth; admin audit view requires IsAdmin."""
    assert MyNotificationListView.permission_classes == [IsAuthenticated]
    assert AdminNotificationListView.permission_classes == [IsAdmin]


@pytest.mark.django_db
def test_my_and_admin_notification_list_filtering() -> None:
    """Customers see only their own logs; admins can view and filter all logs."""
    admin_user = User.objects.create_user(
        email="admin@example.com",
        password="StrongPassword123!",
        full_name="Admin",
        role=User.Role.ADMIN,
    )
    user_a = User.objects.create_user(
        email="a@example.com", password="StrongPassword123!", full_name="Alice"
    )
    user_b = User.objects.create_user(
        email="b@example.com", password="StrongPassword123!", full_name="Bob"
    )

    NotificationLog.objects.create(
        recipient_user=user_a,
        channel=NotificationLog.Channel.EMAIL,
        event_type=NotificationLog.EventType.BOOKING_CONFIRMED,
        recipient_address="a@example.com",
        subject="Confirmed",
        body="Confirmed A",
        idempotency_key="k-1",
        status=NotificationLog.Status.SENT,
    )
    NotificationLog.objects.create(
        recipient_user=user_b,
        channel=NotificationLog.Channel.SMS,
        event_type=NotificationLog.EventType.QUEUE_CALLED,
        recipient_address="+15550000002",
        body="Called B",
        idempotency_key="k-2",
        status=NotificationLog.Status.FAILED,
    )

    client = APIClient()
    client.force_authenticate(user=user_a)

    my_resp = client.get(reverse("notification-my-list"))
    assert my_resp.status_code == status.HTTP_200_OK
    assert len(my_resp.json()["results"]) == 1
    assert my_resp.json()["results"][0]["recipient_address"] == "a@example.com"

    # Customer blocked from admin log endpoint
    assert (
        client.get(reverse("admin-notification-list")).status_code
        == status.HTTP_403_FORBIDDEN
    )

    # Admin can filter by channel & status
    client.force_authenticate(user=admin_user)
    admin_resp = client.get(
        reverse("admin-notification-list"),
        {"channel": NotificationLog.Channel.SMS, "status": NotificationLog.Status.FAILED},
    )
    assert admin_resp.status_code == status.HTTP_200_OK
    assert len(admin_resp.json()["results"]) == 1
    assert admin_resp.json()["results"][0]["event_type"] == NotificationLog.EventType.QUEUE_CALLED
