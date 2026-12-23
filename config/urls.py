"""Root URL configuration for Hotel Financial Management System."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)


def health_check(request):
    return JsonResponse({"status": "ok", "service": "hotel-finance"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    # Versioned Modular REST APIs
    path("api/v1/accounts/", include("apps.accounts.urls")),
    path("api/v1/expense-categories/", include("apps.expense_categories.urls")),
    path("api/v1/income-categories/", include("apps.income_categories.urls")),
    path("api/v1/cash/", include("apps.cash_management.urls")),
    path("api/v1/online-payments/", include("apps.online_payments.urls")),
    path("api/v1/daily-reports/", include("apps.daily_reports.urls")),
    path("api/v1/dashboard/", include("apps.dashboard.urls")),
    path("api/v1/printing/", include("apps.thermal_printing.urls")),
    path("api/v1/audit-logs/", include("apps.audit_logs.urls")),
    # OpenAPI / Swagger Docs
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="api-schema"),
        name="swagger-ui",
    ),
    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="api-schema"),
        name="redoc",
    ),
    # Modular Bootstrap 5 Frontend
    path("", include("apps.web.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
