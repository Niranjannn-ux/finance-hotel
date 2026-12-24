"""URL routing for Daily Reports API."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    DailyReportExportImageView,
    DailyReportExportPDFView,
    DailyReportSnapshotViewSet,
    DailyReportView,
    DailyReportWhatsAppTextView,
    DateRangeReportView,
)

router = DefaultRouter()
router.register(r"snapshots", DailyReportSnapshotViewSet, basename="daily-report-snapshot")

urlpatterns = [
    path("daily/", DailyReportView.as_view(), name="daily-report"),
    path("range/", DateRangeReportView.as_view(), name="date-range-report"),
    path("export/pdf/", DailyReportExportPDFView.as_view(), name="daily-report-export-pdf"),
    path("export/image/", DailyReportExportImageView.as_view(), name="daily-report-export-image"),
    path(
        "export/whatsapp-text/",
        DailyReportWhatsAppTextView.as_view(),
        name="daily-report-whatsapp-text",
    ),
    path("", include(router.urls)),
]
