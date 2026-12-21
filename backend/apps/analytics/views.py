"""Admin analytics REST API views."""
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.analytics.serializers import AnalyticsFilterSerializer
from apps.analytics.services import (
    get_daily_trends,
    get_overview_kpis,
    get_peak_hours,
    get_service_and_provider_breakdown,
)


def _parse_filters(request: Request) -> dict:
    serializer = AnalyticsFilterSerializer(data=request.query_params)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class AnalyticsOverviewView(APIView):
    """Return overview KPIs across appointments, utilization, and wait times."""

    permission_classes = [IsAdmin]

    def get(self, request: Request) -> Response:
        params = _parse_filters(request)
        return Response(
            get_overview_kpis(
                start_date=params["start_date"],
                end_date=params["end_date"],
                location_slug=params["location"],
            ),
            status=status.HTTP_200_OK,
        )


class AnalyticsTrendsView(APIView):
    """Return daily booking and walk-in time-series counts."""

    permission_classes = [IsAdmin]

    def get(self, request: Request) -> Response:
        params = _parse_filters(request)
        return Response(
            get_daily_trends(
                start_date=params["start_date"],
                end_date=params["end_date"],
                location_slug=params["location"],
            ),
            status=status.HTTP_200_OK,
        )


class AnalyticsPeakHoursView(APIView):
    """Return hourly demand counts (00:00-23:00) in branch local time."""

    permission_classes = [IsAdmin]

    def get(self, request: Request) -> Response:
        params = _parse_filters(request)
        return Response(
            get_peak_hours(
                start_date=params["start_date"],
                end_date=params["end_date"],
                location_slug=params["location"],
            ),
            status=status.HTTP_200_OK,
        )


class AnalyticsBreakdownView(APIView):
    """Return per-service and per-provider analytics breakdowns."""

    permission_classes = [IsAdmin]

    def get(self, request: Request) -> Response:
        params = _parse_filters(request)
        return Response(
            get_service_and_provider_breakdown(
                start_date=params["start_date"],
                end_date=params["end_date"],
                location_slug=params["location"],
            ),
            status=status.HTTP_200_OK,
        )
