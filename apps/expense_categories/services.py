"""Services for creating, reusing, updating, and deactivating expense categories."""
from django.db import transaction
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from .models import ExpenseCategory, ExpenseCategoryType


def normalize_category_name(name: str) -> str:
    return " ".join((name or "").strip().split())


def _snapshot(cat: ExpenseCategory) -> dict:
    return {
        "name": cat.name,
        "category_type": cat.category_type,
        "description": cat.description,
        "is_active": cat.is_active,
    }


@transaction.atomic
def get_or_create_expense_category(
    *,
    name: str,
    category_type: str = ExpenseCategoryType.BOTH,
    description: str = "",
    user=None,
    ip_address: str | None = None,
) -> tuple[ExpenseCategory, bool]:
    """
    Case-insensitively retrieve an existing ExpenseCategory or create a new one.
    If an existing category was limited to CASH and is reused for ONLINE (or vice versa),
    promotes its category_type to BOTH so it remains reusable without duplicating names.
    """
    cleaned = normalize_category_name(name)
    if not cleaned:
        raise ValueError("Expense category name cannot be empty.")

    existing = ExpenseCategory.objects.filter(name__iexact=cleaned).first()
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
                previous_data=previous,
                new_data=_snapshot(existing),
                reason="Auto-promoted or reactivated reusable category",
                ip_address=ip_address,
            )
        return existing, False

    category = ExpenseCategory.objects.create(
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
        new_data=_snapshot(category),
        ip_address=ip_address,
    )
    return category, True


@transaction.atomic
def update_expense_category(
    *, category: ExpenseCategory, validated_data: dict, user=None, ip_address: str | None = None
) -> ExpenseCategory:
    previous = _snapshot(category)
    for field, value in validated_data.items():
        setattr(category, field, value)
    category.updated_by = user
    category.save()
    record_audit_log(
        model_name="ExpenseCategory",
        object_id=category.pk,
        action=AuditAction.UPDATE,
        user=user,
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
        previous_data=previous,
        new_data=_snapshot(category),
        reason="Expense category deactivated",
        ip_address=ip_address,
    )
    return category
