"""API integration tests for JWT auth, permissions, transactions, reports, and thermal printing."""
import base64
from datetime import date
from decimal import Decimal
import pytest
from apps.cash_management.models import CashExpense


@pytest.mark.django_db
class TestAuthenticationAndPermissions:
    def test_jwt_login_me_refresh_and_logout_blacklist(self, api_client, staff_user):
        # Unauthenticated blocked
        resp = api_client.get("/api/v1/cash/expenses/")
        assert resp.status_code == 401

        # Login
        login_resp = api_client.post(
            "/api/v1/accounts/login/",
            {"username": "front_staff", "password": "StaffStrongPass!123"},
            format="json",
        )
        assert login_resp.status_code == 200
        access = login_resp.data["access"]
        refresh = login_resp.data["refresh"]
        assert login_resp.data["user"]["role"] == "STAFF"

        # Authenticated /me/
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        me_resp = api_client.get("/api/v1/accounts/me/")
        assert me_resp.status_code == 200
        assert me_resp.data["username"] == "front_staff"

        # Logout blacklists refresh token
        logout_resp = api_client.post(
            "/api/v1/accounts/logout/", {"refresh": refresh}, format="json"
        )
        assert logout_resp.status_code == 200

        # Refresh with blacklisted token fails
        refresh_resp = api_client.post(
            "/api/v1/accounts/token/refresh/", {"refresh": refresh}, format="json"
        )
        assert refresh_resp.status_code == 401

    def test_role_based_permissions(self, staff_client, admin_client):
        # Staff cannot access user management or audit logs
        assert staff_client.get("/api/v1/accounts/users/").status_code == 403
        assert staff_client.get("/api/v1/audit-logs/").status_code == 403

        # Staff can read printer config, but cannot modify it
        assert staff_client.get("/api/v1/printing/config/").status_code == 200
        assert (
            staff_client.patch(
                "/api/v1/printing/config/", {"hotel_name": "Hacked Hotel"}, format="json"
            ).status_code
            == 403
        )

        # Admin can access user management, audit logs, and printer config mutation
        assert admin_client.get("/api/v1/accounts/users/").status_code == 200
        assert admin_client.get("/api/v1/audit-logs/").status_code == 200
        patch_resp = admin_client.patch(
            "/api/v1/printing/config/",
            {"hotel_name": "Royal Palace Hotel"},
            format="json",
        )
        assert patch_resp.status_code == 200
        assert patch_resp.data["hotel_name"] == "Royal Palace Hotel"


@pytest.mark.django_db
class TestEndToEndFinancialAPIs:
    def test_full_daily_workflow_and_thermal_receipt(self, staff_client):
        target_day = "2026-12-20"

        # 1. Create cash expense with brand new reusable category name
        r1 = staff_client.post(
            "/api/v1/cash/expenses/",
            {
                "date": target_day,
                "category_name": "Chicken",
                "amount": "7000.00",
                "note": "Bulk chicken",
                "client_request_id": "req-cash-001",
            },
            format="json",
        )
        assert r1.status_code == 201
        chicken_cat_id = r1.data["category"]

        # Duplicate client_request_id rejected
        r1_dup = staff_client.post(
            "/api/v1/cash/expenses/",
            {
                "date": target_day,
                "category": chicken_cat_id,
                "amount": "7000.00",
                "client_request_id": "req-cash-001",
            },
            format="json",
        )
        assert r1_dup.status_code == 400

        # Create second cash expense reusing existing category ID
        r2 = staff_client.post(
            "/api/v1/cash/expenses/",
            {
                "date": target_day,
                "category_name": "Vegetables",
                "amount": "5000.00",
            },
            format="json",
        )
        assert r2.status_code == 201

        # Negative amount rejected
        bad_amt = staff_client.post(
            "/api/v1/cash/expenses/",
            {
                "date": target_day,
                "category": chicken_cat_id,
                "amount": "-100.00",
            },
            format="json",
        )
        assert bad_amt.status_code == 400

        # 2. Record manual physical cash balance
        b1 = staff_client.post(
            "/api/v1/cash/balances/",
            {"date": target_day, "physical_cash_balance": "8000.00"},
            format="json",
        )
        assert b1.status_code == 201
        # Duplicate daily cash balance rejected on POST
        b1_dup = staff_client.post(
            "/api/v1/cash/balances/",
            {"date": target_day, "physical_cash_balance": "9000.00"},
            format="json",
        )
        assert b1_dup.status_code == 400

        # 3. Record Online Payments expense, income, and opening balance
        oe = staff_client.post(
            "/api/v1/online-payments/expenses/",
            {"date": target_day, "category_name": "Electricity Bill", "amount": "2500.00"},
            format="json",
        )
        assert oe.status_code == 201

        oi = staff_client.post(
            "/api/v1/online-payments/income/",
            {"date": target_day, "income_source_name": "Customer UPI Payments", "amount": "14000.00"},
            format="json",
        )
        assert oi.status_code == 201

        ob = staff_client.post(
            "/api/v1/online-payments/opening-balances/",
            {"date": target_day, "opening_balance": "10000.00"},
            format="json",
        )
        assert ob.status_code == 201

        # 4. Verify consolidated Daily Report API
        rep = staff_client.get(f"/api/v1/daily-reports/daily/?date={target_day}")
        assert rep.status_code == 200
        assert Decimal(rep.data["cash_section"]["total_cash_expense"]) == Decimal("12000.00")
        assert Decimal(rep.data["cash_section"]["physical_cash_balance"]) == Decimal("8000.00")
        assert Decimal(rep.data["cash_section"]["total_cash"]) == Decimal("20000.00")

        assert Decimal(rep.data["online_payments_section"]["total_online_expense"]) == Decimal("2500.00")
        assert Decimal(rep.data["online_payments_section"]["total_online_income"]) == Decimal("14000.00")
        assert Decimal(rep.data["online_payments_section"]["total_online_payment_income"]) == Decimal("16500.00")
        assert Decimal(rep.data["online_payments_section"]["online_closing_balance"]) == Decimal("21500.00")

        assert Decimal(rep.data["final_summary"]["total_business"]) == Decimal("36500.00")
        assert Decimal(rep.data["final_summary"]["total_expense"]) == Decimal("14500.00")
        assert Decimal(rep.data["final_summary"]["total_balance"]) == Decimal("29500.00")

        # 5. Verify Date Range filtering API
        range_resp = staff_client.get(
            f"/api/v1/daily-reports/range/?start_date={target_day}&end_date={target_day}"
        )
        assert range_resp.status_code == 200
        assert range_resp.data["days_count"] == 1
        assert Decimal(range_resp.data["period_totals"]["total_business"]) == Decimal("36500.00")

        # 6. Verify Dashboard API
        dash = staff_client.get(f"/api/v1/dashboard/overview/?date={target_day}")
        assert dash.status_code == 200
        assert Decimal(dash.data["today"]["total_business"]) == Decimal("36500.00")
        assert Decimal(dash.data["today"]["total_balance"]) == Decimal("29500.00")

        # 7. Verify 58mm Thermal Receipt Preview & Test Print
        preview = staff_client.get(f"/api/v1/printing/preview/?date={target_day}")
        assert preview.status_code == 200
        assert preview.data["paper_size"] == "58mm"
        assert preview.data["paper_width_chars"] == 32
        lines = preview.data["preview_lines"]
        assert all(len(line) <= 32 for line in lines)
        joined = preview.data["preview_text"]
        assert "DAILY FINANCIAL REPORT" in joined
        assert "ONLINE PAYMENTS" in joined
        assert "TOTAL BUSINESS" in joined
        assert "36,500.00" in joined
        assert "29,500.00" in joined
        raw_bytes = base64.b64decode(preview.data["escpos_base64"])
        assert len(raw_bytes) > 50

        print_resp = staff_client.post(
            "/api/v1/printing/print/",
            {"date": target_day, "test_mode": True},
            format="json",
        )
        assert print_resp.status_code == 200
        assert print_resp.data["status"] == "PREVIEW"

        test_print = staff_client.post("/api/v1/printing/test-print/", {"test_mode": True}, format="json")
        assert test_print.status_code == 200
        assert test_print.data["status"] == "PREVIEW"

        # 8. Soft delete via DELETE keeps record in DB marked cancelled
        del_resp = staff_client.delete(
            f"/api/v1/cash/expenses/{r2.data['id']}/",
            {"reason": "Wrong bill"},
            format="json",
        )
        assert del_resp.status_code == 200
        assert del_resp.data["is_cancelled"] is True
        assert CashExpense.objects.filter(pk=r2.data["id"], is_cancelled=True).exists()

        # 9. OpenAPI schema endpoint works cleanly
        schema_resp = staff_client.get("/api/schema/")
        assert schema_resp.status_code == 200
