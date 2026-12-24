"""Financial calculation and transaction services for Cash Management."""
from datetime import date as date_cls
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from apps.core.validators import ZERO, quantize_money, validate_non_negative_amount, validate_positive_amount
from apps.expense_categories.models import ExpenseCategory, ExpenseCategoryType
from apps.expense_categories.services import get_or_create_expense_category
from .models import CashExpense, DailyCashBalance


def _expense_snapshot(expense: CashExpense) -> dict:
    return {
        "date": expense.date,
        "category_id": expense.category_id,
        "category_name": expense.category.name,
        "amount": expense.amount,
        "note": expense.note,
        "is_cancelled": expense.is_cancelled,
        "cancellation_reason": expense.cancellation_reason,
    }


def _balance_snapshot(balance: DailyCashBalance) -> dict:
    return {
        "date": balance.date,
        "physical_cash_balance": balance.physical_cash_balance,
        "note": balance.note,
    }


@transaction.atomic
def create_cash_expense(
    *,
    expense_date: date_cls,
    amount: Decimal,
    category: ExpenseCategory | None = None,
    category_name: str | None = None,
    note: str = "",
    client_request_id: str | None = None,
    user=None,
    ip_address: str | None = None,
) -> CashExpense:
    validate_positive_amount(amount)
    quantized_amount = quantize_money(amount)

    if category is None:
        if not category_name:
            raise ValueError("Either an existing expense category or a new category_name is required.")
        category, _ = get_or_create_expense_category(
            name=category_name,
            category_type=ExpenseCategoryType.CASH,
            user=user,
            ip_address=ip_address,
        )

    expense = CashExpense.objects.create(
        date=expense_date,
        category=category,
        amount=quantized_amount,
        note=note or "",
        client_request_id=client_request_id or None,
        created_by=user,
        updated_by=user,
    )
    record_audit_log(
        model_name="CashExpense",
        object_id=expense.pk,
        action=AuditAction.CREATE,
        user=user,
        new_data=_expense_snapshot(expense),
        ip_address=ip_address,
    )
    return expense


@transaction.atomic
def update_cash_expense(
    *,
    expense: CashExpense,
    validated_data: dict,
    category_name: str | None = None,
    user=None,
    ip_address: str | None = None,
) -> CashExpense:
    if expense.is_cancelled:
        raise ValueError("Cancelled cash expenses cannot be modified.")

    previous = _expense_snapshot(expense)
    if category_name and not validated_data.get("category"):
        category, _ = get_or_create_expense_category(
            name=category_name,
            category_type=ExpenseCategoryType.CASH,
            user=user,
            ip_address=ip_address,
        )
        validated_data["category"] = category
    elif "category" in validated_data and validated_data["category"] is None:
        validated_data.pop("category")

    if "amount" in validated_data:
        validate_positive_amount(validated_data["amount"])
        validated_data["amount"] = quantize_money(validated_data["amount"])

    for field, value in validated_data.items():
        setattr(expense, field, value)
    expense.updated_by = user
    expense.save()

    record_audit_log(
        model_name="CashExpense",
        object_id=expense.pk,
        action=AuditAction.UPDATE,
        user=user,
        previous_data=previous,
        new_data=_expense_snapshot(expense),
        ip_address=ip_address,
    )
    return expense


@transaction.atomic
def cancel_cash_expense(
    *,
    expense: CashExpense,
    reason: str = "",
    user=None,
    ip_address: str | None = None,
) -> CashExpense:
    if expense.is_cancelled:
        raise ValueError("Cash expense is already cancelled.")
    previous = _expense_snapshot(expense)
    expense.cancel(user=user, reason=reason)
    record_audit_log(
        model_name="CashExpense",
        object_id=expense.pk,
        action=AuditAction.CANCEL,
        user=user,
        previous_data=previous,
        new_data=_expense_snapshot(expense),
        reason=reason or "Cancelled cash expense",
        ip_address=ip_address,
    )
    return expense


@transaction.atomic
def create_daily_cash_balance(
    *,
    balance_date: date_cls,
    physical_cash_balance: Decimal,
    note: str = "",
    user=None,
    ip_address: str | None = None,
) -> DailyCashBalance:
    validate_non_negative_amount(physical_cash_balance)
    if DailyCashBalance.objects.filter(date=balance_date).exists():
        raise ValueError(f"Physical cash balance for {balance_date.isoformat()} already exists.")

    balance = DailyCashBalance.objects.create(
        date=balance_date,
        physical_cash_balance=quantize_money(physical_cash_balance),
        note=note or "",
        created_by=user,
        updated_by=user,
    )
    record_audit_log(
        model_name="DailyCashBalance",
        object_id=balance.pk,
        action=AuditAction.CREATE,
        user=user,
        new_data=_balance_snapshot(balance),
        ip_address=ip_address,
    )
    return balance


@transaction.atomic
def update_daily_cash_balance(
    *,
    balance: DailyCashBalance,
    validated_data: dict,
    user=None,
    ip_address: str | None = None,
) -> DailyCashBalance:
    previous = _balance_snapshot(balance)
    if "physical_cash_balance" in validated_data:
        validate_non_negative_amount(validated_data["physical_cash_balance"])
        validated_data["physical_cash_balance"] = quantize_money(
            validated_data["physical_cash_balance"]
        )
    for field, value in validated_data.items():
        setattr(balance, field, value)
    balance.updated_by = user
    balance.save()
    record_audit_log(
        model_name="DailyCashBalance",
        object_id=balance.pk,
        action=AuditAction.UPDATE,
        user=user,
        previous_data=previous,
        new_data=_balance_snapshot(balance),
        ip_address=ip_address,
    )
    return balance


@transaction.atomic
def upsert_daily_cash_balance(
    *,
    balance_date: date_cls,
    physical_cash_balance: Decimal,
    note: str = "",
    user=None,
    ip_address: str | None = None,
) -> tuple[DailyCashBalance, bool]:
    existing = DailyCashBalance.objects.filter(date=balance_date).first()
    if existing:
        updated = update_daily_cash_balance(
            balance=existing,
            validated_data={
                "physical_cash_balance": physical_cash_balance,
                "note": note,
            },
            user=user,
            ip_address=ip_address,
        )
        return updated, False
    created = create_daily_cash_balance(
        balance_date=balance_date,
        physical_cash_balance=physical_cash_balance,
        note=note,
        user=user,
        ip_address=ip_address,
    )
    return created, True


def compute_cash_totals(
    *, total_cash_expense: Decimal, physical_cash_balance: Decimal
) -> dict:
    """Single source of truth for cash arithmetic: Total Cash = Total Cash Expense + Physical Cash Balance."""
    exp = quantize_money(total_cash_expense)
    phys = quantize_money(physical_cash_balance)
    return {
        "total_cash_expense": exp,
        "physical_cash_balance": phys,
        "total_cash": quantize_money(exp + phys),
    }


def calculate_daily_cash_summary(target_date: date_cls) -> dict:
    """
    Single source of truth for daily cash calculations:
      Total Cash Expense = Sum of all active cash expenses for the date
      Physical Cash Balance = Manually entered physical cash balance for the date
      Total Cash = Total Cash Expense + Physical Cash Balance
    """
    expenses = list(
        CashExpense.active_objects.select_related("category", "created_by")
        .filter(date=target_date)
        .order_by("created_at", "id")
    )
    raw_expense_total = sum((exp.amount for exp in expenses), ZERO)

    balance_record = DailyCashBalance.objects.filter(date=target_date).only(
        "id", "physical_cash_balance", "note"
    ).first()
    is_cash_balance_entered = balance_record is not None
    totals = compute_cash_totals(
        total_cash_expense=raw_expense_total,
        physical_cash_balance=balance_record.physical_cash_balance if balance_record else ZERO,
    )

    items = [
        {
            "id": exp.id,
            "date": exp.date,
            "category_id": exp.category_id,
            "category_name": exp.category.name,
            "amount": quantize_money(exp.amount),
            "note": exp.note,
            "created_by": exp.created_by.username if exp.created_by else "",
            "created_at": exp.created_at,
        }
        for exp in expenses
    ]

    return {
        "date": target_date,
        "expenses": items,
        "expense_count": len(items),
        "total_cash_expense": totals["total_cash_expense"],
        "physical_cash_balance": totals["physical_cash_balance"],
        "is_cash_balance_entered": is_cash_balance_entered,
        "cash_balance_id": balance_record.id if balance_record else None,
        "cash_balance_note": balance_record.note if balance_record else "",
        "total_cash": totals["total_cash"],
    }
