"""Scheduling API URL routing."""
from rest_framework.routers import DefaultRouter

from apps.scheduling.views import AvailabilityRuleViewSet, TimeOffViewSet

router = DefaultRouter()
router.register("availability-rules", AvailabilityRuleViewSet, basename="availability-rule")
router.register("time-off", TimeOffViewSet, basename="time-off")

urlpatterns = router.urls
