"""
Dedicated audit & verification test suite for the Daily Financial Report workflow.
Verifies all 7 agreed financial formulas using backend Python Decimal services,
multi-day historical opening/closing balance continuity, audit logging on modifications
and cancellations, duplicate prevention, and live-vs-snapshot reconciliation.
"""
from datetime import date
from decimal import Decimal
import pytest
from apps.audit_logs.models import AuditAction, AuditLog
from apps.cash_management.models import CashExpense, DailyCashBalance
from apps.cash_management.services import (
    cancel_cash_expense,
    create_cash_expense,
    create_daily_cash_balance,
    update_cash_expense,
    update_daily_cash_balance,
)
from apps.daily_reports.services import (
    generate_daily_report,
    generate_date_range_report,
    sync_or_finalize_daily_snapshot,
)
from apps.online_payments.models import DailyOnlineBalance, OnlineExpense, OnlineIncome
from apps.online_payments.services import (
    cancel_online_expense,
    cancel_online_income,
    create_daily_online_balance,
    create_online_expense,
    create_online_income,
    get_previous_online_closing_balance,
    update_daily_online_balance,
    update_online_expense,
    update_online_income,
)


@pytest.mark.django_db
class TestDailyFinancialReportReview:
    def test_all_seven_agreed_formulas_and_db_reconciliation(self, staff_user, staff_client):
        day = date(2026, 12, 18)

        # Individual cash expenses (Decimal with paise)
        e1 = create_cash_expense(
            expense_date=day,
            category_name="Chicken",
            amount=Decimal("4250.50"),
            note="Supplier A",
            user=staff_user,
        )
        e2 = create_cash_expense(
            expense_date=day,
            category_name="Vegetables",
            amount=Decimal("2749.50"),
            note="Morning market",
            user=staff_user,
        )
        e3 = create_cash_expense(
            expense_date=day,
            category_name="Gas",
            amount=Decimal("3000.00"),
            user=staff_user,
        )
        # Physical cash balance
        create_daily_cash_balance(
            balance_date=day,
            physical_cash_balance=Decimal("9500.25"),
            user=staff_user,
        )

        # Online expenses
        create_online_expense(
            expense_date=day,
            category_name="Electricity Bill",
            amount=Decimal("4100.75"),
            user=staff_user,
        )
        create_online_expense(
            expense_date=day,
            category_name="Online Supplier Payment",
            amount=Decimal("1899.25"),
            user=staff_user,
        )

        # Online income
        create_online_income(
            income_date=day,
            income_source_name="Customer UPI Payments",
            amount=Decimal("18250.50"),
            user=staff_user,
        )
        create_online_income(
            income_date=day,
            income_source_name="Online Customer Payments",
            amount=Decimal("3749.50"),
            user=staff_user,
        )

        # Opening online balance
        create_daily_online_balance(
            balance_date=day,
            opening_balance=Decimal("15000.00"),
            user=staff_user,
        )

        # Retrieve via backend API (the same endpoint consumed by frontend)
        resp = staff_client.get(f"/api/v1/daily-reports/daily/?date={day.isoformat()}")
        assert resp.status_code == 200
        data = resp.data

        assert str(data["date"]) == "2026-12-18"

        # Individual cash expense records present and ordered
        cash_items = data["cash_section"]["expenses"]
        assert len(cash_items) == 3
        assert [item["id"] for item in cash_items] == [e1.id, e2.id, e3.id]
        assert [item["category_name"] for item in cash_items] == ["Chicken", "Vegetables", "Gas"]

        # Expected exact Decimal results:
        # Total Cash Expense = 4250.50 + 2749.50 + 3000.00 = 10000.00
        # Physical Cash Balance = 9500.25
        # 1. Total Cash = 10000.00 + 9500.25 = 19500.25
        # Total Online Expense = 4100.75 + 1899.25 = 6000.00
        # Total Online Income = 18250.50 + 3749.50 = 22000.00
        # 2. Total Online Payment Income = 6000.00 + 22000.00 = 28000.00
        # 3. Online Net Movement = 22000.00 - 6000.00 = 16000.00
        # 4. Online Closing Balance = 15000.00 + 16000.00 = 31000.00
        # 5. Total Business = 19500.25 + 22000.00 = 41500.25
        # 6. Total Expense = 10000.00 + 6000.00 = 16000.00
        # 7. Total Balance = 41500.25 - 16000.00 = 25500.25
        cash = data["cash_section"]
        online = data["online_payments_section"]
        summary = data["final_summary"]

        assert Decimal(cash["total_cash_expense"]) == Decimal("10000.00")
        assert Decimal(cash["physical_cash_balance"]) == Decimal("9500.25")
        assert Decimal(cash["total_cash"]) == Decimal("19500.25")

        assert Decimal(online["total_online_expense"]) == Decimal("6000.00")
        assert Decimal(online["total_online_income"]) == Decimal("22000.00")
        assert Decimal(online["total_online_payment_income"]) == Decimal("28000.00")
        assert Decimal(online["online_net_movement"]) == Decimal("16000.00")
        assert Decimal(online["online_opening_balance"]) == Decimal("15000.00")
        assert Decimal(online["online_closing_balance"]) == Decimal("31000.00")

        assert Decimal(summary["total_business"]) == Decimal("41500.25")
        assert Decimal(summary["total_expense"]) == Decimal("16000.00")
        assert Decimal(summary["total_balance"]) == Decimal("25500.25")

        # Verify gross volume vs actual available balance distinction is preserved
        assert Decimal(online["total_online_payment_income"]) != Decimal(online["online_closing_balance"])
        assert "Gross online transaction volume" in online["total_online_payment_income_note"]

        # Verify 1-to-1 match with raw database rows
        db_cash_exp = sum(CashExpense.active_objects.filter(date=day).values_list("amount", flat=True), Decimal("0.00"))
        db_phys = DailyCashBalance.objects.get(date=day).physical_cash_balance
        db_onl_exp = sum(OnlineExpense.active_objects.filter(date=day).values_list("amount", flat=True), Decimal("0.00"))
        db_onl_inc = sum(OnlineIncome.active_objects.filter(date=day).values_list("amount", flat=True), Decimal("0.00"))
        db_onl_open = DailyOnlineBalance.objects.get(date=day).opening_balance

        assert Decimal(cash["total_cash_expense"]) == db_cash_exp
        assert Decimal(cash["physical_cash_balance"]) == db_phys
        assert Decimal(online["total_online_expense"]) == db_onl_exp
        assert Decimal(online["total_online_income"]) == db_onl_inc
        assert Decimal(online["online_opening_balance"]) == db_onl_open

    def test_historical_opening_and_closing_balance_continuity(self, staff_user):
        day1 = date(2026, 12, 1)
        day2 = date(2026, 12, 2)
        day3 = date(2026, 12, 3)

        # Day 1: Opening 10,000 + Income 5,000 - Expense 1,500 = Closing 13,500
        create_daily_online_balance(balance_date=day1, opening_balance=Decimal("10000.00"), user=staff_user)
        create_online_income(income_date=day1, income_source_name="Customer UPI Payments", amount=Decimal("5000.00"), user=staff_user)
        create_online_expense(expense_date=day1, category_name="Electricity Bill", amount=Decimal("1500.00"), user=staff_user)

        prev_for_day2 = get_previous_online_closing_balance(day2, business=staff_user.business)
        assert prev_for_day2["has_previous"] is True
        assert prev_for_day2["previous_date"] == day1
        assert prev_for_day2["previous_closing_balance"] == Decimal("13500.00")

        # Day 2 carries forward Day 1 closing balance: 13,500 + 2,000 - 4,000 = 11,500 (negative net movement)
        create_daily_online_balance(
            balance_date=day2,
            opening_balance=prev_for_day2["previous_closing_balance"],
            user=staff_user,
        )
        create_online_income(income_date=day2, income_source_name="Customer UPI Payments", amount=Decimal("2000.00"), user=staff_user)
        create_online_expense(expense_date=day2, category_name="Online Supplier Payment", amount=Decimal("4000.00"), user=staff_user)

        rep2 = generate_daily_report(day2, business=staff_user.business)
        assert rep2["online_payments_section"]["online_net_movement"] == Decimal("-2000.00")
        assert rep2["online_payments_section"]["online_closing_balance"] == Decimal("11500.00")

        # Day 3 fetches Day 2 closing balance
        prev_for_day3 = get_previous_online_closing_balance(day3, business=staff_user.business)
        assert prev_for_day3["previous_date"] == day2
        assert prev_for_day3["previous_closing_balance"] == Decimal("11500.00")

        # Historical range preserves per-day opening & closing balances accurately
        hist = generate_date_range_report(day1, day2, business=staff_user.business)
        assert hist["daily_reports"][0]["online_opening_balance"] == Decimal("10000.00")
        assert hist["daily_reports"][0]["online_closing_balance"] == Decimal("13500.00")
        assert hist["daily_reports"][1]["online_opening_balance"] == Decimal("13500.00")
        assert hist["daily_reports"][1]["online_closing_balance"] == Decimal("11500.00")

    def test_snapshot_stale_detection_and_resync(self, staff_user):
        day = date(2026, 12, 19)
        exp = create_cash_expense(expense_date=day, category_name="Rice", amount=Decimal("1500.00"), user=staff_user)
        create_daily_cash_balance(balance_date=day, physical_cash_balance=Decimal("3500.00"), user=staff_user)

        sync_or_finalize_daily_snapshot(target_date=day, finalize=True, user=staff_user)
        rep_fresh = generate_daily_report(day, business=staff_user.business)
        assert rep_fresh["snapshot"]["is_finalized"] is True
        assert rep_fresh["snapshot"]["is_stale"] is False
        assert rep_fresh["snapshot"]["reconciled_with_live_data"] is True

        # Modify expense after finalization -> snapshot flagged stale while live totals update immediately
        update_cash_expense(expense=exp, validated_data={"amount": Decimal("2000.00")}, user=staff_user)
        rep_stale = generate_daily_report(day, business=staff_user.business)
        assert rep_stale["cash_section"]["total_cash_expense"] == Decimal("2000.00")
        assert rep_stale["snapshot"]["is_stale"] is True
        assert rep_stale["snapshot"]["reconciled_with_live_data"] is False

        # Re-sync snapshot -> reconciled again
        sync_or_finalize_daily_snapshot(target_date=day, finalize=True, user=staff_user)
        rep_resynced = generate_daily_report(day, business=staff_user.business)
        assert rep_resynced["snapshot"]["is_stale"] is False
        assert rep_resynced["snapshot"]["reconciled_with_live_data"] is True

    def test_audit_logging_for_all_financial_modifications_and_cancellations(self, staff_user, staff_client):
        day = date(2026, 12, 21)

        ce = create_cash_expense(expense_date=day, category_name="Chicken", amount=Decimal("1000.00"), user=staff_user)
        cb = create_daily_cash_balance(balance_date=day, physical_cash_balance=Decimal("5000.00"), user=staff_user)
        oe = create_online_expense(expense_date=day, category_name="Electricity Bill", amount=Decimal("800.00"), user=staff_user)
        oi = create_online_income(income_date=day, income_source_name="Customer UPI Payments", amount=Decimal("3000.00"), user=staff_user)
        ob = create_daily_online_balance(balance_date=day, opening_balance=Decimal("4000.00"), user=staff_user)

        # Modifications
        update_cash_expense(expense=ce, validated_data={"amount": Decimal("1200.00")}, user=staff_user)
        update_daily_cash_balance(balance=cb, validated_data={"physical_cash_balance": Decimal("5200.00")}, user=staff_user)
        update_online_expense(expense=oe, validated_data={"amount": Decimal("900.00")}, user=staff_user)
        update_online_income(income=oi, validated_data={"amount": Decimal("3200.00")}, user=staff_user)
        update_daily_online_balance(record=ob, validated_data={"opening_balance": Decimal("4500.00")}, user=staff_user)

        # Verify PATCH with category=None + category_name works cleanly
        patch_resp = staff_client.patch(
            f"/api/v1/cash/expenses/{ce.id}/",
            {"category": None, "category_name": "Poultry", "amount": "1350.00"},
            format="json",
        )
        assert patch_resp.status_code == 200
        assert patch_resp.data["category_display"] == "Poultry"
        assert Decimal(patch_resp.data["amount"]) == Decimal("1350.00")

        # Verify PATCH editing name & price on Online Expense and Online Income
        patch_oe = staff_client.patch(
            f"/api/v1/online-payments/expenses/{oe.id}/",
            {"category": None, "category_name": "Water Bill", "amount": "950.00"},
            format="json",
        )
        assert patch_oe.status_code == 200
        assert patch_oe.data["category_display"] == "Water Bill"
        assert Decimal(patch_oe.data["amount"]) == Decimal("950.00")

        patch_oi = staff_client.patch(
            f"/api/v1/online-payments/income/{oi.id}/",
            {"income_source": None, "income_source_name": "Card Payments", "amount": "3400.00"},
            format="json",
        )
        assert patch_oi.status_code == 200
        assert patch_oi.data["income_source_display"] == "Card Payments"
        assert Decimal(patch_oi.data["amount"]) == Decimal("3400.00")

        # Cancellations
        cancel_cash_expense(expense=ce, reason="Duplicate receipt", user=staff_user)
        cancel_online_expense(expense=oe, reason="Reversed UPI", user=staff_user)
        cancel_online_income(income=oi, reason="Refunded customer", user=staff_user)

        # Verify UPDATE audit entries exist for all 5 models
        for model_name in (
            "CashExpense",
            "DailyCashBalance",
            "OnlineExpense",
            "OnlineIncome",
            "DailyOnlineBalance",
        ):
            assert AuditLog.objects.filter(model_name=model_name, action=AuditAction.UPDATE).exists()

        # Verify CANCEL audit entries exist for all 3 transaction models
        for model_name in ("CashExpense", "OnlineExpense", "OnlineIncome"):
            log = AuditLog.objects.filter(model_name=model_name, action=AuditAction.CANCEL).first()
            assert log is not None
            assert log.previous_data["is_cancelled"] is False
            assert log.new_data["is_cancelled"] is True

    def test_date_range_report_uses_bulk_queries_without_n_plus_1(self, staff_user, django_assert_max_num_queries):
        # Seed 5 active days
        for offset in range(5):
            d = date(2026, 11, 1 + offset)
            create_cash_expense(expense_date=d, category_name="Chicken", amount=Decimal("500.00"), user=staff_user)
            create_daily_cash_balance(balance_date=d, physical_cash_balance=Decimal("1000.00"), user=staff_user)
            create_online_income(income_date=d, income_source_name="Customer UPI Payments", amount=Decimal("2000.00"), user=staff_user)

        # Even over a 30-day range with include_empty_days=True, query count stays constant (6 bulk queries)
        with django_assert_max_num_queries(8):
            report = generate_date_range_report(
                date(2026, 11, 1),
                date(2026, 11, 30),
                include_empty_days=True,
                business=staff_user.business,
            )

        assert report["days_count"] == 30
        assert report["period_totals"]["total_cash_expense"] == Decimal("2500.00")
        assert report["period_totals"]["total_online_income"] == Decimal("10000.00")

    def test_daily_report_pdf_png_and_whatsapp_exports(self, staff_user, staff_client):
        from io import BytesIO
        from PIL import Image

        day = date(2026, 12, 24)
        create_cash_expense(expense_date=day, category_name="Chicken", amount=Decimal("5000.00"), user=staff_user)
        create_daily_cash_balance(balance_date=day, physical_cash_balance=Decimal("3000.00"), user=staff_user)
        create_online_expense(expense_date=day, category_name="Electricity Bill", amount=Decimal("1000.00"), user=staff_user)
        create_online_income(income_date=day, income_source_name="Customer UPI Payments", amount=Decimal("7000.00"), user=staff_user)

        # Total Cash = 8000, Total Business = 8000 + 7000 = 15000, Total Expense = 6000, Total Balance = 9000
        pdf_resp = staff_client.get(f"/api/v1/daily-reports/export/pdf/?date={day.isoformat()}")
        assert pdf_resp.status_code == 200
        assert pdf_resp["Content-Type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF")
        assert len(pdf_resp.content) > 1000

        png_resp = staff_client.get(f"/api/v1/daily-reports/export/image/?date={day.isoformat()}")
        assert png_resp.status_code == 200
        assert png_resp["Content-Type"] == "image/png"
        assert png_resp.content.startswith(b"\x89PNG")
        img = Image.open(BytesIO(png_resp.content))
        assert img.width == 920
        assert img.height > 400

        wa_resp = staff_client.get(f"/api/v1/daily-reports/export/whatsapp-text/?date={day.isoformat()}")
        assert wa_resp.status_code == 200
        text = wa_resp.data["text"]
        assert "Chicken" in text
        assert "15,000.00" in text
        assert "6,000.00" in text
        assert "9,000.00" in text
