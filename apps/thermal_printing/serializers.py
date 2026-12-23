"""Serializers for Thermal Printing APIs."""
from rest_framework import serializers
from .models import PrinterConfiguration, PrintJob


class PrinterConfigurationSerializer(serializers.ModelSerializer):
    connection_type_display = serializers.CharField(
        source="get_connection_type_display", read_only=True
    )

    class Meta:
        model = PrinterConfiguration
        fields = [
            "id",
            "name",
            "hotel_name",
            "hotel_address",
            "hotel_phone",
            "connection_type",
            "connection_type_display",
            "paper_width_chars",
            "currency_symbol",
            "use_unicode_rupee_in_preview",
            "network_host",
            "network_port",
            "usb_vendor_id",
            "usb_product_id",
            "serial_port",
            "serial_baudrate",
            "device_file_path",
            "is_active",
            "updated_at",
        ]
        read_only_fields = ["id", "connection_type_display", "updated_at"]

    def validate_paper_width_chars(self, value: int) -> int:
        if not (24 <= value <= 48):
            raise serializers.ValidationError("paper_width_chars must be between 24 and 48.")
        return value


class PrintJobSerializer(serializers.ModelSerializer):
    printed_by_username = serializers.CharField(
        source="printed_by.username", read_only=True, default=""
    )

    class Meta:
        model = PrintJob
        fields = [
            "id",
            "report_date",
            "job_type",
            "connection_type",
            "status",
            "receipt_text",
            "error_message",
            "printed_by",
            "printed_by_username",
            "created_at",
        ]
        read_only_fields = fields


class PrintDailyReportRequestSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    test_mode = serializers.BooleanField(required=False, default=False)
