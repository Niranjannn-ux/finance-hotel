"""Models for 58mm ESC/POS thermal printer configuration and print job history."""
from django.conf import settings
from django.db import models
from apps.core.models import AuditTrackedModel, TimeStampedModel


class PrinterConnectionType(models.TextChoices):
    PREVIEW = "PREVIEW", "Preview / Test Mode (No Hardware Required)"
    NETWORK = "NETWORK", "Network ESC/POS Printer (TCP/IP)"
    USB = "USB", "USB ESC/POS Printer"
    SERIAL = "SERIAL", "Serial / Bluetooth COM Printer"
    FILE = "FILE", "System Device File (/dev/usb/lp0)"


class PrintJobType(models.TextChoices):
    DAILY_REPORT = "DAILY_REPORT", "Daily Financial Report"
    TEST_RECEIPT = "TEST_RECEIPT", "Test Print Receipt"


class PrintJobStatus(models.TextChoices):
    PREVIEW = "PREVIEW", "Preview / Test Mode"
    SUCCESS = "SUCCESS", "Printed Successfully"
    FAILED = "FAILED", "Print Failed"


class PrinterConfiguration(AuditTrackedModel):
    business = models.ForeignKey(
        "accounts.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="printer_configurations",
        db_index=True,
    )
    name = models.CharField(max_length=100, default="Default 58mm Thermal Printer")
    hotel_name = models.CharField(max_length=120, default="")
    hotel_address = models.CharField(max_length=200, blank=True, default="")
    hotel_phone = models.CharField(max_length=50, blank=True, default="")
    connection_type = models.CharField(
        max_length=20,
        choices=PrinterConnectionType.choices,
        default=PrinterConnectionType.PREVIEW,
    )
    paper_width_chars = models.PositiveSmallIntegerField(
        default=32,
        help_text="Characters per line for 58mm thermal paper (typically 32 for Font A).",
    )
    currency_symbol = models.CharField(
        max_length=8,
        default="Rs.",
        help_text="ASCII-safe currency prefix sent to ESC/POS hardware (e.g., 'Rs.').",
    )
    use_unicode_rupee_in_preview = models.BooleanField(default=True)

    # Network connection fields
    network_host = models.CharField(max_length=100, blank=True, default="")
    network_port = models.PositiveIntegerField(default=9100)

    # USB connection fields (hex strings like 0x0416)
    usb_vendor_id = models.CharField(max_length=16, blank=True, default="")
    usb_product_id = models.CharField(max_length=16, blank=True, default="")

    # Serial connection fields
    serial_port = models.CharField(max_length=100, blank=True, default="")
    serial_baudrate = models.PositiveIntegerField(default=9600)

    # System file interface (Linux / macOS lp device)
    device_file_path = models.CharField(max_length=255, blank=True, default="")

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-is_active", "-updated_at"]
        verbose_name = "Printer Configuration"
        verbose_name_plural = "Printer Configurations"

    def save(self, *args, **kwargs):
        if not self.hotel_name:
            if self.business_id:
                self.hotel_name = self.business.name
            else:
                self.hotel_name = getattr(settings, "PLATFORM_NAME", "HotelFinance")
        if not self.hotel_address and self.business_id:
            self.hotel_address = self.business.address
        if not self.hotel_phone and self.business_id:
            self.hotel_phone = self.business.phone
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name} ({self.get_connection_type_display()})"


class PrintJob(TimeStampedModel):
    business = models.ForeignKey(
        "accounts.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="print_jobs",
        db_index=True,
    )
    report_date = models.DateField(null=True, blank=True, db_index=True)
    job_type = models.CharField(
        max_length=20,
        choices=PrintJobType.choices,
        default=PrintJobType.DAILY_REPORT,
    )
    connection_type = models.CharField(max_length=20, choices=PrinterConnectionType.choices)
    status = models.CharField(max_length=20, choices=PrintJobStatus.choices)
    receipt_text = models.TextField()
    error_message = models.TextField(blank=True, default="")
    printed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="print_jobs",
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Print Job"
        verbose_name_plural = "Print Jobs"

    def __str__(self) -> str:
        return f"{self.job_type} ({self.report_date or 'N/A'}) - {self.status}"
