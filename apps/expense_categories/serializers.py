"""Serializers for ExpenseCategory."""
from rest_framework import serializers
from .models import ExpenseCategory
from .services import normalize_category_name


class ExpenseCategorySerializer(serializers.ModelSerializer):
    category_type_display = serializers.CharField(
        source="get_category_type_display", read_only=True
    )
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=""
    )

    class Meta:
        model = ExpenseCategory
        fields = [
            "id",
            "name",
            "category_type",
            "category_type_display",
            "description",
            "is_active",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
        ]

    def validate_name(self, value: str) -> str:
        cleaned = normalize_category_name(value)
        if not cleaned:
            raise serializers.ValidationError("Category name cannot be empty.")
        request = self.context.get("request")
        business = getattr(getattr(request, "user", None), "business", None)
        qs = ExpenseCategory.objects.filter(business=business, name__iexact=cleaned)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                f"Expense category '{cleaned}' already exists."
            )
        return cleaned
