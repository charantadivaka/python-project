"""Admin analytics URL routing."""
from django.urls import path

from apps.analytics.views import (
    AnalyticsBreakdownView,
    AnalyticsExportView,
    AnalyticsOverviewView,
    AnalyticsPeakHoursView,
    AnalyticsTrendsView,
)

urlpatterns = [
    path("analytics/overview/", AnalyticsOverviewView.as_view(), name="analytics-overview"),
    path("analytics/trends/", AnalyticsTrendsView.as_view(), name="analytics-trends"),
    path("analytics/peak-hours/", AnalyticsPeakHoursView.as_view(), name="analytics-peak-hours"),
    path("analytics/breakdown/", AnalyticsBreakdownView.as_view(), name="analytics-breakdown"),
    path("analytics/export/", AnalyticsExportView.as_view(), name="analytics-export"),
]
