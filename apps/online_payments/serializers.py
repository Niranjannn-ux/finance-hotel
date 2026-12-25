"""Serializers for Online Payments APIs."""
from decimal import Decimal
from rest_framework import serializers
from apps.core.validators import ZERO
from apps.expense_categories.models import ExpenseCategory
from apps.income_categories.models import IncomeCategory
from .models import DailyOnlineBalance, OnlineExpense, OnlineIncome


class OnlineExpenseSerializer(serializers.ModelSerializer):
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
        model = OnlineExpense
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
            raise serializers.ValidationError("Online expense amount must be greater than 0.00.")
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


class OnlineIncomeSerializer(serializers.ModelSerializer):
    income_source = serializers.PrimaryKeyRelatedField(
        queryset=IncomeCategory.objects.all(),
        required=False,
        allow_null=True,
    )
    income_source_name = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
        help_text="Provide an existing or new reusable income source name if income_source ID is omitted.",
    )
    income_source_display = serializers.CharField(source="income_source.name", read_only=True)
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=""
    )
    updated_by_username = serializers.CharField(
        source="updated_by.username", read_only=True, default=""
    )

    class Meta:
        model = OnlineIncome
        fields = [
            "id",
            "date",
            "income_source",
            "income_source_name",
            "income_source_display",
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
            "income_source_display",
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
            raise serializers.ValidationError("Online income amount must be greater than 0.00.")
        return value

    def validate(self, attrs):
        source = attrs.get("income_source")
        source_name = (attrs.get("income_source_name") or "").strip()
        if self.instance is None and source is None and not source_name:
            raise serializers.ValidationError(
                {"income_source": "Provide either an existing income_source ID or an income_source_name."}
            )
        if source is not None and not source.is_active:
            raise serializers.ValidationError(
                {"income_source": f"Income source '{source.name}' is inactive."}
            )
        request = self.context.get("request")
        if (
            source is not None
            and request is not None
            and getattr(request.user, "business_id", None)
            and source.business_id != request.user.business_id
        ):
            raise serializers.ValidationError(
                {"income_source": "Selected income source does not belong to your business."}
            )
        return attrs


class DailyOnlineBalanceSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=""
    )
    updated_by_username = serializers.CharField(
        source="updated_by.username", read_only=True, default=""
    )

    class Meta:
        model = DailyOnlineBalance
        fields = [
            "id",
            "date",
            "opening_balance",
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

    def validate_opening_balance(self, value: Decimal) -> Decimal:
        if value < ZERO:
            raise serializers.ValidationError("Online opening balance cannot be negative.")
        return value


class DailyOnlineBalanceUpsertSerializer(serializers.Serializer):
    date = serializers.DateField(required=True)
    opening_balance = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=ZERO)
    note = serializers.CharField(required=False, allow_blank=True, default="")


class CancelOnlineTransactionSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")
