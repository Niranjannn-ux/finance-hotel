"""
Daily Financial Report exporters: PDF (ReportLab), PNG Image (Pillow), and WhatsApp text.
Strictly separated from financial calculations — consumes pre-calculated daily report dicts.
"""
from io import BytesIO
from pathlib import Path
from django.conf import settings
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from apps.thermal_printing.receipt_formatter import format_indian_amount
from apps.thermal_printing.services import get_active_printer_config


def _get_hotel_branding(business=None) -> tuple[str, str, str, Path | None]:
    """Resolve branding (name, address, phone, optional local PNG logo path) strictly for `business`."""
    logo_path: Path | None = None
    if business is not None:
        if business.logo:
            try:
                p = Path(business.logo.path)
                if p.exists():
                    logo_path = p
            except (ValueError, NotImplementedError):
                pass
        if logo_path is None and business.static_logo_path:
            p = Path(settings.BASE_DIR) / "static" / business.static_logo_path
            if p.exists():
                logo_path = p
        try:
            cfg = get_active_printer_config(business=business)
            return (
                cfg.hotel_name or business.name,
                cfg.hotel_address or business.address,
                cfg.hotel_phone or business.phone,
                logo_path,
            )
        except Exception:
            return (business.name, business.address, business.phone, logo_path)

    return (
        getattr(settings, "PLATFORM_NAME", "HotelFinance"),
        getattr(settings, "HOTEL_ADDRESS", ""),
        getattr(settings, "HOTEL_PHONE", ""),
        None,
    )


def _format_date_label(report_date) -> str:
    return report_date.strftime("%d-%m-%Y") if hasattr(report_date, "strftime") else str(report_date)


def build_whatsapp_report_text(report: dict, *, business=None) -> str:
    """Format the consolidated Daily Financial Report for clean WhatsApp sharing."""
    hotel_name, hotel_address, hotel_phone, _ = _get_hotel_branding(business=business)
    cash = report["cash_section"]
    online = report["online_payments_section"]
    summary = report["final_summary"]
    date_label = _format_date_label(report["date"])

    lines = [
        f"*{hotel_name.upper()}*",
        f"*Daily Financial Report — {date_label}*",
    ]
    if hotel_address:
        lines.append(hotel_address)
    if hotel_phone:
        lines.append(f"Ph: {hotel_phone}")
    lines.append("━━━━━━━━━━━━━━━━━━")

    # Cash section
    lines.append("*1. CASH MANAGEMENT*")
    if cash["expenses"]:
        for item in cash["expenses"]:
            lines.append(f"• {item['category_name']}: {format_indian_amount(item['amount'], '₹')}")
    else:
        lines.append("• No cash expenses")
    lines.append(f"Total Cash Expense: *{format_indian_amount(cash['total_cash_expense'], '₹')}*")
    lines.append(f"Physical Cash Balance: *{format_indian_amount(cash['physical_cash_balance'], '₹')}*")
    lines.append(f"Total Cash: *{format_indian_amount(cash['total_cash'], '₹')}*")
    lines.append("━━━━━━━━━━━━━━━━━━")

    # Online Payments section
    lines.append("*2. ONLINE PAYMENTS*")
    lines.append("_Online Expenses:_")
    if online["expenses"]:
        for item in online["expenses"]:
            lines.append(f"• {item['category_name']}: {format_indian_amount(item['amount'], '₹')}")
    else:
        lines.append("• No online expenses")
    lines.append(f"Total Online Expense: *{format_indian_amount(online['total_online_expense'], '₹')}*")

    lines.append("_Online Income:_")
    if online["incomes"]:
        for item in online["incomes"]:
            lines.append(f"• {item['income_source_name']}: {format_indian_amount(item['amount'], '₹')}")
    else:
        lines.append("• No online income")
    lines.append(f"Total Online Income: *{format_indian_amount(online['total_online_income'], '₹')}*")
    lines.append(f"Total Online Payment Income: {format_indian_amount(online['total_online_payment_income'], '₹')}")
    lines.append(f"Online Opening Balance: {format_indian_amount(online['online_opening_balance'], '₹')}")
    lines.append(f"Online Net Movement: {format_indian_amount(online['online_net_movement'], '₹')}")
    lines.append(f"Online Closing Balance: *{format_indian_amount(online['online_closing_balance'], '₹')}*")
    lines.append("━━━━━━━━━━━━━━━━━━")

    # Final Summary
    lines.append("*3. FINAL FINANCIAL SUMMARY*")
    lines.append(f"Total Business: *{format_indian_amount(summary['total_business'], '₹')}*")
    lines.append(f"Total Expense: *{format_indian_amount(summary['total_expense'], '₹')}*")
    lines.append(f"Total Balance: *{format_indian_amount(summary['total_balance'], '₹')}*")

    return "\n".join(lines)


def render_daily_report_pdf(report: dict, *, business=None) -> bytes:
    """Render a clean, vector A4 PDF Daily Financial Report using ReportLab."""
    hotel_name, hotel_address, hotel_phone, logo_icon_path = _get_hotel_branding(business=business)
    cash = report["cash_section"]
    online = report["online_payments_section"]
    summary = report["final_summary"]
    date_label = _format_date_label(report["date"])
    generated_at = timezone.localtime().strftime("%d-%m-%Y %H:%M")

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"{hotel_name} Daily Financial Report - {date_label}",
    )

    navy = colors.HexColor("#1e3a5f")
    gold = colors.HexColor("#d99b26")
    light_bg = colors.HexColor("#f4f6f9")
    border_col = colors.HexColor("#cbd5e1")
    text_dark = colors.HexColor("#0f172a")
    text_muted = colors.HexColor("#475569")
    green = colors.HexColor("#059669")
    red = colors.HexColor("#e11d48")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "HotelTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        textColor=colors.white,
        alignment=1,
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "HotelSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#e2e8f0"),
        alignment=1,
    )
    section_style = ParagraphStyle(
        "SectionHdr",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=navy,
        spaceBefore=10,
        spaceAfter=5,
    )
    note_style = ParagraphStyle(
        "SmallNote",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        textColor=text_muted,
    )

    story = []

    # Header banner table (with business logo if configured)
    header_lines = [Paragraph(hotel_name.upper(), title_style)]
    meta_parts = [p for p in [hotel_address, f"Ph: {hotel_phone}" if hotel_phone else ""] if p]
    if meta_parts:
        header_lines.append(Paragraph(" | ".join(meta_parts), sub_style))
    header_lines.append(
        Paragraph(f"<b>DAILY FINANCIAL REPORT</b> &nbsp;•&nbsp; Date: {date_label}", sub_style)
    )

    if logo_icon_path and logo_icon_path.exists():
        rl_logo = RLImage(str(logo_icon_path), width=18 * mm, height=18 * mm)
        banner = Table([[rl_logo, header_lines, ""]], colWidths=[24 * mm, 130 * mm, 24 * mm])
    else:
        banner = Table([[header_lines]], colWidths=[178 * mm])
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), navy),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, -1), 3, gold),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 4 * mm))

    def _money(val) -> str:
        return format_indian_amount(val, "Rs. ")

    def _make_list_table(headers: list[str], rows: list[list[str]], empty_msg: str):
        data = [headers]
        if rows:
            data.extend(rows)
        else:
            data.append([empty_msg, "", ""])
        tbl = Table(data, colWidths=[64 * mm, 76 * mm, 38 * mm])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), light_bg),
                    ("TEXTCOLOR", (0, 0), (-1, 0), navy),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (2, 0), (2, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -1), 0.4, border_col),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return tbl

    def _make_kv_table(pairs: list[tuple[str, str]], bold_last: bool = True):
        tbl = Table(pairs, colWidths=[128 * mm, 50 * mm])
        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ("TEXTCOLOR", (0, 0), (-1, -1), text_dark),
            ("BOX", (0, 0), (-1, -1), 0.6, border_col),
            ("LINEBELOW", (0, 0), (-1, -2), 0.3, border_col),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]
        if bold_last and pairs:
            style_cmds.extend(
                [
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("TEXTCOLOR", (0, -1), (-1, -1), navy),
                ]
            )
        tbl.setStyle(TableStyle(style_cmds))
        return tbl

    # 1. CASH MANAGEMENT SECTION
    story.append(Paragraph("1. Cash Management Section", section_style))
    cash_rows = [
        [item["category_name"], (item["note"] or "-")[:48], _money(item["amount"])]
        for item in cash["expenses"]
    ]
    story.append(_make_list_table(["Cash Expense Category", "Note", "Amount"], cash_rows, "No cash expenses recorded"))
    story.append(Spacer(1, 2.5 * mm))
    story.append(
        _make_kv_table(
            [
                ("Total Cash Expense", _money(cash["total_cash_expense"])),
                ("Physical Cash Balance (Manually Entered)", _money(cash["physical_cash_balance"])),
                ("Total Cash (Cash Expense + Physical Cash Balance)", _money(cash["total_cash"])),
            ]
        )
    )

    # 2. ONLINE PAYMENTS SECTION
    story.append(Paragraph("2. Online Payments Section", section_style))
    oe_rows = [
        [item["category_name"], (item["note"] or "-")[:48], _money(item["amount"])]
        for item in online["expenses"]
    ]
    story.append(_make_list_table(["Online Expense Category", "Note", "Amount"], oe_rows, "No online expenses recorded"))
    story.append(Spacer(1, 2.5 * mm))

    oi_rows = [
        [item["income_source_name"], (item["note"] or "-")[:48], _money(item["amount"])]
        for item in online["incomes"]
    ]
    story.append(_make_list_table(["Online Income Source", "Note", "Amount"], oi_rows, "No online income recorded"))
    story.append(Spacer(1, 2.5 * mm))
    story.append(
        _make_kv_table(
            [
                ("Total Online Expense", _money(online["total_online_expense"])),
                ("Total Online Income", _money(online["total_online_income"])),
                ("Total Online Payment Income (Gross Volume)", _money(online["total_online_payment_income"])),
                ("Online Opening Balance", _money(online["online_opening_balance"])),
                ("Online Net Movement (Income - Expense)", _money(online["online_net_movement"])),
                ("Online Closing Balance", _money(online["online_closing_balance"])),
            ]
        )
    )

    # 3. FINAL FINANCIAL SUMMARY
    story.append(Paragraph("3. Final Financial Summary", section_style))
    summary_table = Table(
        [
            ["TOTAL BUSINESS\n(Total Cash + Online Income)", "TOTAL EXPENSE\n(Cash + Online Expense)", "TOTAL BALANCE\n(Total Business - Expense)"],
            [_money(summary["total_business"]), _money(summary["total_expense"]), _money(summary["total_balance"])],
        ],
        colWidths=[59.3 * mm, 59.3 * mm, 59.4 * mm],
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BACKGROUND", (0, 1), (-1, 1), light_bg),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, 1), 13),
                ("TEXTCOLOR", (0, 1), (0, 1), navy),
                ("TEXTCOLOR", (1, 1), (1, 1), red),
                ("TEXTCOLOR", (2, 1), (2, 1), green),
                ("GRID", (0, 0), (-1, -1), 0.7, border_col),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph(f"Generated on {generated_at} • {hotel_name} Financial Management System", note_style))

    doc.build(story)
    return buf.getvalue()


def _load_pil_font(size: int, bold: bool = False):
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path_str in candidates:
        if Path(path_str).exists():
            try:
                return ImageFont.truetype(path_str, size=size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def render_daily_report_png(report: dict, *, business=None) -> bytes:
    """Render a crisp, high-resolution PNG report image designed for WhatsApp sharing."""
    hotel_name, hotel_address, hotel_phone, logo_icon_path = _get_hotel_branding(business=business)
    cash = report["cash_section"]
    online = report["online_payments_section"]
    summary = report["final_summary"]
    date_label = _format_date_label(report["date"])
    generated_at = timezone.localtime().strftime("%d-%m-%Y %H:%M")

    width = 920
    pad = 40
    row_h = 34

    # Estimate dynamic canvas height cleanly
    cash_count = max(1, len(cash["expenses"]))
    oe_count = max(1, len(online["expenses"]))
    oi_count = max(1, len(online["incomes"]))
    height = (
        165  # Header banner
        + 60 + cash_count * row_h + 125  # Cash section
        + 60 + oe_count * row_h + 45 + oi_count * row_h + 235  # Online section
        + 195  # Final Summary cards
        + 60   # Footer
    )

    bg_color = (244, 246, 249)
    white = (255, 255, 255)
    navy = (30, 58, 95)
    gold = (229, 169, 60)
    dark_text = (15, 23, 42)
    muted_text = (100, 116, 139)
    border = (203, 213, 225)
    soft_row = (248, 250, 252)
    green = (5, 150, 105)
    red = (225, 29, 72)

    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    f_title = _load_pil_font(30, bold=True)
    f_sub = _load_pil_font(16, bold=False)
    f_sec = _load_pil_font(20, bold=True)
    f_bold = _load_pil_font(17, bold=True)
    f_reg = _load_pil_font(17, bold=False)
    f_small = _load_pil_font(14, bold=False)
    f_kpi_lbl = _load_pil_font(13, bold=True)
    f_kpi_val = _load_pil_font(23, bold=True)

    def _money(val) -> str:
        return format_indian_amount(val, "Rs. ")

    def _draw_right(x_right: int, y: int, text: str, font, fill):
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text((x_right - tw, y), text, font=font, fill=fill)

    def _draw_center(y: int, text: str, font, fill):
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((width - tw) // 2, y), text, font=font, fill=fill)

    # Top Navy Banner with business logo if configured
    draw.rectangle([(0, 0), (width, 142)], fill=navy)
    draw.rectangle([(0, 142), (width, 148)], fill=gold)
    if logo_icon_path and logo_icon_path.exists():
        try:
            logo_im = Image.open(logo_icon_path).convert("RGBA")
            logo_im.thumbnail((96, 96), Image.Resampling.LANCZOS)
            img.paste(logo_im, (pad, 22), logo_im)
        except OSError:
            pass
    _draw_center(24, hotel_name.upper(), f_title, white)
    meta_parts = [p for p in [hotel_address, f"Ph: {hotel_phone}" if hotel_phone else ""] if p]
    if meta_parts:
        _draw_center(64, "  |  ".join(meta_parts), f_sub, (203, 213, 225))
    _draw_center(96, f"DAILY FINANCIAL REPORT  •  {date_label}", f_bold, (246, 211, 101))

    y = 172

    def _draw_section_box(title: str, items_blocks: list[tuple[str, list[tuple[str, str]]]], totals: list[tuple[str, str, bool]]):
        nonlocal y
        # Calculate box height
        content_h = 52
        for sub_hdr, rows in items_blocks:
            if sub_hdr:
                content_h += 28
            content_h += max(1, len(rows)) * row_h + 12
        content_h += len(totals) * 34 + 18

        box_top = y
        box_bottom = y + content_h
        draw.rounded_rectangle([(pad, box_top), (width - pad, box_bottom)], radius=14, fill=white, outline=border, width=2)
        draw.text((pad + 20, y + 14), title, font=f_sec, fill=navy)
        draw.line([(pad + 20, y + 46), (width - pad - 20, y + 46)], fill=border, width=1)
        y += 54

        for sub_hdr, rows in items_blocks:
            if sub_hdr:
                draw.text((pad + 20, y + 2), sub_hdr, font=f_small, fill=muted_text)
                y += 26
            if rows:
                for label, amt in rows:
                    clean_lbl = label if len(label) <= 46 else label[:45] + "..."
                    draw.text((pad + 24, y + 4), clean_lbl, font=f_reg, fill=dark_text)
                    _draw_right(width - pad - 24, y + 4, amt, f_bold, dark_text)
                    y += row_h
            else:
                draw.text((pad + 24, y + 4), "No entries recorded", font=f_reg, fill=muted_text)
                y += row_h
            y += 8

        # Totals band inside card
        totals_top = y
        totals_bottom = totals_top + len(totals) * 34 + 8
        draw.rounded_rectangle(
            [(pad + 16, totals_top), (width - pad - 16, totals_bottom)],
            radius=10,
            fill=soft_row,
            outline=border,
            width=1,
        )
        ty = totals_top + 6
        for lbl, val, is_primary in totals:
            font_use = f_bold if is_primary else f_reg
            col_use = navy if is_primary else dark_text
            draw.text((pad + 28, ty + 4), lbl, font=font_use, fill=col_use)
            _draw_right(width - pad - 28, ty + 4, val, f_bold, col_use)
            ty += 34

        y = box_bottom + 20

    # 1. Cash Section
    cash_items = [(item["category_name"], _money(item["amount"])) for item in cash["expenses"]]
    _draw_section_box(
        "1. CASH MANAGEMENT",
        [("", cash_items)],
        [
            ("Total Cash Expense", _money(cash["total_cash_expense"]), False),
            ("Physical Cash Balance", _money(cash["physical_cash_balance"]), False),
            ("Total Cash", _money(cash["total_cash"]), True),
        ],
    )

    # 2. Online Payments Section
    oe_items = [(item["category_name"], _money(item["amount"])) for item in online["expenses"]]
    oi_items = [(item["income_source_name"], _money(item["amount"])) for item in online["incomes"]]
    _draw_section_box(
        "2. ONLINE PAYMENTS",
        [("ONLINE EXPENSES", oe_items), ("ONLINE INCOME", oi_items)],
        [
            ("Total Online Expense", _money(online["total_online_expense"]), False),
            ("Total Online Income", _money(online["total_online_income"]), False),
            ("Total Online Payment Income (Gross Volume)", _money(online["total_online_payment_income"]), False),
            ("Online Opening Balance", _money(online["online_opening_balance"]), False),
            ("Online Net Movement", _money(online["online_net_movement"]), False),
            ("Online Closing Balance", _money(online["online_closing_balance"]), True),
        ],
    )

    # 3. Final Summary KPI Cards (3 columns)
    card_gap = 16
    card_w = (width - 2 * pad - 2 * card_gap) // 3
    card_h = 112
    cards = [
        ("TOTAL BUSINESS", _money(summary["total_business"]), "Total Cash + Online Income", navy),
        ("TOTAL EXPENSE", _money(summary["total_expense"]), "Cash + Online Expense", red),
        ("TOTAL BALANCE", _money(summary["total_balance"]), "Total Business - Expense", green),
    ]
    for idx, (lbl, val, sub, accent) in enumerate(cards):
        cx = pad + idx * (card_w + card_gap)
        draw.rounded_rectangle([(cx, y), (cx + card_w, y + card_h)], radius=12, fill=white, outline=border, width=2)
        draw.rectangle([(cx + 10, y), (cx + card_w - 10, y + 6)], fill=accent)
        draw.text((cx + 16, y + 18), lbl, font=f_kpi_lbl, fill=muted_text)
        draw.text((cx + 16, y + 44), val, font=f_kpi_val, fill=accent)
        draw.text((cx + 16, y + 82), sub, font=f_small, fill=muted_text)

    y += card_h + 24
    _draw_center(y, f"Generated on {generated_at}  •  {hotel_name}", f_small, muted_text)

    # Crop precisely to rendered height + bottom margin
    final_h = min(height, y + 36)
    img = img.crop((0, 0, width, final_h))

    out = BytesIO()
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()
