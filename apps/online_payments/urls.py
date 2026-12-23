"""URL routing for Online Payments API."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    DailyOnlineBalanceViewSet,
    DailyOnlineSummaryView,
    OnlineExpenseViewSet,
    OnlineIncomeViewSet,
)

router = DefaultRouter()
router.register(r"expenses", OnlineExpenseViewSet, basename="online-expense")
router.register(r"income", OnlineIncomeViewSet, basename="online-income")
router.register(r"opening-balances", DailyOnlineBalanceViewSet, basename="online-opening-balance")

urlpatterns = [
    path("summary/", DailyOnlineSummaryView.as_view(), name="online-daily-summary"),
    path("", include(router.urls)),
]
