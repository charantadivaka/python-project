"""Customer notification history URLs."""
from django.urls import path

from apps.notifications.views import MyNotificationListView

urlpatterns = [
    path("my/", MyNotificationListView.as_view(), name="notification-my-list"),
]
