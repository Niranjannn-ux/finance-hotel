"""URL routing for Dashboard API."""
from django.urls import path
from .views import BreakdownsView, DashboardOverviewView, MonthlySummaryView

urlpatterns = [
    path("overview/", DashboardOverviewView.as_view(), name="dashboard-overview"),
    path("monthly-summary/", MonthlySummaryView.as_view(), name="dashboard-monthly-summary"),
    path("breakdowns/", BreakdownsView.as_view(), name="dashboard-breakdowns"),
]
