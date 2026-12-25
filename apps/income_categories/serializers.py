"""Serializers for IncomeCategory."""
from rest_framework import serializers
from .models import IncomeCategory
from .services import normalize_income_source_name


class IncomeCategorySerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=""
    )

    class Meta:
        model = IncomeCategory
        fields = [
            "id",
            "name",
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
        cleaned = normalize_income_source_name(value)
        if not cleaned:
            raise serializers.ValidationError("Income source name cannot be empty.")
        request = self.context.get("request")
        business = getattr(getattr(request, "user", None), "business", None)
        qs = IncomeCategory.objects.filter(business=business, name__iexact=cleaned)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                f"Income source '{cleaned}' already exists."
            )
        return cleaned
