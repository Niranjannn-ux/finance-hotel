"""
Comprehensive tests for Cash Management, Online Payments, Daily Reports,
Dashboard calculations, Decimal accuracy, soft cancellation, and audit trails.
"""
from datetime import date
from decimal import Decimal
import pytest
from django.core.exceptions import ValidationError
from apps.audit_logs.models import AuditAction, AuditLog
from apps.cash_management.services import (
    calculate_daily_cash_summary,
    cancel_cash_expense,
    create_cash_expense,
    create_daily_cash_balance,
    update_cash_expense,
)
from apps.core.validators import to_decimal
from apps.daily_reports.services import (
    create_daily_report_snapshot,
    generate_daily_report,
    generate_date_range_report,
)
from apps.dashboard.services import get_dashboard_overview
from apps.expense_categories.models import ExpenseCategory, ExpenseCategoryType
from apps.expense_categories.services import get_or_create_expense_category
from apps.online_payments.services import (
    calculate_daily_online_summary,
    cancel_online_income,
    create_daily_online_balance,
    create_online_expense,
    create_online_income,
)


@pytest.mark.django_db
class TestFinancialCalculations:
    def test_cash_calculation_example_from_specification(self, staff_user):
        """
        Verify canonical cash example:
          Cash expenses = ₹12,000
          Physical cash balance = ₹8,000
          Total Cash = ₹20,000
        """
        day = date(2026, 12, 10)
        create_cash_expense(
            expense_date=day,
            category_name="Chicken",
            amount=Decimal("5000.00"),
            note="Morning poultry purchase",
            user=staff_user,
        )
        create_cash_expense(
            expense_date=day,
            category_name="Vegetables",
            amount=Decimal("3000.00"),
            user=staff_user,
        )
        create_cash_expense(
            expense_date=day,
            category_name="Groceries",
            amount=Decimal("4000.00"),
            user=staff_user,
        )
        create_daily_cash_balance(
            balance_date=day,
            physical_cash_balance=Decimal("8000.00"),
            note="Evening physical count",
            user=staff_user,
        )

        summary = calculate_daily_cash_summary(day, business=staff_user.business)
        assert summary["total_cash_expense"] == Decimal("12000.00")
        assert summary["physical_cash_balance"] == Decimal("8000.00")
        assert summary["is_cash_balance_entered"] is True
        assert summary["total_cash"] == Decimal("20000.00")
        assert isinstance(summary["total_cash"], Decimal)

    def test_online_payments_and_consolidated_daily_report(self, staff_user):
        """
        Verify complete daily financial calculation with sample values:
          Cash expenses = 12,000.00
          Physical cash balance = 8,000.00
          -> Total Cash = 20,000.00

          Online expenses = 3,500.00 (Supplier 2,000 + Electricity 1,500)
          Online income = 15,000.00 (Customer UPI 12,500.50 + Card/Online 2,499.50)
          -> Total Online Payment Income = 18,500.00 (gross volume)
          -> Online Net Movement = 11,500.00
          Online Opening Balance = 25,000.00
          -> Online Closing Balance = 25,000 + 15,000 - 3,500 = 36,500.00

          Final Summary:
          -> Total Business = 20,000.00 + 15,000.00 = 35,000.00
          -> Total Expense  = 12,000.00 + 3,500.00  = 15,500.00
          -> Total Balance  = 35,000.00 - 15,500.00 = 19,500.00
        """
        day = date(2026, 12, 11)
        create_cash_expense(
            expense_date=day, category_name="Groceries", amount=Decimal("12000.00"), user=staff_user
        )
        create_daily_cash_balance(
            balance_date=day, physical_cash_balance=Decimal("8000.00"), user=staff_user
        )

        create_online_expense(
            expense_date=day,
            category_name="Online Supplier Payment",
            amount=Decimal("2000.00"),
            user=staff_user,
        )
        create_online_expense(
            expense_date=day,
            category_name="Electricity Bill",
            amount=Decimal("1500.00"),
            user=staff_user,
        )
        create_online_income(
            income_date=day,
            income_source_name="Customer UPI Payments",
            amount=Decimal("12500.50"),
            user=staff_user,
        )
        create_online_income(
            income_date=day,
            income_source_name="Online Customer Payments",
            amount=Decimal("2499.50"),
            user=staff_user,
        )
        create_daily_online_balance(
            balance_date=day,
            opening_balance=Decimal("25000.00"),
            user=staff_user,
        )

        report = generate_daily_report(day, business=staff_user.business)
        cash = report["cash_section"]
        online = report["online_payments_section"]
        summary = report["final_summary"]

        assert online["account_name"] == "Online Payments"
        assert cash["total_cash_expense"] == Decimal("12000.00")
        assert cash["physical_cash_balance"] == Decimal("8000.00")
        assert cash["total_cash"] == Decimal("20000.00")

        assert online["total_online_expense"] == Decimal("3500.00")
        assert online["total_online_income"] == Decimal("15000.00")
        assert online["total_online_payment_income"] == Decimal("18500.00")
        assert online["online_net_movement"] == Decimal("11500.00")
        assert online["online_opening_balance"] == Decimal("25000.00")
        assert online["is_opening_balance_set"] is True
        assert online["opening_balance_assumption"] == ""
        assert online["online_closing_balance"] == Decimal("36500.00")

        assert summary["total_business"] == Decimal("35000.00")
        assert summary["total_expense"] == Decimal("15500.00")
        assert summary["total_balance"] == Decimal("19500.00")

    def test_online_opening_balance_zero_assumption_is_explicit(self, staff_user):
        day = date(2026, 12, 12)
        create_online_income(
            income_date=day,
            income_source_name="Customer UPI Payments",
            amount=Decimal("5000.00"),
            user=staff_user,
        )
        create_online_expense(
            expense_date=day,
            category_name="Electricity Bill",
            amount=Decimal("1200.00"),
            user=staff_user,
        )

        online = calculate_daily_online_summary(day, business=staff_user.business)
        assert online["is_opening_balance_set"] is False
        assert online["online_opening_balance"] == Decimal("0.00")
        assert "assumed 0.00" in online["opening_balance_assumption"]
        assert online["online_closing_balance"] == Decimal("3800.00")

    def test_reusable_categories_deduplicate_case_insensitively(self, staff_user):
        cat1, created1 = get_or_create_expense_category(
            name="  Staff   Salary ", category_type=ExpenseCategoryType.CASH, user=staff_user
        )
        cat2, created2 = get_or_create_expense_category(
            name="staff salary", category_type=ExpenseCategoryType.ONLINE, user=staff_user
        )

        assert created1 is True
        assert created2 is False
        assert cat1.pk == cat2.pk
        assert cat2.name == "Staff Salary"
        # Promoted to BOTH when reused across cash and online
        assert cat2.category_type == ExpenseCategoryType.BOTH
        assert ExpenseCategory.objects.count() == 1

    def test_invalid_amounts_and_floats_rejected(self, staff_user):
        day = date(2026, 12, 13)
        with pytest.raises(ValidationError):
            to_decimal(100.5)  # float disallowed
        with pytest.raises(ValidationError):
            create_cash_expense(
                expense_date=day, category_name="Gas", amount=Decimal("-50.00"), user=staff_user
            )
        with pytest.raises(ValidationError):
            create_cash_expense(
                expense_date=day, category_name="Gas", amount=Decimal("0.00"), user=staff_user
            )
        with pytest.raises(ValidationError):
            create_daily_cash_balance(
                balance_date=day, physical_cash_balance=Decimal("-1.00"), user=staff_user
            )

    def test_duplicate_daily_records_prevented(self, staff_user):
        day = date(2026, 12, 14)
        create_daily_cash_balance(
            balance_date=day, physical_cash_balance=Decimal("5000.00"), user=staff_user
        )
        with pytest.raises(ValueError, match="already exists"):
            create_daily_cash_balance(
                balance_date=day, physical_cash_balance=Decimal("6000.00"), user=staff_user
            )

        create_daily_online_balance(
            balance_date=day, opening_balance=Decimal("10000.00"), user=staff_user
        )
        with pytest.raises(ValueError, match="already exists"):
            create_daily_online_balance(
                balance_date=day, opening_balance=Decimal("12000.00"), user=staff_user
            )

        create_daily_report_snapshot(target_date=day, user=staff_user)
        with pytest.raises(ValueError, match="already exists"):
            create_daily_report_snapshot(target_date=day, user=staff_user)

    def test_soft_cancellation_excludes_from_totals_and_writes_audit_logs(self, staff_user):
        day = date(2026, 12, 15)
        e1 = create_cash_expense(
            expense_date=day, category_name="Rice", amount=Decimal("2000.00"), user=staff_user
        )
        e2 = create_cash_expense(
            expense_date=day, category_name="Gas", amount=Decimal("1000.00"), user=staff_user
        )
        update_cash_expense(
            expense=e1, validated_data={"amount": Decimal("2500.00")}, user=staff_user
        )
        cancel_cash_expense(expense=e2, reason="Entered by mistake", user=staff_user)

        inc = create_online_income(
            income_date=day,
            income_source_name="Customer UPI Payments",
            amount=Decimal("4000.00"),
            user=staff_user,
        )
        cancel_online_income(income=inc, reason="Duplicate entry", user=staff_user)

        report = generate_daily_report(day, business=staff_user.business)
        assert report["cash_section"]["total_cash_expense"] == Decimal("2500.00")
        assert report["online_payments_section"]["total_online_income"] == Decimal("0.00")

        # Verify audit log captured UPDATE with before/after values and CANCEL
        update_log = AuditLog.objects.filter(
            model_name="CashExpense", object_id=str(e1.pk), action=AuditAction.UPDATE
        ).first()
        assert update_log is not None
        assert update_log.previous_data["amount"] == "2000.00"
        assert update_log.new_data["amount"] == "2500.00"

        cancel_log = AuditLog.objects.filter(
            model_name="CashExpense", object_id=str(e2.pk), action=AuditAction.CANCEL
        ).first()
        assert cancel_log is not None
        assert cancel_log.reason == "Entered by mistake"

    def test_date_range_report_and_dashboard_do_not_sum_point_in_time_balances(self, staff_user):
        day1 = date(2026, 12, 16)
        day2 = date(2026, 12, 17)

        create_cash_expense(
            expense_date=day1, category_name="Chicken", amount=Decimal("1000.00"), user=staff_user
        )
        create_daily_cash_balance(
            balance_date=day1, physical_cash_balance=Decimal("4000.00"), user=staff_user
        )
        create_daily_online_balance(
            balance_date=day1, opening_balance=Decimal("10000.00"), user=staff_user
        )
        create_online_income(
            income_date=day1,
            income_source_name="Customer UPI Payments",
            amount=Decimal("2000.00"),
            user=staff_user,
        )

        create_cash_expense(
            expense_date=day2, category_name="Chicken", amount=Decimal("1500.00"), user=staff_user
        )
        create_daily_cash_balance(
            balance_date=day2, physical_cash_balance=Decimal("3500.00"), user=staff_user
        )
        create_daily_online_balance(
            balance_date=day2, opening_balance=Decimal("12000.00"), user=staff_user
        )
        create_online_income(
            income_date=day2,
            income_source_name="Customer UPI Payments",
            amount=Decimal("3000.00"),
            user=staff_user,
        )

        range_report = generate_date_range_report(day1, day2, business=staff_user.business)
        assert range_report["days_count"] == 2
        assert range_report["period_totals"]["total_cash_expense"] == Decimal("2500.00")
        assert range_report["period_totals"]["total_online_income"] == Decimal("5000.00")
        # Latest balances come from day2 (Total Business 8000 - Total Expense 1500 = 6500), NOT summed across day1+day2
        assert range_report["latest_balances"]["as_of_date"] == day2
        assert range_report["latest_balances"]["physical_cash_balance"] == Decimal("3500.00")
        assert range_report["latest_balances"]["online_closing_balance"] == Decimal("15000.00")
        assert range_report["latest_balances"]["total_balance"] == Decimal("6500.00")

        dashboard = get_dashboard_overview(
            target_date=day2, history_days=7, year=2026, month=12, business=staff_user.business
        )
        assert dashboard["today"]["total_balance"] == Decimal("6500.00")
        assert dashboard["monthly_summary"]["active_days"] == 2
        assert dashboard["expense_breakdown"][0]["category_name"] == "Chicken"
        assert dashboard["expense_breakdown"][0]["total_amount"] == Decimal("2500.00")
        assert dashboard["income_breakdown"][0]["income_source_name"] == "Customer UPI Payments"
        assert dashboard["income_breakdown"][0]["total_amount"] == Decimal("5000.00")
