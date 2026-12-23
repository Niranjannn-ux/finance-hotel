"""Serializers for Daily Financial Reports."""
from rest_framework import serializers
from .models import DailyReportSnapshot


class DailyReportSnapshotSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(
        source="created_by.username", read_only=True, default=""
    )
    finalized_by_username = serializers.CharField(
        source="finalized_by.username", read_only=True, default=""
    )

    class Meta:
        model = DailyReportSnapshot
        fields = [
            "id",
            "date",
            "total_cash_expense",
            "physical_cash_balance",
            "total_cash",
            "total_online_expense",
            "total_online_income",
            "total_online_payment_income",
            "online_net_movement",
            "online_opening_balance",
            "online_closing_balance",
            "total_business",
            "total_expense",
            "total_balance",
            "is_finalized",
            "finalized_at",
            "finalized_by",
            "finalized_by_username",
            "notes",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "total_cash_expense",
            "physical_cash_balance",
            "total_cash",
            "total_online_expense",
            "total_online_income",
            "total_online_payment_income",
            "online_net_movement",
            "online_opening_balance",
            "online_closing_balance",
            "total_business",
            "total_expense",
            "total_balance",
            "finalized_at",
            "finalized_by",
            "finalized_by_username",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
        ]


class SnapshotRequestSerializer(serializers.Serializer):
    date = serializers.DateField(required=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    finalize = serializers.BooleanField(required=False, default=True)
