"""Root URL configuration."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from apps.scheduling.views import AvailableSlotsView, PublicLocationProviderListView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/slots/", AvailableSlotsView.as_view(), name="available-slots"),
    path("api/v1/appointments/", include("apps.appointments.urls")),
    path("api/v1/queues/", include("apps.queues.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/staff/", include("apps.queues.staff_urls")),
    path(
        "api/v1/locations/<slug:slug>/providers/",
        PublicLocationProviderListView.as_view(),
        name="location-providers",
    ),
    path("api/v1/locations/", include("apps.organizations.urls")),
    path("api/v1/scheduling/", include("apps.scheduling.urls")),
    path("api/v1/admin/", include("apps.organizations.admin_urls")),
    path("api/v1/admin/", include("apps.scheduling.admin_urls")),
    path("api/v1/admin/", include("apps.notifications.admin_urls")),
    path("api/v1/admin/", include("apps.analytics.urls")),
    path("api/v1/admin/", include("apps.core.admin_urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
