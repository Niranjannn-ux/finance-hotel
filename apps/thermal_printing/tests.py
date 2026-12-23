"""Unit tests for 58mm thermal receipt formatting and ESC/POS payload generation."""
from datetime import date, datetime
from decimal import Decimal
from django.test import SimpleTestCase
from apps.thermal_printing.receipt_formatter import (
    format_daily_report_receipt,
    format_indian_amount,
    format_test_receipt,
)
from apps.thermal_printing.services import build_escpos_bytes


class ThermalReceiptFormatterTests(SimpleTestCase):
    def test_format_indian_amount_grouping_and_paise(self):
        assert format_indian_amount(Decimal("12000.00"), "Rs.") == "Rs.12,000.00"
        assert format_indian_amount(Decimal("125430.50"), "₹") == "₹1,25,430.50"
        assert format_indian_amount(Decimal("-500.25"), "Rs.") == "-Rs.500.25"

    def test_58mm_receipt_width_and_sections(self):
        sample_report = {
            "date": date(2026, 12, 22),
            "cash_section": {
                "expenses": [
                    {"category_name": "Fresh Chicken Purchase Morning", "amount": Decimal("5000.00")},
                    {"category_name": "Vegetables", "amount": Decimal("7000.00")},
                ],
                "total_cash_expense": Decimal("12000.00"),
                "physical_cash_balance": Decimal("8000.00"),
                "total_cash": Decimal("20000.00"),
            },
            "online_payments_section": {
                "expenses": [
                    {"category_name": "Electricity Bill", "amount": Decimal("3500.00")},
                ],
                "total_online_expense": Decimal("3500.00"),
                "incomes": [
                    {"income_source_name": "Customer UPI Payments", "amount": Decimal("15000.00")},
                ],
                "total_online_income": Decimal("15000.00"),
                "total_online_payment_income": Decimal("18500.00"),
                "online_opening_balance": Decimal("25000.00"),
                "online_closing_balance": Decimal("36500.00"),
            },
            "final_summary": {
                "total_business": Decimal("38500.00"),
                "total_expense": Decimal("15500.00"),
                "total_balance": Decimal("44500.00"),
            },
        }

        lines = format_daily_report_receipt(
            report=sample_report,
            hotel_name="Grand Heritage Hotel",
            hotel_address="Main Road, City Center",
            hotel_phone="+91 98765 43210",
            width=32,
            currency="Rs.",
            printed_at=datetime(2026, 12, 22, 21, 30),
        )
        assert all(len(line) <= 32 for line in lines)
        text = "\n".join(lines)
        assert "GRAND HERITAGE HOTEL" in text
        assert "22-12-2026" in text
        assert "Rs.20,000.00" in text
        assert "Rs.38,500.00" in text
        assert "Rs.44,500.00" in text

        escpos_bytes = build_escpos_bytes(lines)
        assert isinstance(escpos_bytes, bytes)
        assert b"GRAND HERITAGE HOTEL" in escpos_bytes

    def test_test_receipt_fits_32_columns(self):
        lines = format_test_receipt(
            hotel_name="Grand Heritage Hotel",
            width=32,
            currency="Rs.",
            printed_at=datetime(2026, 12, 22, 21, 30),
        )
        assert all(len(line) <= 32 for line in lines)
        assert any("PRINTER READY" in line for line in lines)
