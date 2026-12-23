"""URL routing for Daily Reports API."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import DailyReportSnapshotViewSet, DailyReportView, DateRangeReportView

router = DefaultRouter()
router.register(r"snapshots", DailyReportSnapshotViewSet, basename="daily-report-snapshot")

urlpatterns = [
    path("daily/", DailyReportView.as_view(), name="daily-report"),
    path("range/", DateRangeReportView.as_view(), name="date-range-report"),
    path("", include(router.urls)),
]
