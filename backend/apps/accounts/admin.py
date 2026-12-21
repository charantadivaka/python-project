"""Django Admin registration for custom User model."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.accounts.models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin configuration for email-authenticated User accounts."""

    ordering = ("email",)
    list_display = (
        "email",
        "full_name",
        "role",
        "timezone",
        "is_active",
        "is_staff",
    )
    list_filter = ("role", "is_active", "is_staff", "email_notifications_enabled")
    search_fields = ("email", "full_name", "phone_number")
    readonly_fields = ("created_at", "updated_at", "last_login")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Personal Info",
            {"fields": ("full_name", "phone_number", "timezone")},
        ),
        (
            "Notifications",
            {"fields": ("email_notifications_enabled", "sms_notifications_enabled")},
        ),
        (
            "Role & Permissions",
            {
                "fields": (
                    "role",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important Dates", {"fields": ("last_login", "created_at", "updated_at")}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "full_name",
                    "phone_number",
                    "role",
                    "timezone",
                    "password1",
                    "password2",
                ),
            },
        ),
    )
