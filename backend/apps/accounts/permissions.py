"""Role-based access control permissions for DRF views."""
from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import User


class IsAdmin(BasePermission):
    """Allow access only to organization admins or superusers."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.role == User.Role.ADMIN or user.is_superuser)
        )


class IsStaffOrAdmin(BasePermission):
    """Allow access to front-desk staff and admins."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.role in {User.Role.STAFF, User.Role.ADMIN} or user.is_superuser)
        )


class IsProviderOrStaffOrAdmin(BasePermission):
    """Allow access to service providers, staff, and admins."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (
                user.role in {User.Role.PROVIDER, User.Role.STAFF, User.Role.ADMIN}
                or user.is_superuser
            )
        )


class IsCustomer(BasePermission):
    """Allow access only to customer accounts."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(
            user and user.is_authenticated and user.role == User.Role.CUSTOMER
        )


class IsSelfOrAdmin(BasePermission):
    """Object-level check allowing access to the owning user or an admin."""

    def has_object_permission(
        self, request: Request, view: APIView, obj: Any
    ) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return obj == user or user.role == User.Role.ADMIN or user.is_superuser
