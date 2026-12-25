"""Read-only API views for inspecting audit logs (Admin only)."""
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from apps.accounts.permissions import IsAdminRole
from apps.core.pagination import StandardResultsSetPagination
from .models import AuditLog
from .serializers import AuditLogSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("user").all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminRole]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["model_name", "action", "object_id", "user"]
    search_fields = ["model_name", "object_id", "username_snapshot", "reason"]
    ordering_fields = ["timestamp", "action", "model_name"]
    ordering = ["-timestamp"]

    def get_queryset(self):
        return super().get_queryset().filter(business=self.request.user.business)
