"""API views for Cash Management."""
from datetime import date as date_cls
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
from .models import CashExpense, DailyCashBalance
from .serializers import (
    CancelTransactionSerializer,
    CashExpenseSerializer,
    DailyCashBalanceSerializer,
    DailyCashBalanceUpsertSerializer,
)
from .services import (
    calculate_daily_cash_summary,
    cancel_cash_expense,
    create_cash_expense,
    create_daily_cash_balance,
    update_cash_expense,
    update_daily_cash_balance,
    upsert_daily_cash_balance,
)


class CashExpenseViewSet(viewsets.ModelViewSet):
    queryset = CashExpense.objects.select_related("category", "created_by", "updated_by").all()
    serializer_class = CashExpenseSerializer
    permission_classes = [IsStaffOrAdmin]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["date", "category", "is_cancelled"]
    search_fields = ["category__name", "note"]
    ordering_fields = ["date", "amount", "created_at"]
    ordering = ["-date", "-created_at"]

    def get_queryset(self):
        qs = super().get_queryset().filter(business=self.request.user.business)
        include_cancelled = self.request.query_params.get("include_cancelled", "false").lower()
        if include_cancelled not in ("true", "1", "yes") and "is_cancelled" not in self.request.query_params:
            qs = qs.filter(is_cancelled=False)
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        if start_date:
            qs = qs.filter(date__gte=start_date)
        if end_date:
            qs = qs.filter(date__lte=end_date)
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        try:
            expense = create_cash_expense(
                expense_date=data["date"],
                amount=data["amount"],
                category=data.get("category"),
                category_name=data.get("category_name"),
                note=data.get("note", ""),
                client_request_id=data.get("client_request_id"),
                user=request.user,
                business=request.user.business,
                ip_address=get_client_ip(request),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(expense).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        category_name = data.pop("category_name", None)
        try:
            expense = update_cash_expense(
                expense=instance,
                validated_data=data,
                category_name=category_name,
                user=request.user,
                ip_address=get_client_ip(request),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(expense).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        """Controlled cancellation (soft delete) instead of permanent deletion."""
        instance = self.get_object()
        cancel_serializer = CancelTransactionSerializer(data=request.data or {})
        cancel_serializer.is_valid(raise_exception=True)
        reason = cancel_serializer.validated_data.get("reason") or request.query_params.get("reason", "")
        try:
            expense = cancel_cash_expense(
                expense=instance,
                reason=reason,
                user=request.user,
                ip_address=get_client_ip(request),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(expense).data, status=status.HTTP_200_OK)


class DailyCashBalanceViewSet(viewsets.ModelViewSet):
    queryset = DailyCashBalance.objects.select_related("created_by", "updated_by").all()
    serializer_class = DailyCashBalanceSerializer
    permission_classes = [IsStaffOrAdmin]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["date"]
    ordering_fields = ["date", "physical_cash_balance"]
    ordering = ["-date"]
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        return super().get_queryset().filter(business=self.request.user.business)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        try:
            balance = create_daily_cash_balance(
                balance_date=data["date"],
                physical_cash_balance=data["physical_cash_balance"],
                note=data.get("note", ""),
                user=request.user,
                business=request.user.business,
                ip_address=get_client_ip(request),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(balance).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        balance = update_daily_cash_balance(
            balance=instance,
            validated_data=dict(serializer.validated_data),
            user=request.user,
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(balance).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="upsert")
    def upsert(self, request):
        serializer = DailyCashBalanceUpsertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        balance, created = upsert_daily_cash_balance(
            balance_date=data["date"],
            physical_cash_balance=data["physical_cash_balance"],
            note=data.get("note", ""),
            user=request.user,
            business=request.user.business,
            ip_address=get_client_ip(request),
        )
        return Response(
            DailyCashBalanceSerializer(balance).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class DailyCashSummaryView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("date", OpenApiTypes.DATE, description="Business date (YYYY-MM-DD)")
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Get daily cash management summary",
    )
    def get(self, request):
        date_str = request.query_params.get("date")
        if date_str:
            try:
                target_date = date_cls.fromisoformat(date_str)
            except ValueError:
                return Response(
                    {"detail": "Invalid date format. Use YYYY-MM-DD."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            target_date = timezone.localdate()

        summary = calculate_daily_cash_summary(target_date, business=request.user.business)
        return Response(summary, status=status.HTTP_200_OK)
