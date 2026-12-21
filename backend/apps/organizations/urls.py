"""Public location and service catalog URLs."""
from django.urls import path

from apps.organizations.views import (
    PublicLocationDetailView,
    PublicLocationListView,
    PublicLocationServiceListView,
)

urlpatterns = [
    path("", PublicLocationListView.as_view(), name="location-list"),
    path("<slug:slug>/", PublicLocationDetailView.as_view(), name="location-detail"),
    path(
        "<slug:slug>/services/",
        PublicLocationServiceListView.as_view(),
        name="location-services",
    ),
]
