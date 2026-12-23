"""Service layer for user management and JWT authentication lifecycle."""
from django.db import transaction
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from .models import User


def _user_snapshot(user: User) -> dict:
    return {
        "username": user.username,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": user.role,
        "phone": user.phone,
        "is_active": user.is_active,
    }


@transaction.atomic
def create_user(*, validated_data: dict, actor: User | None = None, ip_address: str | None = None) -> User:
    password = validated_data.pop("password")
    user = User(**validated_data)
    user.set_password(password)
    user.save()
    record_audit_log(
        model_name="User",
        object_id=user.pk,
        action=AuditAction.CREATE,
        user=actor,
        new_data=_user_snapshot(user),
        ip_address=ip_address,
    )
    return user


@transaction.atomic
def update_user(
    *, user: User, validated_data: dict, actor: User | None = None, ip_address: str | None = None
) -> User:
    previous = _user_snapshot(user)
    password = validated_data.pop("password", None)
    for field, value in validated_data.items():
        setattr(user, field, value)
    if password:
        user.set_password(password)
    user.save()
    record_audit_log(
        model_name="User",
        object_id=user.pk,
        action=AuditAction.UPDATE,
        user=actor,
        previous_data=previous,
        new_data=_user_snapshot(user),
        ip_address=ip_address,
    )
    return user


@transaction.atomic
def deactivate_user(*, user: User, actor: User | None = None, ip_address: str | None = None) -> User:
    previous = _user_snapshot(user)
    user.is_active = False
    user.save(update_fields=["is_active", "updated_at"])
    record_audit_log(
        model_name="User",
        object_id=user.pk,
        action=AuditAction.CANCEL,
        user=actor,
        previous_data=previous,
        new_data=_user_snapshot(user),
        reason="User deactivated",
        ip_address=ip_address,
    )
    return user


def logout_user(*, refresh_token: str, user: User, ip_address: str | None = None) -> None:
    try:
        token = RefreshToken(refresh_token)
        token.blacklist()
    except TokenError as exc:
        raise ValueError("Invalid or expired refresh token.") from exc

    record_audit_log(
        model_name="User",
        object_id=user.pk,
        action=AuditAction.LOGOUT,
        user=user,
        ip_address=ip_address,
    )
