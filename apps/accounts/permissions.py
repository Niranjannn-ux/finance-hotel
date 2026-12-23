"""Role-based DRF permission classes for Hotel Financial Management System."""
from rest_framework.permissions import BasePermission, SAFE_METHODS
from .models import UserRole


class IsAdminRole(BasePermission):
    """Allow access only to authenticated Admin users."""

    message = "Administrator privileges are required for this action."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_admin_role)


class IsStaffOrAdmin(BasePermission):
    """Allow access to authenticated active Staff or Admin users."""

    message = "Authorized hotel staff or administrator account required."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        return user.is_superuser or user.role in (UserRole.ADMIN, UserRole.STAFF)


class IsAdminOrReadOnly(BasePermission):
    """Authenticated Staff/Admin can read; only Admin can mutate."""

    message = "Only administrators can modify this resource."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if request.method in SAFE_METHODS:
            return user.is_superuser or user.role in (UserRole.ADMIN, UserRole.STAFF)
        return user.is_admin_role
