"""Admin management URLs for locations and services."""
from rest_framework.routers import DefaultRouter

from apps.organizations.views import AdminLocationViewSet, AdminServiceViewSet

router = DefaultRouter()
router.register("locations", AdminLocationViewSet, basename="admin-location")
router.register("services", AdminServiceViewSet, basename="admin-service")

urlpatterns = router.urls
