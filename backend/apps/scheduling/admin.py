"""Django Admin registration for providers, availability rules, and time-off."""
from django.contrib import admin

from apps.scheduling.models import AvailabilityRule, Provider, TimeOff


class AvailabilityRuleInline(admin.TabularInline):
    """Inline editor for a provider's weekly schedule."""

    model = AvailabilityRule
    extra = 1


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    """Admin interface for providers."""

    list_display = (
        "display_name",
        "location",
        "current_status",
        "is_accepting_walkins",
        "is_active",
    )
    list_filter = ("location", "current_status", "is_accepting_walkins", "is_active")
    search_fields = ("display_name", "user__email", "location__name")
    list_select_related = ("location", "user")
    filter_horizontal = ("services",)
    inlines = [AvailabilityRuleInline]


@admin.register(AvailabilityRule)
class AvailabilityRuleAdmin(admin.ModelAdmin):
    """Admin interface for recurring weekly availability windows."""

    list_display = ("provider", "day_of_week", "start_time", "end_time", "is_active")
    list_filter = ("day_of_week", "is_active", "provider__location")
    list_select_related = ("provider", "provider__location")


@admin.register(TimeOff)
class TimeOffAdmin(admin.ModelAdmin):
    """Admin interface for provider time-off blocks."""

    list_display = ("provider", "start_at", "end_at", "reason")
    list_filter = ("provider__location",)
    search_fields = ("provider__display_name", "reason")
    list_select_related = ("provider",)
