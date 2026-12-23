"""URL routing for Thermal Printing API."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    PrintDailyReportView,
    PrinterConfigurationView,
    PrintJobViewSet,
    ReceiptPreviewView,
    TestPrintView,
)

router = DefaultRouter()
router.register(r"jobs", PrintJobViewSet, basename="print-job")

urlpatterns = [
    path("preview/", ReceiptPreviewView.as_view(), name="printing-preview"),
    path("print/", PrintDailyReportView.as_view(), name="printing-print"),
    path("test-print/", TestPrintView.as_view(), name="printing-test"),
    path("config/", PrinterConfigurationView.as_view(), name="printing-config"),
    path("", include(router.urls)),
]
