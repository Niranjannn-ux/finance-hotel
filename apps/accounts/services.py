"""Service layer for multi-tenant business onboarding, user management, and JWT lifecycle."""
from django.db import transaction
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from .models import Business, User, UserRole


def _user_snapshot(user: User) -> dict:
    return {
        "business_id": user.business_id,
        "username": user.username,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": user.role,
        "phone": user.phone,
        "is_active": user.is_active,
    }


def _business_snapshot(business: Business) -> dict:
    return {
        "name": business.name,
        "slug": business.slug,
        "address": business.address,
        "phone": business.phone,
        "is_active": business.is_active,
    }


def seed_starter_categories_for_business(business: Business, user: User | None = None) -> None:
    """Seed standard reusable expense/income category names for a newly registered business."""
    from apps.expense_categories.models import ExpenseCategoryType
    from apps.expense_categories.services import get_or_create_expense_category
    from apps.income_categories.services import get_or_create_income_category

    starter_expenses = [
        ("Groceries", ExpenseCategoryType.BOTH),
        ("Vegetables", ExpenseCategoryType.CASH),
        ("Staff Salary", ExpenseCategoryType.BOTH),
        ("Gas", ExpenseCategoryType.CASH),
        ("Electricity Bill", ExpenseCategoryType.ONLINE),
        ("Online Supplier Payment", ExpenseCategoryType.ONLINE),
        ("Other Expenses", ExpenseCategoryType.BOTH),
    ]
    for name, cat_type in starter_expenses:
        get_or_create_expense_category(
            name=name, category_type=cat_type, user=user, business=business
        )

    for source_name in ("Customer UPI Payments", "Online Customer Payments", "Other Online Income"):
        get_or_create_income_category(name=source_name, user=user, business=business)


@transaction.atomic
def register_business_and_admin(
    *,
    business_name: str,
    business_address: str = "",
    business_phone: str = "",
    user_data: dict,
    ip_address: str | None = None,
) -> tuple[Business, User]:
    """
    Onboard a new isolated Business tenant and create its Admin owner account.
    """
    business = Business.objects.create(
        name=business_name,
        address=business_address or "",
        phone=business_phone or "",
    )
    password = user_data.pop("password")
    user_data["business"] = business
    user_data["role"] = UserRole.ADMIN
    user = User(**user_data)
    user.set_password(password)
    user.save()

    record_audit_log(
        model_name="Business",
        object_id=business.pk,
        action=AuditAction.CREATE,
        user=user,
        business=business,
        new_data=_business_snapshot(business),
        reason="New business registered",
        ip_address=ip_address,
    )
    record_audit_log(
        model_name="User",
        object_id=user.pk,
        action=AuditAction.CREATE,
        user=user,
        business=business,
        new_data=_user_snapshot(user),
        reason="Business owner account registered",
        ip_address=ip_address,
    )
    seed_starter_categories_for_business(business, user=user)
    return business, user


@transaction.atomic
def create_user(
    *, validated_data: dict, actor: User | None = None, ip_address: str | None = None
) -> User:
    password = validated_data.pop("password")
    if "business" not in validated_data or validated_data["business"] is None:
        if actor is not None and actor.business_id:
            validated_data["business"] = actor.business
    user = User(**validated_data)
    user.set_password(password)
    user.save()
    record_audit_log(
        model_name="User",
        object_id=user.pk,
        action=AuditAction.CREATE,
        user=actor,
        business=user.business,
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
    validated_data.pop("business", None)  # Prevent moving user across businesses via API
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
        business=user.business,
        previous_data=previous,
        new_data=_user_snapshot(user),
        ip_address=ip_address,
    )
    return user


@transaction.atomic
def deactivate_user(
    *, user: User, actor: User | None = None, ip_address: str | None = None
) -> User:
    previous = _user_snapshot(user)
    user.is_active = False
    user.save(update_fields=["is_active", "updated_at"])
    record_audit_log(
        model_name="User",
        object_id=user.pk,
        action=AuditAction.CANCEL,
        user=actor,
        business=user.business,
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
        business=user.business,
        ip_address=ip_address,
    )
