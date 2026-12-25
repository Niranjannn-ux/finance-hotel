"""Services for creating, reusing, updating, and deactivating tenant-scoped expense categories."""
from django.db import transaction
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from .models import ExpenseCategory, ExpenseCategoryType


def normalize_category_name(name: str) -> str:
    return " ".join((name or "").strip().split())


def _snapshot(cat: ExpenseCategory) -> dict:
    return {
        "business_id": cat.business_id,
        "name": cat.name,
        "category_type": cat.category_type,
        "description": cat.description,
        "is_active": cat.is_active,
    }


def _resolve_business(business, user):
    return business if business is not None else getattr(user, "business", None)


@transaction.atomic
def get_or_create_expense_category(
    *,
    name: str,
    category_type: str = ExpenseCategoryType.BOTH,
    description: str = "",
    user=None,
    business=None,
    ip_address: str | None = None,
) -> tuple[ExpenseCategory, bool]:
    cleaned = normalize_category_name(name)
    if not cleaned:
        raise ValueError("Expense category name cannot be empty.")

    biz = _resolve_business(business, user)
    existing = ExpenseCategory.objects.filter(business=biz, name__iexact=cleaned).first()
    if existing:
        updated_fields = []
        previous = _snapshot(existing)
        if not existing.is_active:
            existing.is_active = True
            updated_fields.append("is_active")
        if (
            category_type != ExpenseCategoryType.BOTH
            and existing.category_type != ExpenseCategoryType.BOTH
            and existing.category_type != category_type
        ):
            existing.category_type = ExpenseCategoryType.BOTH
            updated_fields.append("category_type")
        if updated_fields:
            if user is not None:
                existing.updated_by = user
                updated_fields.append("updated_by")
            updated_fields.append("updated_at")
            existing.save(update_fields=updated_fields)
            record_audit_log(
                model_name="ExpenseCategory",
                object_id=existing.pk,
                action=AuditAction.UPDATE,
                user=user,
                business=biz,
                previous_data=previous,
                new_data=_snapshot(existing),
                reason="Auto-promoted or reactivated reusable category",
                ip_address=ip_address,
            )
        return existing, False

    category = ExpenseCategory.objects.create(
        business=biz,
        name=cleaned,
        category_type=category_type,
        description=description,
        created_by=user,
        updated_by=user,
    )
    record_audit_log(
        model_name="ExpenseCategory",
        object_id=category.pk,
        action=AuditAction.CREATE,
        user=user,
        business=biz,
        new_data=_snapshot(category),
        ip_address=ip_address,
    )
    return category, True


@transaction.atomic
def update_expense_category(
    *, category: ExpenseCategory, validated_data: dict, user=None, ip_address: str | None = None
) -> ExpenseCategory:
    previous = _snapshot(category)
    validated_data.pop("business", None)
    for field, value in validated_data.items():
        setattr(category, field, value)
    category.updated_by = user
    category.save()
    record_audit_log(
        model_name="ExpenseCategory",
        object_id=category.pk,
        action=AuditAction.UPDATE,
        user=user,
        business=category.business,
        previous_data=previous,
        new_data=_snapshot(category),
        ip_address=ip_address,
    )
    return category


@transaction.atomic
def deactivate_expense_category(
    *, category: ExpenseCategory, user=None, ip_address: str | None = None
) -> ExpenseCategory:
    previous = _snapshot(category)
    category.is_active = False
    category.updated_by = user
    category.save(update_fields=["is_active", "updated_by", "updated_at"])
    record_audit_log(
        model_name="ExpenseCategory",
        object_id=category.pk,
        action=AuditAction.CANCEL,
        user=user,
        business=category.business,
        previous_data=previous,
        new_data=_snapshot(category),
        reason="Expense category deactivated",
        ip_address=ip_address,
    )
    return category
