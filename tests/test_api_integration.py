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

    def test_public_signup_creates_isolated_business_and_admin_jwt(self, api_client, admin_user):
        # Mismatched passwords rejected
        bad = api_client.post(
            "/api/v1/accounts/register/",
            {
                "business_name": "Sunrise Cafe",
                "username": "sunrise_owner",
                "first_name": "Ravi",
                "password": "StrongPassword!123",
                "confirm_password": "DifferentPassword!123",
            },
            format="json",
        )
        assert bad.status_code == 400

        # Valid registration creates a brand new Business workspace + ADMIN owner + starter categories
        ok = api_client.post(
            "/api/v1/accounts/register/",
            {
                "business_name": "Sunrise Cafe",
                "business_address": "MG Road, Bengaluru",
                "business_phone": "+91 98000 12345",
                "username": "sunrise_owner",
                "first_name": "Ravi",
                "last_name": "Kumar",
                "email": "ravi@sunrisecafe.test",
                "password": "StrongPassword!123",
                "confirm_password": "StrongPassword!123",
            },
            format="json",
        )
        assert ok.status_code == 201
        assert ok.data["user"]["role"] == "ADMIN"
        assert ok.data["user"]["business"]["name"] == "Sunrise Cafe"
        assert "access" in ok.data and "refresh" in ok.data

        # Newly registered business owner sees ONLY their own workspace users (never Janatha Hotel's admin_user)
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {ok.data['access']}")
        me = api_client.get("/api/v1/accounts/me/")
        assert me.status_code == 200
        assert me.data["business"]["name"] == "Sunrise Cafe"

        users_resp = api_client.get("/api/v1/accounts/users/")
        assert users_resp.status_code == 200
        usernames = [u["username"] for u in users_resp.data["results"]]
        assert usernames == ["sunrise_owner"]
        assert "hotel_admin" not in usernames

        # Starter categories were seeded for the new business
        cats_resp = api_client.get("/api/v1/expense-categories/")
        assert cats_resp.status_code == 200
        assert cats_resp.data["count"] >= 5

        # Owner can update their own business profile
        biz_patch = api_client.patch(
            "/api/v1/accounts/business/",
            {"name": "Sunrise Bistro", "phone": "+91 98000 99999"},
            format="json",
        )
        assert biz_patch.status_code == 200
        assert biz_patch.data["name"] == "Sunrise Bistro"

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

        assert Decimal(rep.data["final_summary"]["total_business"]) == Decimal("34000.00")
        assert Decimal(rep.data["final_summary"]["total_expense"]) == Decimal("14500.00")
        assert Decimal(rep.data["final_summary"]["total_balance"]) == Decimal("19500.00")

        # 5. Verify Date Range filtering API
        range_resp = staff_client.get(
            f"/api/v1/daily-reports/range/?start_date={target_day}&end_date={target_day}"
        )
        assert range_resp.status_code == 200
        assert range_resp.data["days_count"] == 1
        assert Decimal(range_resp.data["period_totals"]["total_business"]) == Decimal("34000.00")

        # 6. Verify Dashboard API
        dash = staff_client.get(f"/api/v1/dashboard/overview/?date={target_day}")
        assert dash.status_code == 200
        assert Decimal(dash.data["today"]["total_business"]) == Decimal("34000.00")
        assert Decimal(dash.data["today"]["total_balance"]) == Decimal("19500.00")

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
        assert "34,000.00" in joined
        assert "19,500.00" in joined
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


@pytest.mark.django_db
class TestMultiBusinessIsolation:
    def test_public_pages_are_neutral_and_hide_tenant_branding(self, api_client):
        for path in ("/", "/login/", "/signup/"):
            resp = api_client.get(path)
            assert resp.status_code == 200
            html = resp.content.decode("utf-8").lower()
            assert "janatha" not in html

    def test_tenant_branding_and_complete_data_isolation(
        self, admin_client, other_admin_client
    ):
        target_day = "2026-12-25"

        # 1. Branding per authenticated user
        me_a = admin_client.get("/api/v1/accounts/me/")
        me_b = other_admin_client.get("/api/v1/accounts/me/")
        assert me_a.data["business"]["name"] == "Janatha Hotel"
        assert "janatha-hotel-icon.png" in me_a.data["business"]["logo_url"]
        assert me_b.data["business"]["name"] == "Spice Garden Restaurant"
        assert "janatha" not in me_b.data["business"]["logo_url"].lower()

        # 2. Both businesses independently record same category & same-date balances
        exp_a = admin_client.post(
            "/api/v1/cash/expenses/",
            {"date": target_day, "category_name": "Chicken", "amount": "6000.00"},
            format="json",
        )
        assert exp_a.status_code == 201
        cat_a_id = exp_a.data["category"]

        exp_b = other_admin_client.post(
            "/api/v1/cash/expenses/",
            {"date": target_day, "category_name": "Chicken", "amount": "1500.00"},
            format="json",
        )
        assert exp_b.status_code == 201
        assert exp_b.data["category"] != cat_a_id

        # Cross-tenant category ID injection blocked
        cross_cat = other_admin_client.post(
            "/api/v1/cash/expenses/",
            {"date": target_day, "category": cat_a_id, "amount": "100.00"},
            format="json",
        )
        assert cross_cat.status_code == 400

        # Same-date cash & online balances allowed independently for each business
        assert (
            admin_client.post(
                "/api/v1/cash/balances/",
                {"date": target_day, "physical_cash_balance": "4000.00"},
                format="json",
            ).status_code
            == 201
        )
        assert (
            other_admin_client.post(
                "/api/v1/cash/balances/",
                {"date": target_day, "physical_cash_balance": "2500.00"},
                format="json",
            ).status_code
            == 201
        )
        assert (
            admin_client.post(
                "/api/v1/online-payments/income/",
                {"date": target_day, "income_source_name": "UPI", "amount": "10000.00"},
                format="json",
            ).status_code
            == 201
        )
        assert (
            other_admin_client.post(
                "/api/v1/online-payments/income/",
                {"date": target_day, "income_source_name": "UPI", "amount": "3000.00"},
                format="json",
            ).status_code
            == 201
        )

        # 3. Daily reports, dashboards, lists, and direct detail access are strictly isolated
        rep_a = admin_client.get(f"/api/v1/daily-reports/daily/?date={target_day}").data
        rep_b = other_admin_client.get(f"/api/v1/daily-reports/daily/?date={target_day}").data
        assert Decimal(rep_a["cash_section"]["total_cash_expense"]) == Decimal("6000.00")
        assert Decimal(rep_a["final_summary"]["total_business"]) == Decimal("20000.00")
        assert Decimal(rep_b["cash_section"]["total_cash_expense"]) == Decimal("1500.00")
        assert Decimal(rep_b["final_summary"]["total_business"]) == Decimal("7000.00")

        # Business B cannot read or modify Business A's expense by ID
        assert other_admin_client.get(f"/api/v1/cash/expenses/{exp_a.data['id']}/").status_code == 404
        assert (
            other_admin_client.patch(
                f"/api/v1/cash/expenses/{exp_a.data['id']}/",
                {"amount": "1.00"},
                format="json",
            ).status_code
            == 404
        )

        # 4. Thermal receipt & WhatsApp exports reflect each business's own branding only
        wa_b = other_admin_client.get(
            f"/api/v1/daily-reports/export/whatsapp-text/?date={target_day}"
        ).data["text"]
        assert "SPICE GARDEN RESTAURANT" in wa_b
        assert "JANATHA" not in wa_b.upper()

        pr_b = other_admin_client.get(
            f"/api/v1/printing/preview/?date={target_day}"
        ).data["preview_text"]
        assert "SPICE GARDEN RESTAURANT" in pr_b
        assert "JANATHA" not in pr_b.upper()
