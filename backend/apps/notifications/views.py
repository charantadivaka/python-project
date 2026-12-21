"""Views for customer and admin notification history."""
from django.db.models import QuerySet
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from apps.accounts.permissions import IsAdmin
from apps.notifications.models import NotificationLog
from apps.notifications.serializers import NotificationLogSerializer


class MyNotificationListView(generics.ListAPIView):
    """List recent notifications addressed to the authenticated user."""

    permission_classes = [IsAuthenticated]
    serializer_class = NotificationLogSerializer

    def get_queryset(self) -> QuerySet[NotificationLog]:
        return NotificationLog.objects.filter(recipient_user=self.request.user)


class AdminNotificationListView(generics.ListAPIView):
    """Admin audit log of all Email and SMS notifications with filters."""

    permission_classes = [IsAdmin]
    serializer_class = NotificationLogSerializer

    def get_queryset(self) -> QuerySet[NotificationLog]:
        queryset = NotificationLog.objects.all()
        channel = self.request.query_params.get("channel")
        event_type = self.request.query_params.get("event_type")
        log_status = self.request.query_params.get("status")

        if channel:
            queryset = queryset.filter(channel=channel)
        if event_type:
            queryset = queryset.filter(event_type=event_type)
        if log_status:
            queryset = queryset.filter(status=log_status)
        return queryset
