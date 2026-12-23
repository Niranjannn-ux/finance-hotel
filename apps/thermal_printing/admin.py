from django.contrib import admin
from .models import PrinterConfiguration, PrintJob


@admin.register(PrinterConfiguration)
class PrinterConfigurationAdmin(admin.ModelAdmin):
    list_display = ("name", "hotel_name", "connection_type", "paper_width_chars", "is_active")


@admin.register(PrintJob)
class PrintJobAdmin(admin.ModelAdmin):
    list_display = ("created_at", "job_type", "report_date", "connection_type", "status", "printed_by")
    list_filter = ("status", "job_type", "connection_type")
