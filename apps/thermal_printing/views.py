"""API views for 58mm thermal receipt preview, test printing, and printer configuration."""
from datetime import date as date_cls
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import IsAdminOrReadOnly, IsStaffOrAdmin
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from apps.core.pagination import StandardResultsSetPagination
from apps.core.utils import get_client_ip
from .models import PrintJob, PrintJobType
from .serializers import (
    PrintDailyReportRequestSerializer,
    PrinterConfigurationSerializer,
    PrintJobSerializer,
)
from .services import execute_print_job, get_active_printer_config, preview_daily_receipt


class ReceiptPreviewView(APIView):
    """Return formatted 58mm receipt preview and ESC/POS payload for a report date."""

    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("date", OpenApiTypes.DATE, description="Report date (YYYY-MM-DD)")
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Preview 58mm thermal receipt for a daily report",
    )
    def get(self, request):
        date_str = request.query_params.get("date")
        if date_str:
            try:
                target_date = date_cls.fromisoformat(date_str)
            except ValueError:
                return Response(
                    {"detail": "Invalid date format. Expected YYYY-MM-DD."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            target_date = timezone.localdate()

        data = preview_daily_receipt(target_date, business=request.user.business)
        return Response(data, status=status.HTTP_200_OK)


class PrintDailyReportView(APIView):
    """Print (or test-print in preview mode) the daily financial report."""

    permission_classes = [IsStaffOrAdmin]
    serializer_class = PrintDailyReportRequestSerializer

    def post(self, request):
        serializer = PrintDailyReportRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_date = serializer.validated_data.get("date") or timezone.localdate()
        force_test = serializer.validated_data.get("test_mode", False)

        _, payload = execute_print_job(
            job_type=PrintJobType.DAILY_REPORT,
            target_date=target_date,
            force_test_mode=force_test,
            user=request.user,
            business=request.user.business,
            ip_address=get_client_ip(request),
        )
        http_status = (
            status.HTTP_502_BAD_GATEWAY
            if payload["status"] == "FAILED"
            else status.HTTP_200_OK
        )
        return Response(payload, status=http_status)


class TestPrintView(APIView):
    """Run a 58mm test receipt print (safe in preview mode when no hardware is connected)."""

    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        request=OpenApiTypes.OBJECT,
        responses={200: OpenApiTypes.OBJECT},
        summary="Execute a 58mm thermal printer test print",
    )
    def post(self, request):
        force_test = bool(request.data.get("test_mode", False))
        _, payload = execute_print_job(
            job_type=PrintJobType.TEST_RECEIPT,
            target_date=None,
            force_test_mode=force_test,
            user=request.user,
            business=request.user.business,
            ip_address=get_client_ip(request),
        )
        http_status = (
            status.HTTP_502_BAD_GATEWAY
            if payload["status"] == "FAILED"
            else status.HTTP_200_OK
        )
        return Response(payload, status=http_status)


class PrinterConfigurationView(APIView):
    """Read active printer config (Staff/Admin) or update it (Admin only)."""

    permission_classes = [IsAdminOrReadOnly]
    serializer_class = PrinterConfigurationSerializer

    def get(self, request):
        cfg = get_active_printer_config(business=request.user.business)
        return Response(PrinterConfigurationSerializer(cfg).data, status=status.HTTP_200_OK)

    def put(self, request):
        return self._update(request, partial=False)

    def patch(self, request):
        return self._update(request, partial=True)

    def _update(self, request, *, partial: bool):
        cfg = get_active_printer_config(business=request.user.business)
        previous = PrinterConfigurationSerializer(cfg).data
        serializer = PrinterConfigurationSerializer(cfg, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save(updated_by=request.user)
        record_audit_log(
            model_name="PrinterConfiguration",
            object_id=updated.pk,
            action=AuditAction.UPDATE,
            user=request.user,
            business=request.user.business,
            previous_data=previous,
            new_data=PrinterConfigurationSerializer(updated).data,
            ip_address=get_client_ip(request),
        )
        return Response(PrinterConfigurationSerializer(updated).data, status=status.HTTP_200_OK)


class PrintJobViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PrintJob.objects.select_related("printed_by").all()
    serializer_class = PrintJobSerializer
    permission_classes = [IsStaffOrAdmin]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return super().get_queryset().filter(business=self.request.user.business)
