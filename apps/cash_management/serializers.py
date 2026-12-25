"""Serializers for Cash Management APIs."""
from decimal import Decimal
from rest_framework import serializers
from apps.core.validators import ZERO
from apps.expense_categories.models import ExpenseCategory
from .models import CashExpense, DailyCashBalance


class CashExpenseSerializer(serializers.ModelSerializer):
    category = serializers.PrimaryKeyRelatedField(
        queryset=ExpenseCategory.objects.all(),
        required=False,
        allow_null=True,
    )
    category_name = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
        help_text="Provide an existing or new reusable expense category name if category ID is omitted.",
    )
    category_display = serializers.CharField(source="category.name", read_only=True)
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=""
    )
    updated_by_username = serializers.CharField(
        source="updated_by.username", read_only=True, default=""
    )

    class Meta:
        model = CashExpense
        fields = [
            "id",
            "date",
            "category",
            "category_name",
            "category_display",
            "amount",
            "note",
            "client_request_id",
            "is_cancelled",
            "cancelled_at",
            "cancellation_reason",
            "created_by",
            "created_by_username",
            "updated_by",
            "updated_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "category_display",
            "is_cancelled",
            "cancelled_at",
            "cancellation_reason",
            "created_by",
            "created_by_username",
            "updated_by",
            "updated_by_username",
            "created_at",
            "updated_at",
        ]

    def validate_amount(self, value: Decimal) -> Decimal:
        if value <= ZERO:
            raise serializers.ValidationError("Cash expense amount must be greater than 0.00.")
        return value

    def validate(self, attrs):
        category = attrs.get("category")
        category_name = (attrs.get("category_name") or "").strip()
        if self.instance is None and category is None and not category_name:
            raise serializers.ValidationError(
                {"category": "Provide either an existing category ID or a category_name."}
            )
        if category is not None and not category.is_active:
            raise serializers.ValidationError(
                {"category": f"Expense category '{category.name}' is inactive."}
            )
        request = self.context.get("request")
        if (
            category is not None
            and request is not None
            and getattr(request.user, "business_id", None)
            and category.business_id != request.user.business_id
        ):
            raise serializers.ValidationError(
                {"category": "Selected expense category does not belong to your business."}
            )
        return attrs


class DailyCashBalanceSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=""
    )
    updated_by_username = serializers.CharField(
        source="updated_by.username", read_only=True, default=""
    )

    class Meta:
        model = DailyCashBalance
        fields = [
            "id",
            "date",
            "physical_cash_balance",
            "note",
            "created_by",
            "created_by_username",
            "updated_by",
            "updated_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_by_username",
            "updated_by",
            "updated_by_username",
            "created_at",
            "updated_at",
        ]

    def validate_physical_cash_balance(self, value: Decimal) -> Decimal:
        if value < ZERO:
            raise serializers.ValidationError("Physical cash balance cannot be negative.")
        return value


class DailyCashBalanceUpsertSerializer(serializers.Serializer):
    date = serializers.DateField(required=True)
    physical_cash_balance = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=ZERO)
    note = serializers.CharField(required=False, allow_blank=True, default="")


class CancelTransactionSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")
