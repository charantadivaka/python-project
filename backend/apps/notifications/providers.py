"""Pluggable Email (Django/SES) and SMS (Console/SNS/Twilio) delivery adapters."""
import logging
import uuid
from dataclasses import dataclass

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeliveryResult:
    """Result returned by an Email or SMS provider adapter."""

    provider_message_id: str


def deliver_email(*, to_email: str, subject: str, body: str) -> DeliveryResult:
    """Send an email via Amazon SES API (when EMAIL_PROVIDER=ses) or Django email backend."""
    email_provider = getattr(settings, "EMAIL_PROVIDER", "django").lower()
    from_email = settings.DEFAULT_FROM_EMAIL

    if email_provider == "ses":
        import boto3

        client = boto3.client("ses", region_name=settings.AWS_SES_REGION_NAME)
        resp = client.send_email(
            Source=from_email,
            Destination={"ToAddresses": [to_email]},
            Message={
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {"Text": {"Data": body, "Charset": "UTF-8"}},
            },
        )
        return DeliveryResult(provider_message_id=resp.get("MessageId", ""))

    send_mail(
        subject=subject,
        message=body,
        from_email=from_email,
        recipient_list=[to_email],
        fail_silently=False,
    )
    return DeliveryResult(provider_message_id=f"django-{uuid.uuid4().hex[:12]}")


def deliver_sms(*, to_phone: str, body: str) -> DeliveryResult:
    """Send an SMS via configured provider (console | sns | twilio)."""
    provider = getattr(settings, "SMS_PROVIDER", "console").lower()

    if provider == "console":
        msg_id = f"console-sms-{uuid.uuid4().hex[:12]}"
        logger.info("SMS [console] to=%s id=%s body=%s", to_phone, msg_id, body)
        return DeliveryResult(provider_message_id=msg_id)

    if provider == "sns":
        import boto3

        client = boto3.client("sns", region_name=settings.AWS_SNS_REGION_NAME)
        resp = client.publish(PhoneNumber=to_phone, Message=body)
        return DeliveryResult(provider_message_id=resp.get("MessageId", ""))

    if provider == "twilio":
        from twilio.rest import Client

        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        message = client.messages.create(
            to=to_phone,
            from_=settings.TWILIO_FROM_NUMBER,
            body=body,
        )
        return DeliveryResult(provider_message_id=str(message.sid))

    raise ValueError(f"Unsupported SMS_PROVIDER: '{provider}'.")
