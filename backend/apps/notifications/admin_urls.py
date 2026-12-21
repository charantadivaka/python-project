"""Admin notification audit URLs."""
from django.urls import path

from apps.notifications.views import AdminNotificationListView

urlpatterns = [
    path(
        "notifications/",
        AdminNotificationListView.as_view(),
        name="admin-notification-list",
    ),
]
