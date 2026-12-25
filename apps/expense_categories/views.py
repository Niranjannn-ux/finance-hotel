"""API views for managing reusable Expense Categories."""
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.response import Response
from apps.accounts.permissions import IsStaffOrAdmin
from apps.core.pagination import StandardResultsSetPagination
from apps.core.utils import get_client_ip
from .models import ExpenseCategory, ExpenseCategoryType
from .serializers import ExpenseCategorySerializer
from .services import (
    deactivate_expense_category,
    get_or_create_expense_category,
    update_expense_category,
)


class ExpenseCategoryViewSet(viewsets.ModelViewSet):
    queryset = ExpenseCategory.objects.select_related("created_by").all()
    serializer_class = ExpenseCategorySerializer
    permission_classes = [IsStaffOrAdmin]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["category_type", "is_active"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def get_queryset(self):
        qs = super().get_queryset().filter(business=self.request.user.business)
        # Optional convenience filter ?scope=CASH or ?scope=ONLINE includes BOTH
        scope = self.request.query_params.get("scope", "").upper()
        if scope in (ExpenseCategoryType.CASH, ExpenseCategoryType.ONLINE):
            qs = qs.filter(Q(category_type=scope) | Q(category_type=ExpenseCategoryType.BOTH))
        active_only = self.request.query_params.get("active_only")
        if active_only and active_only.lower() in ("true", "1", "yes"):
            qs = qs.filter(is_active=True)
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category, _ = get_or_create_expense_category(
            name=serializer.validated_data["name"],
            category_type=serializer.validated_data.get("category_type", ExpenseCategoryType.BOTH),
            description=serializer.validated_data.get("description", ""),
            user=request.user,
            business=request.user.business,
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(category).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        category = update_expense_category(
            category=instance,
            validated_data=dict(serializer.validated_data),
            user=request.user,
            ip_address=get_client_ip(request),
        )
        return Response(self.get_serializer(category).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        deactivate_expense_category(
            category=instance,
            user=request.user,
            ip_address=get_client_ip(request),
        )
        return Response(
            {"detail": f"Expense category '{instance.name}' has been deactivated."},
            status=status.HTTP_200_OK,
        )
