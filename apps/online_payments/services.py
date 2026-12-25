"""Financial calculation and transaction services for Online Payments (tenant-scoped)."""
from datetime import date as date_cls
from decimal import Decimal
from django.db import transaction
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from apps.core.validators import (
    ZERO,
    quantize_money,
    validate_non_negative_amount,
    validate_positive_amount,
)
from apps.expense_categories.models import ExpenseCategory, ExpenseCategoryType
from apps.expense_categories.services import get_or_create_expense_category
from apps.income_categories.models import IncomeCategory
from apps.income_categories.services import get_or_create_income_category
from .models import DailyOnlineBalance, OnlineExpense, OnlineIncome


def _resolve_business(business, user):
    return business if business is not None else getattr(user, "business", None)


def _expense_snapshot(expense: OnlineExpense) -> dict:
    return {
        "business_id": expense.business_id,
        "date": expense.date,
        "category_id": expense.category_id,
        "category_name": expense.category.name,
        "amount": expense.amount,
        "note": expense.note,
        "is_cancelled": expense.is_cancelled,
        "cancellation_reason": expense.cancellation_reason,
    }


def _income_snapshot(income: OnlineIncome) -> dict:
    return {
        "business_id": income.business_id,
        "date": income.date,
        "income_source_id": income.income_source_id,
        "income_source_name": income.income_source.name,
        "amount": income.amount,
        "note": income.note,
        "is_cancelled": income.is_cancelled,
        "cancellation_reason": income.cancellation_reason,
    }


def _opening_balance_snapshot(record: DailyOnlineBalance) -> dict:
    return {
        "business_id": record.business_id,
        "date": record.date,
        "opening_balance": record.opening_balance,
        "note": record.note,
    }


# ---------- Online Expense Services ----------


@transaction.atomic
def create_online_expense(
    *,
    expense_date: date_cls,
    amount: Decimal,
    category: ExpenseCategory | None = None,
    category_name: str | None = None,
    note: str = "",
    client_request_id: str | None = None,
    user=None,
    business=None,
    ip_address: str | None = None,
) -> OnlineExpense:
    validate_positive_amount(amount)
    quantized_amount = quantize_money(amount)
    biz = _resolve_business(business, user)

    if category is None:
        if not category_name:
            raise ValueError("Either an existing expense category or a new category_name is required.")
        category, _ = get_or_create_expense_category(
            name=category_name,
            category_type=ExpenseCategoryType.ONLINE,
            user=user,
            business=biz,
            ip_address=ip_address,
        )
    elif biz is not None and category.business_id != biz.id:
        raise ValueError("Selected expense category does not belong to this business.")

    expense = OnlineExpense.objects.create(
        business=biz,
        date=expense_date,
        category=category,
        amount=quantized_amount,
        note=note or "",
        client_request_id=client_request_id or None,
        created_by=user,
        updated_by=user,
    )
    record_audit_log(
        model_name="OnlineExpense",
        object_id=expense.pk,
        action=AuditAction.CREATE,
        user=user,
        business=biz,
        new_data=_expense_snapshot(expense),
        ip_address=ip_address,
    )
    return expense


@transaction.atomic
def update_online_expense(
    *,
    expense: OnlineExpense,
    validated_data: dict,
    category_name: str | None = None,
    user=None,
    ip_address: str | None = None,
) -> OnlineExpense:
    if expense.is_cancelled:
        raise ValueError("Cancelled online expenses cannot be modified.")

    previous = _expense_snapshot(expense)
    biz = expense.business
    validated_data.pop("business", None)

    if category_name and not validated_data.get("category"):
        category, _ = get_or_create_expense_category(
            name=category_name,
            category_type=ExpenseCategoryType.ONLINE,
            user=user,
            business=biz,
            ip_address=ip_address,
        )
        validated_data["category"] = category
    elif "category" in validated_data and validated_data["category"] is None:
        validated_data.pop("category")
    elif "category" in validated_data and biz is not None and validated_data["category"].business_id != biz.id:
        raise ValueError("Selected expense category does not belong to this business.")

    if "amount" in validated_data:
        validate_positive_amount(validated_data["amount"])
        validated_data["amount"] = quantize_money(validated_data["amount"])

    for field, value in validated_data.items():
        setattr(expense, field, value)
    expense.updated_by = user
    expense.save()

    record_audit_log(
        model_name="OnlineExpense",
        object_id=expense.pk,
        action=AuditAction.UPDATE,
        user=user,
        business=biz,
        previous_data=previous,
        new_data=_expense_snapshot(expense),
        ip_address=ip_address,
    )
    return expense


@transaction.atomic
def cancel_online_expense(
    *,
    expense: OnlineExpense,
    reason: str = "",
    user=None,
    ip_address: str | None = None,
) -> OnlineExpense:
    if expense.is_cancelled:
        raise ValueError("Online expense is already cancelled.")
    previous = _expense_snapshot(expense)
    expense.cancel(user=user, reason=reason)
    record_audit_log(
        model_name="OnlineExpense",
        object_id=expense.pk,
        action=AuditAction.CANCEL,
        user=user,
        business=expense.business,
        previous_data=previous,
        new_data=_expense_snapshot(expense),
        reason=reason or "Cancelled online expense",
        ip_address=ip_address,
    )
    return expense


# ---------- Online Income Services ----------


@transaction.atomic
def create_online_income(
    *,
    income_date: date_cls,
    amount: Decimal,
    income_source: IncomeCategory | None = None,
    income_source_name: str | None = None,
    note: str = "",
    client_request_id: str | None = None,
    user=None,
    business=None,
    ip_address: str | None = None,
) -> OnlineIncome:
    validate_positive_amount(amount)
    quantized_amount = quantize_money(amount)
    biz = _resolve_business(business, user)

    if income_source is None:
        if not income_source_name:
            raise ValueError(
                "Either an existing income_source or a new income_source_name is required."
            )
        income_source, _ = get_or_create_income_category(
            name=income_source_name,
            user=user,
            business=biz,
            ip_address=ip_address,
        )
    elif biz is not None and income_source.business_id != biz.id:
        raise ValueError("Selected income source does not belong to this business.")

    income = OnlineIncome.objects.create(
        business=biz,
        date=income_date,
        income_source=income_source,
        amount=quantized_amount,
        note=note or "",
        client_request_id=client_request_id or None,
        created_by=user,
        updated_by=user,
    )
    record_audit_log(
        model_name="OnlineIncome",
        object_id=income.pk,
        action=AuditAction.CREATE,
        user=user,
        business=biz,
        new_data=_income_snapshot(income),
        ip_address=ip_address,
    )
    return income


@transaction.atomic
def update_online_income(
    *,
    income: OnlineIncome,
    validated_data: dict,
    income_source_name: str | None = None,
    user=None,
    ip_address: str | None = None,
) -> OnlineIncome:
    if income.is_cancelled:
        raise ValueError("Cancelled online income entries cannot be modified.")

    previous = _income_snapshot(income)
    biz = income.business
    validated_data.pop("business", None)

    if income_source_name and not validated_data.get("income_source"):
        source, _ = get_or_create_income_category(
            name=income_source_name,
            user=user,
            business=biz,
            ip_address=ip_address,
        )
        validated_data["income_source"] = source
    elif "income_source" in validated_data and validated_data["income_source"] is None:
        validated_data.pop("income_source")
    elif (
        "income_source" in validated_data
        and biz is not None
        and validated_data["income_source"].business_id != biz.id
    ):
        raise ValueError("Selected income source does not belong to this business.")

    if "amount" in validated_data:
        validate_positive_amount(validated_data["amount"])
        validated_data["amount"] = quantize_money(validated_data["amount"])

    for field, value in validated_data.items():
        setattr(income, field, value)
    income.updated_by = user
    income.save()

    record_audit_log(
        model_name="OnlineIncome",
        object_id=income.pk,
        action=AuditAction.UPDATE,
        user=user,
        business=biz,
        previous_data=previous,
        new_data=_income_snapshot(income),
        ip_address=ip_address,
    )
    return income


@transaction.atomic
def cancel_online_income(
    *,
    income: OnlineIncome,
    reason: str = "",
    user=None,
    ip_address: str | None = None,
) -> OnlineIncome:
    if income.is_cancelled:
        raise ValueError("Online income entry is already cancelled.")
    previous = _income_snapshot(income)
    income.cancel(user=user, reason=reason)
    record_audit_log(
        model_name="OnlineIncome",
        object_id=income.pk,
        action=AuditAction.CANCEL,
        user=user,
        business=income.business,
        previous_data=previous,
        new_data=_income_snapshot(income),
        reason=reason or "Cancelled online income",
        ip_address=ip_address,
    )
    return income


# ---------- Opening Balance Services ----------


@transaction.atomic
def create_daily_online_balance(
    *,
    balance_date: date_cls,
    opening_balance: Decimal,
    note: str = "",
    user=None,
    business=None,
    ip_address: str | None = None,
) -> DailyOnlineBalance:
    validate_non_negative_amount(opening_balance)
    biz = _resolve_business(business, user)
    if DailyOnlineBalance.objects.filter(business=biz, date=balance_date).exists():
        raise ValueError(f"Online opening balance for {balance_date.isoformat()} already exists.")

    record = DailyOnlineBalance.objects.create(
        business=biz,
        date=balance_date,
        opening_balance=quantize_money(opening_balance),
        note=note or "",
        created_by=user,
        updated_by=user,
    )
    record_audit_log(
        model_name="DailyOnlineBalance",
        object_id=record.pk,
        action=AuditAction.CREATE,
        user=user,
        business=biz,
        new_data=_opening_balance_snapshot(record),
        ip_address=ip_address,
    )
    return record


@transaction.atomic
def update_daily_online_balance(
    *,
    record: DailyOnlineBalance,
    validated_data: dict,
    user=None,
    ip_address: str | None = None,
) -> DailyOnlineBalance:
    previous = _opening_balance_snapshot(record)
    validated_data.pop("business", None)
    if "opening_balance" in validated_data:
        validate_non_negative_amount(validated_data["opening_balance"])
        validated_data["opening_balance"] = quantize_money(validated_data["opening_balance"])
    for field, value in validated_data.items():
        setattr(record, field, value)
    record.updated_by = user
    record.save()
    record_audit_log(
        model_name="DailyOnlineBalance",
        object_id=record.pk,
        action=AuditAction.UPDATE,
        user=user,
        business=record.business,
        previous_data=previous,
        new_data=_opening_balance_snapshot(record),
        ip_address=ip_address,
    )
    return record


@transaction.atomic
def upsert_daily_online_balance(
    *,
    balance_date: date_cls,
    opening_balance: Decimal,
    note: str = "",
    user=None,
    business=None,
    ip_address: str | None = None,
) -> tuple[DailyOnlineBalance, bool]:
    biz = _resolve_business(business, user)
    existing = DailyOnlineBalance.objects.filter(business=biz, date=balance_date).first()
    if existing:
        updated = update_daily_online_balance(
            record=existing,
            validated_data={"opening_balance": opening_balance, "note": note},
            user=user,
            ip_address=ip_address,
        )
        return updated, False
    created = create_daily_online_balance(
        balance_date=balance_date,
        opening_balance=opening_balance,
        note=note,
        user=user,
        business=biz,
        ip_address=ip_address,
    )
    return created, True


def get_previous_online_closing_balance(target_date: date_cls, *, business=None) -> dict:
    """
    Look up the most recent prior date with any Online Payments opening balance
    or active online transaction for this business, and compute its closing balance.
    """
    bal_qs = DailyOnlineBalance.objects.filter(date__lt=target_date)
    exp_qs = OnlineExpense.active_objects.filter(date__lt=target_date)
    inc_qs = OnlineIncome.active_objects.filter(date__lt=target_date)
    if business is not None:
        bal_qs = bal_qs.filter(business=business)
        exp_qs = exp_qs.filter(business=business)
        inc_qs = inc_qs.filter(business=business)

    candidate_dates = []
    for qs in (bal_qs, exp_qs, inc_qs):
        d = qs.order_by("-date").values_list("date", flat=True).first()
        if d:
            candidate_dates.append(d)

    if not candidate_dates:
        return {
            "has_previous": False,
            "previous_date": None,
            "previous_closing_balance": None,
        }

    latest_prior_date = max(candidate_dates)
    prior_summary = calculate_daily_online_summary(latest_prior_date, business=business)
    return {
        "has_previous": True,
        "previous_date": latest_prior_date,
        "previous_closing_balance": prior_summary["online_closing_balance"],
    }


def compute_online_totals(
    *,
    total_online_expense: Decimal,
    total_online_income: Decimal,
    online_opening_balance: Decimal,
) -> dict:
    """
    Single source of truth for Online Payments arithmetic:
      Total Online Payment Income = Total Online Expense + Total Online Income (gross volume)
      Online Net Movement         = Total Online Income - Total Online Expense
      Online Closing Balance      = Online Opening Balance + Online Net Movement
    """
    exp = quantize_money(total_online_expense)
    inc = quantize_money(total_online_income)
    opening = quantize_money(online_opening_balance)
    gross_volume = quantize_money(exp + inc)
    net_movement = quantize_money(inc - exp)
    closing = quantize_money(opening + net_movement)
    return {
        "total_online_expense": exp,
        "total_online_income": inc,
        "total_online_payment_income": gross_volume,
        "online_net_movement": net_movement,
        "online_opening_balance": opening,
        "online_closing_balance": closing,
    }


def calculate_daily_online_summary(target_date: date_cls, *, business=None) -> dict:
    """
    Single source of truth for daily Online Payments calculations (scoped by business).
    """
    exp_qs = OnlineExpense.active_objects.select_related("category", "created_by").filter(
        date=target_date
    )
    inc_qs = OnlineIncome.active_objects.select_related("income_source", "created_by").filter(
        date=target_date
    )
    open_qs = DailyOnlineBalance.objects.filter(date=target_date)

    if business is not None:
        exp_qs = exp_qs.filter(business=business)
        inc_qs = inc_qs.filter(business=business)
        open_qs = open_qs.filter(business=business)

    expenses = list(exp_qs.order_by("created_at", "id"))
    incomes = list(inc_qs.order_by("created_at", "id"))

    raw_expense_total = sum((exp.amount for exp in expenses), ZERO)
    raw_income_total = sum((inc.amount for inc in incomes), ZERO)

    opening_record = open_qs.only("id", "opening_balance", "note").first()
    is_opening_balance_set = opening_record is not None
    opening_balance_assumption = (
        ""
        if is_opening_balance_set
        else "Opening online balance was not explicitly recorded for this date; assumed 0.00."
    )

    totals = compute_online_totals(
        total_online_expense=raw_expense_total,
        total_online_income=raw_income_total,
        online_opening_balance=opening_record.opening_balance if opening_record else ZERO,
    )

    expense_items = [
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

    income_items = [
        {
            "id": inc.id,
            "date": inc.date,
            "income_source_id": inc.income_source_id,
            "income_source_name": inc.income_source.name,
            "amount": quantize_money(inc.amount),
            "note": inc.note,
            "created_by": inc.created_by.username if inc.created_by else "",
            "created_at": inc.created_at,
        }
        for inc in incomes
    ]

    return {
        "date": target_date,
        "account_name": "Online Payments",
        "expenses": expense_items,
        "expense_count": len(expense_items),
        "total_online_expense": totals["total_online_expense"],
        "incomes": income_items,
        "income_count": len(income_items),
        "total_online_income": totals["total_online_income"],
        "total_online_payment_income": totals["total_online_payment_income"],
        "total_online_payment_income_note": (
            "Gross online transaction volume (Online Expenses + Online Income); "
            "distinct from actual Online Closing Balance."
        ),
        "online_net_movement": totals["online_net_movement"],
        "online_opening_balance": totals["online_opening_balance"],
        "is_opening_balance_set": is_opening_balance_set,
        "opening_balance_id": opening_record.id if opening_record else None,
        "opening_balance_note": opening_record.note if opening_record else "",
        "opening_balance_assumption": opening_balance_assumption,
        "online_closing_balance": totals["online_closing_balance"],
    }
