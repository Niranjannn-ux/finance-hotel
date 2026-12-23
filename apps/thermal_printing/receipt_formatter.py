"""
Pure 58mm (2-inch) thermal receipt formatting utilities.
Strictly separated from financial calculations — consumes pre-calculated report dicts.
"""
from datetime import datetime
from decimal import Decimal
from django.utils import timezone
from apps.core.validators import quantize_money


def format_indian_amount(amount: Decimal | str | int, currency: str = "Rs.") -> str:
    """
    Format a Decimal monetary amount using Indian digit grouping (e.g., 1,25,000.00).
    Supports negative values cleanly (e.g., -Rs.500.00).
    """
    dec = quantize_money(amount)
    negative = dec < Decimal("0.00")
    abs_val = abs(dec)
    int_part, frac_part = f"{abs_val:.2f}".split(".")

    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        grouped = ",".join(reversed(groups)) + "," + last3
    else:
        grouped = int_part

    sign = "-" if negative else ""
    prefix = f"{currency}" if currency else ""
    return f"{sign}{prefix}{grouped}.{frac_part}"


def _center(text: str, width: int) -> str:
    text = (text or "").strip()
    if len(text) >= width:
        return text[:width]
    return text.center(width)


def _row(label: str, value: str, width: int) -> str:
    """Format a left-aligned label and right-aligned amount within `width` chars."""
    value = str(value)
    max_label_len = max(1, width - len(value) - 1)
    clean_label = (label or "").strip()
    if len(clean_label) > max_label_len:
        clean_label = clean_label[: max(1, max_label_len - 1)] + "."
    spaces = max(1, width - len(clean_label) - len(value))
    return f"{clean_label}{' ' * spaces}{value}"


def _separator(width: int, char: str = "-") -> str:
    return char * width


def format_daily_report_receipt(
    *,
    report: dict,
    hotel_name: str,
    hotel_address: str = "",
    hotel_phone: str = "",
    width: int = 32,
    currency: str = "Rs.",
    printed_at: datetime | None = None,
) -> list[str]:
    """
    Build compact 58mm receipt lines (default 32 columns) from a Daily Financial Report dict.
    """
    width = max(24, min(width, 48))
    now_dt = printed_at or timezone.localtime()
    cash = report["cash_section"]
    online = report["online_payments_section"]
    summary = report["final_summary"]
    report_date = report["date"]
    date_label = (
        report_date.strftime("%d-%m-%Y")
        if hasattr(report_date, "strftime")
        else str(report_date)
    )

    lines: list[str] = []
    lines.append(_separator(width, "="))
    lines.append(_center(hotel_name.upper(), width))
    if hotel_address:
        lines.append(_center(hotel_address, width))
    if hotel_phone:
        lines.append(_center(f"Ph: {hotel_phone}", width))
    lines.append(_separator(width, "="))
    lines.append(_center("DAILY FINANCIAL REPORT", width))
    lines.append(_row("Report Date:", date_label, width))
    lines.append(_row("Printed:", now_dt.strftime("%d-%m-%y %H:%M"), width))
    lines.append(_separator(width, "-"))

    # --- CASH SECTION ---
    lines.append(_center("[ CASH MANAGEMENT ]", width))
    if cash["expenses"]:
        for item in cash["expenses"]:
            amt_str = format_indian_amount(item["amount"], currency)
            lines.append(_row(item["category_name"], amt_str, width))
    else:
        lines.append("  No cash expenses")
    lines.append(_separator(width, "."))
    lines.append(
        _row("Tot Cash Exp", format_indian_amount(cash["total_cash_expense"], currency), width)
    )
    lines.append(
        _row(
            "Cash Balance",
            format_indian_amount(cash["physical_cash_balance"], currency),
            width,
        )
    )
    lines.append(_row("TOTAL CASH", format_indian_amount(cash["total_cash"], currency), width))
    lines.append(_separator(width, "-"))

    # --- ONLINE PAYMENTS SECTION ---
    lines.append(_center("[ ONLINE PAYMENTS ]", width))
    lines.append("Online Expenses:")
    if online["expenses"]:
        for item in online["expenses"]:
            amt_str = format_indian_amount(item["amount"], currency)
            lines.append(_row(item["category_name"], amt_str, width))
    else:
        lines.append("  No online expenses")
    lines.append(
        _row(
            "Tot Onl Exp",
            format_indian_amount(online["total_online_expense"], currency),
            width,
        )
    )
    lines.append(_separator(width, "."))

    lines.append("Online Income:")
    if online["incomes"]:
        for item in online["incomes"]:
            amt_str = format_indian_amount(item["amount"], currency)
            lines.append(_row(item["income_source_name"], amt_str, width))
    else:
        lines.append("  No online income")
    lines.append(
        _row(
            "Tot Onl Inc",
            format_indian_amount(online["total_online_income"], currency),
            width,
        )
    )
    lines.append(_separator(width, "."))
    lines.append(
        _row(
            "Tot Onl Pay Inc",
            format_indian_amount(online["total_online_payment_income"], currency),
            width,
        )
    )
    lines.append(
        _row(
            "Onl Open Bal",
            format_indian_amount(online["online_opening_balance"], currency),
            width,
        )
    )
    if "online_net_movement" in online:
        lines.append(
            _row(
                "Onl Net Mov",
                format_indian_amount(online["online_net_movement"], currency),
                width,
            )
        )
    lines.append(
        _row(
            "Onl Close Bal",
            format_indian_amount(online["online_closing_balance"], currency),
            width,
        )
    )
    lines.append(_separator(width, "="))

    # --- FINAL FINANCIAL SUMMARY ---
    lines.append(_center("FINAL SUMMARY", width))
    lines.append(
        _row("TOTAL BUSINESS", format_indian_amount(summary["total_business"], currency), width)
    )
    lines.append(
        _row("TOTAL EXPENSE", format_indian_amount(summary["total_expense"], currency), width)
    )
    lines.append(
        _row("TOTAL BALANCE", format_indian_amount(summary["total_balance"], currency), width)
    )
    lines.append(_separator(width, "="))
    lines.append(_center("*** END OF REPORT ***", width))
    return lines


def format_test_receipt(
    *,
    hotel_name: str,
    hotel_address: str = "",
    width: int = 32,
    currency: str = "Rs.",
    printed_at: datetime | None = None,
) -> list[str]:
    width = max(24, min(width, 48))
    now_dt = printed_at or timezone.localtime()
    lines = [
        _separator(width, "="),
        _center(hotel_name.upper(), width),
    ]
    if hotel_address:
        lines.append(_center(hotel_address, width))
    lines.extend(
        [
            _separator(width, "="),
            _center("58mm PRINTER TEST", width),
            _row("Width:", f"{width} chars", width),
            _row("Time:", now_dt.strftime("%d-%m-%y %H:%M"), width),
            _separator(width, "-"),
            _row("Sample Item", format_indian_amount(Decimal("1250.00"), currency), width),
            _row("Total Check", format_indian_amount(Decimal("12500.00"), currency), width),
            _separator(width, "="),
            _center("PRINTER READY", width),
        ]
    )
    return lines
