"""URL routing for Cash Management API."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import CashExpenseViewSet, DailyCashBalanceViewSet, DailyCashSummaryView

router = DefaultRouter()
router.register(r"expenses", CashExpenseViewSet, basename="cash-expense")
router.register(r"balances", DailyCashBalanceViewSet, basename="cash-balance")

urlpatterns = [
    path("summary/", DailyCashSummaryView.as_view(), name="cash-daily-summary"),
    path("", include(router.urls)),
]
