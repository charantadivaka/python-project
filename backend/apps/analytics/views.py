"""Admin analytics REST API views."""
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import HttpResponse
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.analytics.serializers import AnalyticsFilterSerializer
from apps.analytics.services import (
    build_analytics_csv,
    get_daily_trends,
    get_overview_kpis,
    get_peak_hours,
    get_service_and_provider_breakdown,
)
from apps.core.audit import record_audit_event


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


class AnalyticsExportView(APIView):
    """Export analytics report as CSV (optionally archiving to default/S3 storage)."""

    permission_classes = [IsAdmin]

    def get(self, request: Request) -> HttpResponse:
        params = _parse_filters(request)
        location_slug = params["location"]
        start_str = params["start_date"].isoformat()
        end_str = params["end_date"].isoformat()

        csv_body = build_analytics_csv(
            start_date=params["start_date"],
            end_date=params["end_date"],
            location_slug=location_slug,
        )
        filename = f"analytics_{location_slug or 'all'}_{start_str}_{end_str}.csv"

        if request.query_params.get("archive", "").lower() == "true":
            default_storage.save(
                f"exports/analytics/{filename}",
                ContentFile(csv_body.encode("utf-8")),
            )

        record_audit_event(
            actor=request.user,
            action="ANALYTICS_EXPORTED",
            entity_type="AnalyticsReport",
            entity_id=filename,
            metadata={"location": location_slug or "all", "start": start_str, "end": end_str},
        )

        response = HttpResponse(csv_body, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
