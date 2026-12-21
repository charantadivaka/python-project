"""Admin provider URL routing."""
from rest_framework.routers import DefaultRouter

from apps.scheduling.views import AdminProviderViewSet

router = DefaultRouter()
router.register("providers", AdminProviderViewSet, basename="admin-provider")

urlpatterns = router.urls
