"""Dashboard REST API views."""
from datetime import date as date_cls, timedelta
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import IsStaffOrAdmin
from .services import (
    get_dashboard_overview,
    get_expense_breakdown,
    get_income_breakdown,
    get_monthly_summary,
)


def _parse_month(month_str: str | None, fallback: date_cls) -> tuple[int, int]:
    if not month_str:
        return fallback.year, fallback.month
    parts = month_str.split("-")
    if len(parts) != 2:
        raise ValueError("Invalid month format. Expected YYYY-MM.")
    year, month = int(parts[0]), int(parts[1])
    if not (1 <= month <= 12):
        raise ValueError("Month must be between 01 and 12.")
    return year, month


class DashboardOverviewView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("date", OpenApiTypes.DATE, description="Reference date (YYYY-MM-DD)"),
            OpenApiParameter("month", OpenApiTypes.STR, description="Monthly summary month (YYYY-MM)"),
            OpenApiParameter("days", OpenApiTypes.INT, description="Number of history days (1-90)"),
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Get dashboard KPIs, daily history, monthly summary, and breakdowns",
    )
    def get(self, request):
        date_str = request.query_params.get("date")
        month_str = request.query_params.get("month")
        days_str = request.query_params.get("days", "14")

        try:
            target_date = date_cls.fromisoformat(date_str) if date_str else timezone.localdate()
            year, month = _parse_month(month_str, target_date)
            days = int(days_str)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        data = get_dashboard_overview(
            target_date=target_date,
            history_days=days,
            year=year,
            month=month,
            business=request.user.business,
        )
        return Response(data, status=status.HTTP_200_OK)


class MonthlySummaryView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("month", OpenApiTypes.STR, description="Month (YYYY-MM)"),
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Get monthly business summary",
    )
    def get(self, request):
        today = timezone.localdate()
        try:
            year, month = _parse_month(request.query_params.get("month"), today)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            get_monthly_summary(year, month, business=request.user.business),
            status=status.HTTP_200_OK,
        )


class BreakdownsView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("start_date", OpenApiTypes.DATE, description="Start date (YYYY-MM-DD)"),
            OpenApiParameter("end_date", OpenApiTypes.DATE, description="End date (YYYY-MM-DD)"),
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Get expense and income category breakdowns",
    )
    def get(self, request):
        today = timezone.localdate()
        start_str = request.query_params.get("start_date")
        end_str = request.query_params.get("end_date")
        try:
            end_date = date_cls.fromisoformat(end_str) if end_str else today
            start_date = (
                date_cls.fromisoformat(start_str) if start_str else end_date - timedelta(days=29)
            )
            if end_date < start_date:
                raise ValueError("end_date must be >= start_date.")
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "start_date": start_date,
                "end_date": end_date,
                "expense_breakdown": get_expense_breakdown(
                    start_date, end_date, business=request.user.business
                ),
                "income_breakdown": get_income_breakdown(
                    start_date, end_date, business=request.user.business
                ),
            },
            status=status.HTTP_200_OK,
        )
