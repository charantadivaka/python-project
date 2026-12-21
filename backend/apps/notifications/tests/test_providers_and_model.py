"""Tests for NotificationLog model and Email/SMS provider adapters."""
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from django.contrib import admin
from django.db import IntegrityError, transaction
from django.test import override_settings

from apps.notifications.models import NotificationLog
from apps.notifications.providers import deliver_email, deliver_sms


def test_deliver_email_django_and_ses_adapters() -> None:
    """Email delivery supports Django backend (console/SMTP) and Amazon SES API."""
    with patch("apps.notifications.providers.send_mail") as mock_send_mail:
        res = deliver_email(
            to_email="user@example.com",
            subject="Confirmed",
            body="Your visit is confirmed.",
        )
        assert res.provider_message_id.startswith("django-")
        mock_send_mail.assert_called_once()

    mock_ses = MagicMock()
    mock_ses.send_email.return_value = {"MessageId": "ses-msg-123"}
    mock_boto3 = SimpleNamespace(client=MagicMock(return_value=mock_ses))

    with (
        override_settings(EMAIL_PROVIDER="ses"),
        patch.dict(sys.modules, {"boto3": mock_boto3}),
    ):
        res = deliver_email(
            to_email="user@example.com",
            subject="Confirmed",
            body="SES body",
        )
        assert res.provider_message_id == "ses-msg-123"
        mock_boto3.client.assert_called_once_with("ses", region_name="us-east-1")
        mock_ses.send_email.assert_called_once()


def test_deliver_sms_console_sns_twilio_and_invalid() -> None:
    """SMS delivery routes console, AWS SNS, Twilio, and rejects invalid provider."""
    with override_settings(SMS_PROVIDER="console"):
        res = deliver_sms(to_phone="+15551234567", body="Hello")
        assert res.provider_message_id.startswith("console-sms-")

    mock_sns = MagicMock()
    mock_sns.publish.return_value = {"MessageId": "sns-999"}
    mock_boto3 = SimpleNamespace(client=MagicMock(return_value=mock_sns))
    with (
        override_settings(SMS_PROVIDER="sns"),
        patch.dict(sys.modules, {"boto3": mock_boto3}),
    ):
        res = deliver_sms(to_phone="+15551234567", body="SNS alert")
        assert res.provider_message_id == "sns-999"
        mock_sns.publish.assert_called_once_with(
            PhoneNumber="+15551234567", Message="SNS alert"
        )

    mock_twilio_client = MagicMock()
    mock_twilio_client.messages.create.return_value = SimpleNamespace(sid="SM12345")
    mock_twilio_rest = SimpleNamespace(Client=MagicMock(return_value=mock_twilio_client))
    mock_twilio_pkg = SimpleNamespace(rest=mock_twilio_rest)
    with (
        override_settings(
            SMS_PROVIDER="twilio",
            TWILIO_ACCOUNT_SID="AC1",
            TWILIO_AUTH_TOKEN="tok",
            TWILIO_FROM_NUMBER="+15550000000",
        ),
        patch.dict(
            sys.modules,
            {"twilio": mock_twilio_pkg, "twilio.rest": mock_twilio_rest},
        ),
    ):
        res = deliver_sms(to_phone="+15551234567", body="Twilio alert")
        assert res.provider_message_id == "SM12345"
        mock_twilio_client.messages.create.assert_called_once()

    with override_settings(SMS_PROVIDER="unknown"), pytest.raises(ValueError):
        deliver_sms(to_phone="+15551234567", body="Fail")


def test_notification_log_admin_and_idempotency_uniqueness() -> None:
    """NotificationLog is registered in Admin and enforces unique idempotency_key."""
    admin.autodiscover()
    assert NotificationLog in admin.site._registry
    field = NotificationLog._meta.get_field("idempotency_key")
    assert field.unique is True


@pytest.mark.django_db
def test_notification_log_rejects_duplicate_idempotency_key() -> None:
    """DB enforces uniqueness of idempotency_key."""
    NotificationLog.objects.create(
        channel=NotificationLog.Channel.EMAIL,
        event_type=NotificationLog.EventType.BOOKING_CONFIRMED,
        recipient_address="a@example.com",
        body="Confirmed",
        idempotency_key="appt-1:BOOKING_CONFIRMED:EMAIL",
    )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            NotificationLog.objects.create(
                channel=NotificationLog.Channel.EMAIL,
                event_type=NotificationLog.EventType.BOOKING_CONFIRMED,
                recipient_address="a@example.com",
                body="Confirmed duplicate",
                idempotency_key="appt-1:BOOKING_CONFIRMED:EMAIL",
            )
