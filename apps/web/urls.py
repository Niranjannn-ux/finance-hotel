"""URL routing for modular Bootstrap 5 frontend pages."""
from django.urls import path
from .views import (
    CashExpensesPageView,
    DailyReportPageView,
    DashboardPageView,
    ExpenseCategoriesPageView,
    HistoricalReportsPageView,
    IncomeCategoriesPageView,
    LandingPageView,
    LoginPageView,
    OnlineExpensesPageView,
    OnlineIncomePageView,
    SignupPageView,
    ThermalPrintingPageView,
    UsersPageView,
)

urlpatterns = [
    path("", LandingPageView.as_view(), name="page-landing"),
    path("dashboard/", DashboardPageView.as_view(), name="page-dashboard"),
    path("login/", LoginPageView.as_view(), name="page-login"),
    path("signup/", SignupPageView.as_view(), name="page-signup"),
    path("cash/", CashExpensesPageView.as_view(), name="page-cash"),
    path("online/expenses/", OnlineExpensesPageView.as_view(), name="page-online-expenses"),
    path("online/income/", OnlineIncomePageView.as_view(), name="page-online-income"),
    path("reports/daily/", DailyReportPageView.as_view(), name="page-daily-report"),
    path("reports/history/", HistoricalReportsPageView.as_view(), name="page-history"),
    path("categories/expenses/", ExpenseCategoriesPageView.as_view(), name="page-expense-categories"),
    path("categories/income/", IncomeCategoriesPageView.as_view(), name="page-income-categories"),
    path("users/", UsersPageView.as_view(), name="page-users"),
    path("printing/", ThermalPrintingPageView.as_view(), name="page-printing"),
]
