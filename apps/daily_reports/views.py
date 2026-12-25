"""API views for Daily and Date-Range Financial Reports."""
from datetime import date as date_cls, timedelta
from django.http import HttpResponse
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import IsStaffOrAdmin
from apps.core.pagination import StandardResultsSetPagination
from apps.core.utils import get_client_ip
from .exporters import (
    build_whatsapp_report_text,
    render_daily_report_pdf,
    render_daily_report_png,
)
from .models import DailyReportSnapshot
from .serializers import DailyReportSnapshotSerializer, SnapshotRequestSerializer
from .services import (
    create_daily_report_snapshot,
    generate_daily_report,
    generate_date_range_report,
    sync_or_finalize_daily_snapshot,
)


class DailyReportView(APIView):
    """Retrieve the complete consolidated daily financial report for a specific date."""

    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("date", OpenApiTypes.DATE, description="Report date (YYYY-MM-DD)")
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Get consolidated daily financial report",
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

        report = generate_daily_report(target_date, business=request.user.business)
        return Response(report, status=status.HTTP_200_OK)


class DateRangeReportView(APIView):
    """Retrieve historical consolidated daily reports across a date range."""

    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("start_date", OpenApiTypes.DATE, description="Range start (YYYY-MM-DD)"),
            OpenApiParameter("end_date", OpenApiTypes.DATE, description="Range end (YYYY-MM-DD)"),
            OpenApiParameter("include_empty", OpenApiTypes.BOOL, description="Include days with no entries"),
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Get historical date-range financial report",
    )
    def get(self, request):
        today = timezone.localdate()
        start_str = request.query_params.get("start_date")
        end_str = request.query_params.get("end_date")
        include_empty = request.query_params.get("include_empty", "false").lower() in (
            "true",
            "1",
            "yes",
        )

        try:
            end_date = date_cls.fromisoformat(end_str) if end_str else today
            start_date = (
                date_cls.fromisoformat(start_str) if start_str else end_date - timedelta(days=29)
            )
        except ValueError:
            return Response(
                {"detail": "Invalid date format. Expected YYYY-MM-DD."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            report = generate_date_range_report(
                start_date,
                end_date,
                include_empty_days=include_empty,
                business=request.user.business,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(report, status=status.HTTP_200_OK)


class DailyReportSnapshotViewSet(viewsets.ModelViewSet):
    queryset = DailyReportSnapshot.objects.select_related("created_by", "finalized_by").all()
    serializer_class = DailyReportSnapshotSerializer
    permission_classes = [IsStaffOrAdmin]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["date", "is_finalized"]
    ordering_fields = ["date", "total_business", "total_expense"]
    ordering = ["-date"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return super().get_queryset().filter(business=self.request.user.business)

    def create(self, request, *args, **kwargs):
        serializer = SnapshotRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            snapshot = create_daily_report_snapshot(
                target_date=data["date"],
                notes=data.get("notes", ""),
                finalize=data.get("finalize", False),
                user=request.user,
                business=request.user.business,
                ip_address=get_client_ip(request),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            DailyReportSnapshotSerializer(snapshot).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["post"], url_path="finalize")
    def finalize(self, request):
        serializer = SnapshotRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        snapshot, created = sync_or_finalize_daily_snapshot(
            target_date=data["date"],
            notes=data.get("notes", ""),
            finalize=data.get("finalize", True),
            user=request.user,
            business=request.user.business,
            ip_address=get_client_ip(request),
        )
        return Response(
            DailyReportSnapshotSerializer(snapshot).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


def _parse_report_date(request) -> date_cls:
    date_str = request.query_params.get("date")
    if not date_str:
        return timezone.localdate()
    return date_cls.fromisoformat(date_str)


class DailyReportExportPDFView(APIView):
    """Download the consolidated Daily Financial Report as a vector A4 PDF."""

    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("date", OpenApiTypes.DATE, description="Report date (YYYY-MM-DD)")
        ],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
        summary="Export daily financial report as PDF",
    )
    def get(self, request):
        try:
            target_date = _parse_report_date(request)
        except ValueError:
            return Response(
                {"detail": "Invalid date format. Expected YYYY-MM-DD."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        biz = request.user.business
        slug = biz.slug if biz else "hotel-finance"
        report = generate_daily_report(target_date, business=biz)
        pdf_bytes = render_daily_report_pdf(report, business=biz)
        filename = f"{slug}_Daily_Report_{target_date.isoformat()}.pdf"
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp


class DailyReportExportImageView(APIView):
    """Download the consolidated Daily Financial Report as a high-res PNG image."""

    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("date", OpenApiTypes.DATE, description="Report date (YYYY-MM-DD)")
        ],
        responses={(200, "image/png"): OpenApiTypes.BINARY},
        summary="Export daily financial report as PNG image",
    )
    def get(self, request):
        try:
            target_date = _parse_report_date(request)
        except ValueError:
            return Response(
                {"detail": "Invalid date format. Expected YYYY-MM-DD."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        biz = request.user.business
        slug = biz.slug if biz else "hotel-finance"
        report = generate_daily_report(target_date, business=biz)
        png_bytes = render_daily_report_png(report, business=biz)
        filename = f"{slug}_Daily_Report_{target_date.isoformat()}.png"
        resp = HttpResponse(png_bytes, content_type="image/png")
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp


class DailyReportWhatsAppTextView(APIView):
    """Return formatted Daily Financial Report text ready for WhatsApp sharing."""

    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("date", OpenApiTypes.DATE, description="Report date (YYYY-MM-DD)")
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Get WhatsApp-formatted daily financial report text",
    )
    def get(self, request):
        try:
            target_date = _parse_report_date(request)
        except ValueError:
            return Response(
                {"detail": "Invalid date format. Expected YYYY-MM-DD."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        biz = request.user.business
        slug = biz.slug if biz else "hotel-finance"
        report = generate_daily_report(target_date, business=biz)
        return Response(
            {
                "date": target_date,
                "filename_base": f"{slug}_Daily_Report_{target_date.isoformat()}",
                "text": build_whatsapp_report_text(report, business=biz),
            },
            status=status.HTTP_200_OK,
        )
