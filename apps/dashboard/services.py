"""Dashboard aggregation services built atop daily_reports (tenant-scoped)."""
from calendar import monthrange
from datetime import date as date_cls, timedelta
from decimal import Decimal
from django.db.models import Count, Sum
from apps.cash_management.models import CashExpense
from apps.core.validators import ZERO, quantize_money
from apps.daily_reports.services import generate_daily_report, generate_date_range_report
from apps.online_payments.models import OnlineExpense, OnlineIncome


def get_expense_breakdown(
    start_date: date_cls, end_date: date_cls, *, business=None
) -> list[dict]:
    """Combine Cash and Online expenses by reusable ExpenseCategory over a date range."""
    combined: dict[int, dict] = {}

    cash_qs = CashExpense.active_objects.filter(date__range=(start_date, end_date))
    online_qs = OnlineExpense.active_objects.filter(date__range=(start_date, end_date))
    if business is not None:
        cash_qs = cash_qs.filter(business=business)
        online_qs = online_qs.filter(business=business)

    cash_rows = cash_qs.values("category_id", "category__name").annotate(
        total=Sum("amount"), count=Count("id")
    )
    for row in cash_rows:
        cat_id = row["category_id"]
        combined[cat_id] = {
            "category_id": cat_id,
            "category_name": row["category__name"],
            "cash_amount": quantize_money(row["total"] or ZERO),
            "online_amount": ZERO,
            "total_amount": quantize_money(row["total"] or ZERO),
            "transaction_count": row["count"],
        }

    online_rows = online_qs.values("category_id", "category__name").annotate(
        total=Sum("amount"), count=Count("id")
    )
    for row in online_rows:
        cat_id = row["category_id"]
        online_amt = quantize_money(row["total"] or ZERO)
        if cat_id in combined:
            combined[cat_id]["online_amount"] = online_amt
            combined[cat_id]["total_amount"] = quantize_money(
                combined[cat_id]["cash_amount"] + online_amt
            )
            combined[cat_id]["transaction_count"] += row["count"]
        else:
            combined[cat_id] = {
                "category_id": cat_id,
                "category_name": row["category__name"],
                "cash_amount": ZERO,
                "online_amount": online_amt,
                "total_amount": online_amt,
                "transaction_count": row["count"],
            }

    return sorted(combined.values(), key=lambda x: x["total_amount"], reverse=True)


def get_income_breakdown(
    start_date: date_cls, end_date: date_cls, *, business=None
) -> list[dict]:
    """Aggregate Online Payments income by reusable IncomeCategory over a date range."""
    inc_qs = OnlineIncome.active_objects.filter(date__range=(start_date, end_date))
    if business is not None:
        inc_qs = inc_qs.filter(business=business)
    rows = (
        inc_qs.values("income_source_id", "income_source__name")
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("-total")
    )
    return [
        {
            "income_source_id": row["income_source_id"],
            "income_source_name": row["income_source__name"],
            "total_amount": quantize_money(row["total"] or ZERO),
            "transaction_count": row["count"],
        }
        for row in rows
    ]


def get_monthly_summary(year: int, month: int, *, business=None) -> dict:
    """Compute monthly business summary by delegating to generate_date_range_report."""
    _, last_day = monthrange(year, month)
    start_date = date_cls(year, month, 1)
    end_date = date_cls(year, month, last_day)
    range_report = generate_date_range_report(
        start_date, end_date, include_empty_days=False, business=business
    )

    days_active = range_report["days_count"]
    total_business = range_report["period_totals"]["total_business"]
    avg_daily_business = (
        quantize_money(total_business / Decimal(days_active)) if days_active > 0 else ZERO
    )

    return {
        "month": f"{year:04d}-{month:02d}",
        "start_date": start_date,
        "end_date": end_date,
        "active_days": days_active,
        "average_daily_business": avg_daily_business,
        "period_totals": range_report["period_totals"],
        "latest_balances": range_report["latest_balances"],
        "expense_breakdown": get_expense_breakdown(start_date, end_date, business=business),
        "income_breakdown": get_income_breakdown(start_date, end_date, business=business),
    }


def get_dashboard_overview(
    target_date: date_cls,
    *,
    history_days: int = 14,
    year: int | None = None,
    month: int | None = None,
    business=None,
) -> dict:
    history_days = max(1, min(history_days, 90))
    today_report = generate_daily_report(target_date, business=business)
    cash = today_report["cash_section"]
    online = today_report["online_payments_section"]
    summary = today_report["final_summary"]

    hist_start = target_date - timedelta(days=history_days - 1)
    history_range = generate_date_range_report(
        hist_start, target_date, include_empty_days=True, business=business
    )

    summary_year = year or target_date.year
    summary_month = month or target_date.month
    monthly = get_monthly_summary(summary_year, summary_month, business=business)

    return {
        "date": target_date,
        "today": {
            "total_business": summary["total_business"],
            "total_cash_expense": cash["total_cash_expense"],
            "total_online_expense": online["total_online_expense"],
            "total_online_income": online["total_online_income"],
            "total_online_payment_income": online["total_online_payment_income"],
            "total_cash": cash["total_cash"],
            "physical_cash_balance": cash["physical_cash_balance"],
            "is_cash_balance_entered": cash["is_cash_balance_entered"],
            "online_opening_balance": online["online_opening_balance"],
            "is_opening_balance_set": online["is_opening_balance_set"],
            "online_closing_balance": online["online_closing_balance"],
            "total_expense": summary["total_expense"],
            "total_balance": summary["total_balance"],
        },
        "daily_history": history_range["daily_reports"],
        "monthly_summary": {
            "month": monthly["month"],
            "active_days": monthly["active_days"],
            "average_daily_business": monthly["average_daily_business"],
            "period_totals": monthly["period_totals"],
            "latest_balances": monthly["latest_balances"],
        },
        "expense_breakdown": monthly["expense_breakdown"],
        "income_breakdown": monthly["income_breakdown"],
    }
