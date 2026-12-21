"""Query parameter validation serializers for admin analytics endpoints."""
from datetime import date, datetime, timedelta, timezone

from rest_framework import serializers


class AnalyticsFilterSerializer(serializers.Serializer):
    """Validate optional date range and branch slug filters for analytics."""

    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    location = serializers.SlugField(required=False, allow_blank=True, default="")

    def validate(self, attrs: dict) -> dict:
        today = datetime.now(timezone.utc).date()
        end_date: date = attrs.get("end_date") or today
        start_date: date = attrs.get("start_date") or (end_date - timedelta(days=29))

        if start_date > end_date:
            raise serializers.ValidationError(
                {"start_date": "start_date must be on or before end_date."}
            )
        if (end_date - start_date).days > 365:
            raise serializers.ValidationError(
                {"end_date": "Date range cannot exceed 365 days."}
            )

        attrs["start_date"] = start_date
        attrs["end_date"] = end_date
        attrs["location"] = attrs.get("location", "").strip()
        return attrs
