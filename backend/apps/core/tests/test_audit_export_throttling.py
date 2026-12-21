"""Tests for analytics CSV export, AuditLog model/API, and scoped rate limiting."""
from datetime import date, datetime, time, timedelta, timezone
from unittest.mock import patch

import pytest
from django.conf import settings
from django.contrib import admin
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import IsAdmin
from apps.accounts.views import LoginView, RegisterView
from apps.analytics.services import build_analytics_csv
from apps.analytics.views import AnalyticsExportView
from apps.appointments.services import cancel_appointment
from apps.appointments.views import HoldSlotView
from apps.core.models import AuditLog
from apps.core.views import AdminAuditLogListView
from apps.organizations.models import Location, Service
from apps.queues.views import JoinWalkInQueueView
from apps.scheduling.models import AvailabilityRule, Provider


def test_build_analytics_csv_formats_all_sections() -> None:
    """build_analytics_csv outputs Overview, Daily Trends, and Service Breakdown CSV."""
    overview = {
        "start_date": "2026-12-22",
        "end_date": "2026-12-22",
        "location": "downtown",
        "total_appointments": 5,
        "completed_appointments": 4,
        "cancelled_appointments": 1,
        "no_show_appointments": 0,
        "cancellation_rate_percent": 20.0,
        "no_show_rate_percent": 0.0,
        "utilization_percent": 75.0,
        "total_queue_entries": 2,
        "walkin_queue_entries": 1,
        "scheduled_queue_entries": 1,
        "avg_wait_minutes": 8.5,
        "avg_service_minutes": 22.0,
    }
    trends = {
        "series": [
            {
                "date": "2026-12-22",
                "bookings": 5,
                "completed": 4,
                "cancelled": 1,
                "no_show": 0,
                "walkins": 1,
            }
        ]
    }
    breakdown = {
        "by_service": [
            {
                "service_name": "Consult",
                "location_name": "Downtown",
                "bookings": 5,
                "completed": 4,
                "estimated_revenue": "200.00",
            }
        ]
    }

    with (
        patch("apps.analytics.services.get_overview_kpis", return_value=overview),
        patch("apps.analytics.services.get_daily_trends", return_value=trends),
        patch(
            "apps.analytics.services.get_service_and_provider_breakdown",
            return_value=breakdown,
        ),
    ):
        csv_text = build_analytics_csv(
            start_date=date(2026, 12, 22),
            end_date=date(2026, 12, 22),
            location_slug="downtown",
        )

    assert "Overview,total_appointments,5" in csv_text
    assert "2026-12-22,5,4,1,0,1" in csv_text
    assert "Consult,Downtown,5,4,200.00" in csv_text


def test_audit_admin_export_permissions_and_scoped_throttles() -> None:
    """Verify Admin permissions on audit/export and ScopedRateThrottle settings."""
    admin.autodiscover()
    assert AuditLog in admin.site._registry
    assert AdminAuditLogListView.permission_classes == [IsAdmin]
    assert AnalyticsExportView.permission_classes == [IsAdmin]

    assert "rest_framework.throttling.ScopedRateThrottle" in (
        settings.REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"]
    )
    rates = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
    assert "auth_burst" in rates
    assert "booking_hold" in rates
    assert "queue_join" in rates
    assert RegisterView.throttle_scope == "auth_burst"
    assert LoginView.throttle_scope == "auth_burst"
    assert HoldSlotView.throttle_scope == "booking_hold"
    assert JoinWalkInQueueView.throttle_scope == "queue_join"


@pytest.mark.django_db
def test_audit_log_recorded_and_csv_export_archives() -> None:
    """Cancelling appointment records AuditLog; export endpoint returns CSV and archives."""
    admin_user = User.objects.create_user(
        email="admin@example.com",
        password="StrongPassword123!",
        full_name="Admin",
        role=User.Role.ADMIN,
    )
    customer = User.objects.create_user(
        email="cust@example.com", password="StrongPassword123!", full_name="Cust"
    )
    prov_user = User.objects.create_user(
        email="doc@example.com",
        password="StrongPassword123!",
        full_name="Dr. Maya",
        role=User.Role.PROVIDER,
    )
    loc = Location.objects.create(name="Downtown", slug="downtown", timezone="UTC")
    svc = Service.objects.create(location=loc, name="Consult", duration_minutes=30)
    prov = Provider.objects.create(user=prov_user, location=loc, display_name="Dr. Maya")
    prov.services.add(svc)

    future = datetime.now(timezone.utc) + timedelta(days=3)
    AvailabilityRule.objects.create(
        provider=prov,
        day_of_week=future.weekday(),
        start_time=time(9, 0),
        end_time=time(17, 0),
    )

    from apps.appointments.models import Appointment

    appt = Appointment.objects.create(
        customer=customer,
        provider=prov,
        service=svc,
        location=loc,
        start_at=future,
        end_at=future + timedelta(minutes=30),
    )
    cancel_appointment(appointment_id=appt.id, actor=customer, reason="Plans changed")

    assert AuditLog.objects.filter(
        action="APPOINTMENT_CANCELLED", entity_id=str(appt.id)
    ).exists()

    client = APIClient()
    client.force_authenticate(user=customer)
    assert (
        client.get(reverse("admin-audit-log-list")).status_code
        == status.HTTP_403_FORBIDDEN
    )

    client.force_authenticate(user=admin_user)
    audit_resp = client.get(
        reverse("admin-audit-log-list"), {"action": "APPOINTMENT_CANCELLED"}
    )
    assert audit_resp.status_code == status.HTTP_200_OK
    assert len(audit_resp.json()["results"]) == 1

    with patch("apps.analytics.views.default_storage.save") as mock_save:
        export_resp = client.get(
            reverse("analytics-export"),
            {"location": "downtown", "archive": "true"},
        )
    assert export_resp.status_code == status.HTTP_200_OK
    assert "text/csv" in export_resp["Content-Type"]
    mock_save.assert_called_once()
