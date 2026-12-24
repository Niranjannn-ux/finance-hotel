"""
Consolidated daily and date-range financial report services.
Delegates cash and online calculations to their dedicated service modules
so financial logic is never duplicated.
"""
from datetime import date as date_cls, timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from apps.cash_management.models import CashExpense, DailyCashBalance
from apps.cash_management.services import calculate_daily_cash_summary, compute_cash_totals
from apps.core.validators import ZERO, quantize_money
from apps.online_payments.models import DailyOnlineBalance, OnlineExpense, OnlineIncome
from apps.online_payments.services import calculate_daily_online_summary, compute_online_totals
from .models import DailyReportSnapshot


def compute_final_summary(*, cash_totals: dict, online_totals: dict) -> dict:
    """
    Single source of truth for consolidated final financial summary:
      Total Business = Total Cash + Total Online Income
      Total Expense  = Total Cash Expense + Total Online Expense
      Total Balance  = Total Business - Total Expense
    """
    total_business = quantize_money(
        cash_totals["total_cash"] + online_totals["total_online_income"]
    )
    total_expense = quantize_money(
        cash_totals["total_cash_expense"] + online_totals["total_online_expense"]
    )
    total_balance = quantize_money(total_business - total_expense)
    return {
        "total_business": total_business,
        "total_expense": total_expense,
        "total_balance": total_balance,
    }


def generate_daily_report(target_date: date_cls) -> dict:
    """
    Combine Cash Management and Online Payments summaries into the canonical Daily Financial Report.

    Definitions:
      Total Cash                  = Total Cash Expense + Physical Cash Balance
      Total Online Payment Income = Total Online Expense + Total Online Income  (gross volume)
      Online Net Movement         = Total Online Income - Total Online Expense
      Online Closing Balance      = Online Opening Balance + Online Net Movement

      Total Business              = Total Cash + Total Online Income
      Total Expense               = Total Cash Expense + Total Online Expense
      Total Balance               = Total Business - Total Expense
    """
    cash = calculate_daily_cash_summary(target_date)
    online = calculate_daily_online_summary(target_date)
    final_summary = compute_final_summary(cash_totals=cash, online_totals=online)
    total_business = final_summary["total_business"]
    total_expense = final_summary["total_expense"]
    total_balance = final_summary["total_balance"]

    snapshot = DailyReportSnapshot.objects.select_related("finalized_by").filter(
        date=target_date
    ).first()

    snapshot_is_stale = False
    if snapshot is not None:
        live_snapshot_values = {
            "total_cash_expense": cash["total_cash_expense"],
            "physical_cash_balance": cash["physical_cash_balance"],
            "total_cash": cash["total_cash"],
            "total_online_expense": online["total_online_expense"],
            "total_online_income": online["total_online_income"],
            "total_online_payment_income": online["total_online_payment_income"],
            "online_net_movement": online["online_net_movement"],
            "online_opening_balance": online["online_opening_balance"],
            "online_closing_balance": online["online_closing_balance"],
            "total_business": total_business,
            "total_expense": total_expense,
            "total_balance": total_balance,
        }
        snapshot_is_stale = any(
            quantize_money(getattr(snapshot, field)) != expected_val
            for field, expected_val in live_snapshot_values.items()
        )

    return {
        "date": target_date,
        "cash_section": {
            "expenses": cash["expenses"],
            "expense_count": cash["expense_count"],
            "total_cash_expense": cash["total_cash_expense"],
            "physical_cash_balance": cash["physical_cash_balance"],
            "is_cash_balance_entered": cash["is_cash_balance_entered"],
            "cash_balance_note": cash["cash_balance_note"],
            "total_cash": cash["total_cash"],
        },
        "online_payments_section": {
            "account_name": online["account_name"],
            "expenses": online["expenses"],
            "expense_count": online["expense_count"],
            "total_online_expense": online["total_online_expense"],
            "incomes": online["incomes"],
            "income_count": online["income_count"],
            "total_online_income": online["total_online_income"],
            "total_online_payment_income": online["total_online_payment_income"],
            "total_online_payment_income_note": online["total_online_payment_income_note"],
            "online_net_movement": online["online_net_movement"],
            "online_opening_balance": online["online_opening_balance"],
            "is_opening_balance_set": online["is_opening_balance_set"],
            "opening_balance_note": online["opening_balance_note"],
            "opening_balance_assumption": online["opening_balance_assumption"],
            "online_closing_balance": online["online_closing_balance"],
        },
        "final_summary": {
            "total_business": total_business,
            "total_expense": total_expense,
            "total_balance": total_balance,
        },
        "snapshot": {
            "exists": snapshot is not None,
            "id": snapshot.id if snapshot else None,
            "is_finalized": snapshot.is_finalized if snapshot else False,
            "is_stale": snapshot_is_stale,
            "reconciled_with_live_data": (not snapshot_is_stale) if snapshot else True,
            "finalized_at": snapshot.finalized_at if snapshot else None,
            "finalized_by": snapshot.finalized_by.username if (snapshot and snapshot.finalized_by) else "",
            "notes": snapshot.notes if snapshot else "",
        },
    }


def get_active_business_dates(start_date: date_cls, end_date: date_cls) -> list[date_cls]:
    """Return sorted distinct dates with any active financial transaction or balance entry."""
    dates = set()
    dates.update(
        CashExpense.active_objects.filter(date__range=(start_date, end_date)).values_list(
            "date", flat=True
        )
    )
    dates.update(
        DailyCashBalance.objects.filter(date__range=(start_date, end_date)).values_list(
            "date", flat=True
        )
    )
    dates.update(
        OnlineExpense.active_objects.filter(date__range=(start_date, end_date)).values_list(
            "date", flat=True
        )
    )
    dates.update(
        OnlineIncome.active_objects.filter(date__range=(start_date, end_date)).values_list(
            "date", flat=True
        )
    )
    dates.update(
        DailyOnlineBalance.objects.filter(date__range=(start_date, end_date)).values_list(
            "date", flat=True
        )
    )
    dates.update(
        DailyReportSnapshot.objects.filter(date__range=(start_date, end_date)).values_list(
            "date", flat=True
        )
    )
    return sorted(dates)


def generate_date_range_report(
    start_date: date_cls,
    end_date: date_cls,
    *,
    include_empty_days: bool = False,
) -> dict:
    """
    Generate a consolidated report over [start_date, end_date] using 6 bulk SQL queries
    (eliminating N+1 per-day queries) while reusing the exact canonical Decimal formula helpers.
    Sums period flow figures across days while reporting point-in-time closing balances
    from the latest active day rather than summing balances across dates.
    """
    if end_date < start_date:
        raise ValueError("end_date must be greater than or equal to start_date.")
    if (end_date - start_date).days > 366:
        raise ValueError("Date range cannot exceed 366 days.")

    cash_exp_by_date: dict[date_cls, Decimal] = {
        row["date"]: quantize_money(row["total"] or ZERO)
        for row in CashExpense.active_objects.filter(date__range=(start_date, end_date))
        .values("date")
        .annotate(total=Sum("amount"))
    }
    cash_bal_by_date: dict[date_cls, Decimal] = {
        d: quantize_money(val)
        for d, val in DailyCashBalance.objects.filter(date__range=(start_date, end_date)).values_list(
            "date", "physical_cash_balance"
        )
    }
    online_exp_by_date: dict[date_cls, Decimal] = {
        row["date"]: quantize_money(row["total"] or ZERO)
        for row in OnlineExpense.active_objects.filter(date__range=(start_date, end_date))
        .values("date")
        .annotate(total=Sum("amount"))
    }
    online_inc_by_date: dict[date_cls, Decimal] = {
        row["date"]: quantize_money(row["total"] or ZERO)
        for row in OnlineIncome.active_objects.filter(date__range=(start_date, end_date))
        .values("date")
        .annotate(total=Sum("amount"))
    }
    online_open_by_date: dict[date_cls, Decimal] = {
        d: quantize_money(val)
        for d, val in DailyOnlineBalance.objects.filter(
            date__range=(start_date, end_date)
        ).values_list("date", "opening_balance")
    }
    finalized_by_date: dict[date_cls, bool] = dict(
        DailyReportSnapshot.objects.filter(date__range=(start_date, end_date)).values_list(
            "date", "is_finalized"
        )
    )

    if include_empty_days:
        total_days = (end_date - start_date).days + 1
        target_dates = [start_date + timedelta(days=i) for i in range(total_days)]
    else:
        active_dates = (
            set(cash_exp_by_date.keys())
            | set(cash_bal_by_date.keys())
            | set(online_exp_by_date.keys())
            | set(online_inc_by_date.keys())
            | set(online_open_by_date.keys())
            | set(finalized_by_date.keys())
        )
        target_dates = sorted(active_dates)

    daily_reports = []
    sum_cash_expense = ZERO
    sum_total_cash = ZERO
    sum_online_expense = ZERO
    sum_online_income = ZERO
    sum_online_payment_income = ZERO
    sum_online_net_movement = ZERO
    sum_total_business = ZERO
    sum_total_expense = ZERO

    for d in target_dates:
        cash = compute_cash_totals(
            total_cash_expense=cash_exp_by_date.get(d, ZERO),
            physical_cash_balance=cash_bal_by_date.get(d, ZERO),
        )
        online = compute_online_totals(
            total_online_expense=online_exp_by_date.get(d, ZERO),
            total_online_income=online_inc_by_date.get(d, ZERO),
            online_opening_balance=online_open_by_date.get(d, ZERO),
        )
        summary = compute_final_summary(cash_totals=cash, online_totals=online)

        sum_cash_expense += cash["total_cash_expense"]
        sum_total_cash += cash["total_cash"]
        sum_online_expense += online["total_online_expense"]
        sum_online_income += online["total_online_income"]
        sum_online_payment_income += online["total_online_payment_income"]
        sum_online_net_movement += online["online_net_movement"]
        sum_total_business += summary["total_business"]
        sum_total_expense += summary["total_expense"]

        daily_reports.append(
            {
                "date": d,
                "total_cash_expense": cash["total_cash_expense"],
                "physical_cash_balance": cash["physical_cash_balance"],
                "total_cash": cash["total_cash"],
                "total_online_expense": online["total_online_expense"],
                "total_online_income": online["total_online_income"],
                "total_online_payment_income": online["total_online_payment_income"],
                "online_opening_balance": online["online_opening_balance"],
                "online_closing_balance": online["online_closing_balance"],
                "total_business": summary["total_business"],
                "total_expense": summary["total_expense"],
                "total_balance": summary["total_balance"],
                "is_finalized": finalized_by_date.get(d, False),
            }
        )

    latest_day = daily_reports[-1] if daily_reports else None

    return {
        "start_date": start_date,
        "end_date": end_date,
        "days_count": len(daily_reports),
        "daily_reports": daily_reports,
        "period_totals": {
            "total_cash_expense": quantize_money(sum_cash_expense),
            "total_cash": quantize_money(sum_total_cash),
            "total_online_expense": quantize_money(sum_online_expense),
            "total_online_income": quantize_money(sum_online_income),
            "total_online_payment_income": quantize_money(sum_online_payment_income),
            "online_net_movement": quantize_money(sum_online_net_movement),
            "total_business": quantize_money(sum_total_business),
            "total_expense": quantize_money(sum_total_expense),
        },
        "latest_balances": {
            "as_of_date": latest_day["date"] if latest_day else None,
            "physical_cash_balance": latest_day["physical_cash_balance"] if latest_day else ZERO,
            "online_closing_balance": latest_day["online_closing_balance"] if latest_day else ZERO,
            "total_balance": latest_day["total_balance"] if latest_day else ZERO,
        },
    }


def _snapshot_fields_from_report(report: dict) -> dict:
    cash = report["cash_section"]
    online = report["online_payments_section"]
    summary = report["final_summary"]
    return {
        "total_cash_expense": cash["total_cash_expense"],
        "physical_cash_balance": cash["physical_cash_balance"],
        "total_cash": cash["total_cash"],
        "total_online_expense": online["total_online_expense"],
        "total_online_income": online["total_online_income"],
        "total_online_payment_income": online["total_online_payment_income"],
        "online_net_movement": online["online_net_movement"],
        "online_opening_balance": online["online_opening_balance"],
        "online_closing_balance": online["online_closing_balance"],
        "total_business": summary["total_business"],
        "total_expense": summary["total_expense"],
        "total_balance": summary["total_balance"],
    }


@transaction.atomic
def create_daily_report_snapshot(
    *,
    target_date: date_cls,
    notes: str = "",
    finalize: bool = False,
    user=None,
    ip_address: str | None = None,
) -> DailyReportSnapshot:
    if DailyReportSnapshot.objects.filter(date=target_date).exists():
        raise ValueError(f"A daily report snapshot for {target_date.isoformat()} already exists.")

    report = generate_daily_report(target_date)
    fields = _snapshot_fields_from_report(report)
    snapshot = DailyReportSnapshot.objects.create(
        date=target_date,
        notes=notes or "",
        is_finalized=finalize,
        finalized_at=timezone.now() if finalize else None,
        finalized_by=user if finalize else None,
        created_by=user,
        updated_by=user,
        **fields,
    )
    record_audit_log(
        model_name="DailyReportSnapshot",
        object_id=snapshot.pk,
        action=AuditAction.FINALIZE if finalize else AuditAction.CREATE,
        user=user,
        new_data={"date": target_date, "is_finalized": finalize, **fields},
        reason=notes or "Daily report snapshot created",
        ip_address=ip_address,
    )
    return snapshot


@transaction.atomic
def sync_or_finalize_daily_snapshot(
    *,
    target_date: date_cls,
    notes: str = "",
    finalize: bool = True,
    user=None,
    ip_address: str | None = None,
) -> tuple[DailyReportSnapshot, bool]:
    existing = DailyReportSnapshot.objects.filter(date=target_date).first()
    if not existing:
        created = create_daily_report_snapshot(
            target_date=target_date,
            notes=notes,
            finalize=finalize,
            user=user,
            ip_address=ip_address,
        )
        return created, True

    previous = {
        "total_business": existing.total_business,
        "total_expense": existing.total_expense,
        "total_balance": existing.total_balance,
        "is_finalized": existing.is_finalized,
    }
    report = generate_daily_report(target_date)
    fields = _snapshot_fields_from_report(report)
    for k, v in fields.items():
        setattr(existing, k, v)
    if notes:
        existing.notes = notes
    if finalize:
        existing.is_finalized = True
        existing.finalized_at = timezone.now()
        existing.finalized_by = user
    existing.updated_by = user
    existing.save()

    record_audit_log(
        model_name="DailyReportSnapshot",
        object_id=existing.pk,
        action=AuditAction.FINALIZE if finalize else AuditAction.UPDATE,
        user=user,
        previous_data=previous,
        new_data={"date": target_date, "is_finalized": existing.is_finalized, **fields},
        reason=notes or "Daily report snapshot updated",
        ip_address=ip_address,
    )
    return existing, False
