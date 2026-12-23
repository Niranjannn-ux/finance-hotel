"""Serializers for AuditLog read-only API."""
from rest_framework import serializers
from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    user_display = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "model_name",
            "object_id",
            "action",
            "user",
            "username_snapshot",
            "user_display",
            "timestamp",
            "previous_data",
            "new_data",
            "reason",
            "ip_address",
        ]
        read_only_fields = fields

    def get_user_display(self, obj: AuditLog) -> str:
        if obj.user:
            full = obj.user.get_full_name().strip()
            return f"{full} ({obj.user.username})" if full else obj.user.username
        return obj.username_snapshot or "System"
