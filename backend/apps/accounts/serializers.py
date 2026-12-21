"""Serializers for registration, JWT login, and user profile management."""
from typing import Any

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import Token

from apps.accounts.models import User
from apps.core.validators import validate_iana_timezone


class UserSerializer(serializers.ModelSerializer):
    """Public/self representation of an authenticated user."""

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "phone_number",
            "role",
            "timezone",
            "email_notifications_enabled",
            "sms_notifications_enabled",
            "created_at",
        )
        read_only_fields = ("id", "email", "role", "created_at")

    def validate_timezone(self, value: str) -> str:
        return validate_iana_timezone(value)


class RegisterSerializer(serializers.ModelSerializer):
    """Customer self-registration serializer (always assigns CUSTOMER role)."""

    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = (
            "email",
            "full_name",
            "phone_number",
            "password",
            "timezone",
            "email_notifications_enabled",
            "sms_notifications_enabled",
        )

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def validate_timezone(self, value: str) -> str:
        return validate_iana_timezone(value)

    def create(self, validated_data: dict[str, Any]) -> User:
        return User.objects.create_user(
            role=User.Role.CUSTOMER,
            **validated_data,
        )


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Attach role and full_name claims and return user profile alongside tokens."""

    @classmethod
    def get_token(cls, user: User) -> Token:
        token = super().get_token(user)
        token["role"] = user.role
        token["full_name"] = user.full_name
        return token

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if "email" in attrs and isinstance(attrs["email"], str):
            attrs["email"] = attrs["email"].strip().lower()
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data
