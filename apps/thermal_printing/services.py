"""ESC/POS payload builder and adaptable printer driver service (tenant-scoped)."""
import base64
from datetime import date as date_cls
from django.conf import settings
from django.db import transaction
from escpos.printer import Dummy, File as EscposFile, Network, Serial, Usb
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from apps.daily_reports.services import generate_daily_report
from .models import (
    PrinterConfiguration,
    PrinterConnectionType,
    PrintJob,
    PrintJobStatus,
    PrintJobType,
)
from .receipt_formatter import format_daily_report_receipt, format_test_receipt


def get_active_printer_config(*, business=None) -> PrinterConfiguration:
    """Return the active PrinterConfiguration for `business` or initialize a Preview-mode record."""
    qs = PrinterConfiguration.objects.filter(is_active=True)
    if business is not None:
        qs = qs.filter(business=business)
    config = qs.first()
    if config:
        return config
    return PrinterConfiguration.objects.create(
        business=business,
        name="Default 58mm Thermal Printer",
        hotel_name=business.name if business else getattr(settings, "PLATFORM_NAME", "HotelFinance"),
        hotel_address=business.address if business else "",
        hotel_phone=business.phone if business else "",
        connection_type=PrinterConnectionType.PREVIEW,
        paper_width_chars=getattr(settings, "THERMAL_PRINTER_WIDTH", 32),
        currency_symbol=getattr(settings, "THERMAL_PRINTER_CURRENCY_ASCII", "Rs."),
        is_active=True,
    )


def build_escpos_bytes(lines: list[str], *, title: str = "") -> bytes:
    """Generate genuine ESC/POS byte stream using python-escpos Dummy printer."""
    printer = Dummy()
    printer.set(align="left", font="a", bold=False, width=1, height=1)
    for idx, line in enumerate(lines):
        is_emphasis = (
            idx == 1
            or "TOTAL BUSINESS" in line
            or "TOTAL BALANCE" in line
            or "TOTAL CASH" in line
            or "DAILY FINANCIAL REPORT" in line
        )
        printer.set(align="left", font="a", bold=is_emphasis)
        printer.text(f"{line}\n")
    printer.text("\n\n")
    printer.cut()
    return printer.output


def _open_hardware_printer(config: PrinterConfiguration):
    conn = config.connection_type
    if conn == PrinterConnectionType.NETWORK:
        if not config.network_host:
            raise ValueError("Network printer host/IP is not configured.")
        return Network(config.network_host, port=config.network_port, timeout=5)
    if conn == PrinterConnectionType.USB:
        if not config.usb_vendor_id or not config.usb_product_id:
            raise ValueError("USB vendor_id and product_id are required for USB printers.")
        vid = int(config.usb_vendor_id, 0)
        pid = int(config.usb_product_id, 0)
        return Usb(vid, pid)
    if conn == PrinterConnectionType.SERIAL:
        if not config.serial_port:
            raise ValueError("Serial port path is required for Serial printers.")
        return Serial(devfile=config.serial_port, baudrate=config.serial_baudrate, timeout=5)
    if conn == PrinterConnectionType.FILE:
        if not config.device_file_path:
            raise ValueError("Device file path is required for File interface printers.")
        return EscposFile(devfile=config.device_file_path)
    return None


def preview_daily_receipt(
    target_date: date_cls,
    config: PrinterConfiguration | None = None,
    *,
    business=None,
) -> dict:
    """Generate Unicode (₹) preview and ESC/POS ASCII payload for `business` without printing."""
    cfg = config or get_active_printer_config(business=business)
    report = generate_daily_report(target_date, business=business)

    preview_currency = "₹" if cfg.use_unicode_rupee_in_preview else cfg.currency_symbol
    preview_lines = format_daily_report_receipt(
        report=report,
        hotel_name=cfg.hotel_name,
        hotel_address=cfg.hotel_address,
        hotel_phone=cfg.hotel_phone,
        width=cfg.paper_width_chars,
        currency=preview_currency,
    )
    escpos_lines = format_daily_report_receipt(
        report=report,
        hotel_name=cfg.hotel_name,
        hotel_address=cfg.hotel_address,
        hotel_phone=cfg.hotel_phone,
        width=cfg.paper_width_chars,
        currency=cfg.currency_symbol,
    )
    escpos_bytes = build_escpos_bytes(escpos_lines)

    return {
        "date": target_date,
        "paper_size": "58mm",
        "paper_width_chars": cfg.paper_width_chars,
        "connection_type": cfg.connection_type,
        "hotel_name": cfg.hotel_name,
        "preview_lines": preview_lines,
        "preview_text": "\n".join(preview_lines),
        "escpos_text": "\n".join(escpos_lines),
        "escpos_base64": base64.b64encode(escpos_bytes).decode("ascii"),
        "escpos_byte_length": len(escpos_bytes),
    }


@transaction.atomic
def execute_print_job(
    *,
    job_type: str,
    target_date: date_cls | None = None,
    force_test_mode: bool = False,
    user=None,
    business=None,
    ip_address: str | None = None,
) -> tuple[PrintJob, dict]:
    biz = business if business is not None else getattr(user, "business", None)
    cfg = get_active_printer_config(business=biz)
    effective_conn = (
        PrinterConnectionType.PREVIEW if force_test_mode else cfg.connection_type
    )

    if job_type == PrintJobType.TEST_RECEIPT:
        preview_currency = "₹" if cfg.use_unicode_rupee_in_preview else cfg.currency_symbol
        preview_lines = format_test_receipt(
            hotel_name=cfg.hotel_name,
            hotel_address=cfg.hotel_address,
            width=cfg.paper_width_chars,
            currency=preview_currency,
        )
        escpos_lines = format_test_receipt(
            hotel_name=cfg.hotel_name,
            hotel_address=cfg.hotel_address,
            width=cfg.paper_width_chars,
            currency=cfg.currency_symbol,
        )
    else:
        if target_date is None:
            raise ValueError("target_date is required for daily report printing.")
        report = generate_daily_report(target_date, business=biz)
        preview_currency = "₹" if cfg.use_unicode_rupee_in_preview else cfg.currency_symbol
        preview_lines = format_daily_report_receipt(
            report=report,
            hotel_name=cfg.hotel_name,
            hotel_address=cfg.hotel_address,
            hotel_phone=cfg.hotel_phone,
            width=cfg.paper_width_chars,
            currency=preview_currency,
        )
        escpos_lines = format_daily_report_receipt(
            report=report,
            hotel_name=cfg.hotel_name,
            hotel_address=cfg.hotel_address,
            hotel_phone=cfg.hotel_phone,
            width=cfg.paper_width_chars,
            currency=cfg.currency_symbol,
        )

    escpos_bytes = build_escpos_bytes(escpos_lines)
    preview_text = "\n".join(preview_lines)
    error_message = ""

    if effective_conn == PrinterConnectionType.PREVIEW:
        job_status = PrintJobStatus.PREVIEW
    else:
        try:
            hw_printer = _open_hardware_printer(cfg)
            hw_printer._raw(escpos_bytes)
            hw_printer.close()
            job_status = PrintJobStatus.SUCCESS
        except Exception as exc:  # pragma: no cover - hardware dependent
            job_status = PrintJobStatus.FAILED
            error_message = str(exc)

    job = PrintJob.objects.create(
        business=biz,
        report_date=target_date,
        job_type=job_type,
        connection_type=effective_conn,
        status=job_status,
        receipt_text=preview_text,
        error_message=error_message,
        printed_by=user,
    )
    record_audit_log(
        model_name="PrintJob",
        object_id=job.pk,
        action=AuditAction.PRINT,
        user=user,
        business=biz,
        new_data={
            "job_type": job_type,
            "report_date": target_date,
            "connection_type": effective_conn,
            "status": job_status,
            "error_message": error_message,
        },
        ip_address=ip_address,
    )

    payload = {
        "job_id": job.id,
        "status": job.status,
        "connection_type": job.connection_type,
        "error_message": job.error_message,
        "preview_text": preview_text,
        "escpos_base64": base64.b64encode(escpos_bytes).decode("ascii"),
        "escpos_byte_length": len(escpos_bytes),
    }
    return job, payload
