from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "username_snapshot", "action", "model_name", "object_id", "ip_address")
    list_filter = ("action", "model_name", "timestamp")
    search_fields = ("username_snapshot", "model_name", "object_id", "reason")
    readonly_fields = (
        "model_name",
        "object_id",
        "action",
        "user",
        "username_snapshot",
        "timestamp",
        "previous_data",
        "new_data",
        "reason",
        "ip_address",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
