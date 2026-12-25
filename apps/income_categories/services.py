"""Services for creating, reusing, updating, and deactivating tenant-scoped income sources."""
from django.db import transaction
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from .models import IncomeCategory


def normalize_income_source_name(name: str) -> str:
    return " ".join((name or "").strip().split())


def _snapshot(cat: IncomeCategory) -> dict:
    return {
        "business_id": cat.business_id,
        "name": cat.name,
        "description": cat.description,
        "is_active": cat.is_active,
    }


def _resolve_business(business, user):
    return business if business is not None else getattr(user, "business", None)


@transaction.atomic
def get_or_create_income_category(
    *,
    name: str,
    description: str = "",
    user=None,
    business=None,
    ip_address: str | None = None,
) -> tuple[IncomeCategory, bool]:
    cleaned = normalize_income_source_name(name)
    if not cleaned:
        raise ValueError("Income source name cannot be empty.")

    biz = _resolve_business(business, user)
    existing = IncomeCategory.objects.filter(business=biz, name__iexact=cleaned).first()
    if existing:
        if not existing.is_active:
            previous = _snapshot(existing)
            existing.is_active = True
            existing.updated_by = user
            existing.save(update_fields=["is_active", "updated_by", "updated_at"])
            record_audit_log(
                model_name="IncomeCategory",
                object_id=existing.pk,
                action=AuditAction.RESTORE,
                user=user,
                business=biz,
                previous_data=previous,
                new_data=_snapshot(existing),
                reason="Reactivated reusable income source",
                ip_address=ip_address,
            )
        return existing, False

    category = IncomeCategory.objects.create(
        business=biz,
        name=cleaned,
        description=description,
        created_by=user,
        updated_by=user,
    )
    record_audit_log(
        model_name="IncomeCategory",
        object_id=category.pk,
        action=AuditAction.CREATE,
        user=user,
        business=biz,
        new_data=_snapshot(category),
        ip_address=ip_address,
    )
    return category, True


@transaction.atomic
def update_income_category(
    *, category: IncomeCategory, validated_data: dict, user=None, ip_address: str | None = None
) -> IncomeCategory:
    previous = _snapshot(category)
    validated_data.pop("business", None)
    for field, value in validated_data.items():
        setattr(category, field, value)
    category.updated_by = user
    category.save()
    record_audit_log(
        model_name="IncomeCategory",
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
def deactivate_income_category(
    *, category: IncomeCategory, user=None, ip_address: str | None = None
) -> IncomeCategory:
    previous = _snapshot(category)
    category.is_active = False
    category.updated_by = user
    category.save(update_fields=["is_active", "updated_by", "updated_at"])
    record_audit_log(
        model_name="IncomeCategory",
        object_id=category.pk,
        action=AuditAction.CANCEL,
        user=user,
        business=category.business,
        previous_data=previous,
        new_data=_snapshot(category),
        reason="Income source category deactivated",
        ip_address=ip_address,
    )
    return category
