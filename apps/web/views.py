"""Template views serving the modular Bootstrap 5 frontend pages."""
from django.conf import settings
from django.views.generic import TemplateView


class BasePageView(TemplateView):
    page_title = "Hotel Finance"
    active_nav = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = self.page_title
        context["active_nav"] = self.active_nav
        context["platform_name"] = getattr(settings, "PLATFORM_NAME", "HotelFinance")
        return context


class LandingPageView(BasePageView):
    template_name = "landing/index.html"
    page_title = "Welcome"
    active_nav = "landing"


class LoginPageView(BasePageView):
    template_name = "auth/login.html"
    page_title = "Sign In"
    active_nav = "login"


class SignupPageView(BasePageView):
    template_name = "auth/signup.html"
    page_title = "Create Account"
    active_nav = "signup"


class DashboardPageView(BasePageView):
    template_name = "dashboard/index.html"
    page_title = "Dashboard"
    active_nav = "dashboard"


class CashExpensesPageView(BasePageView):
    template_name = "cash/expenses.html"
    page_title = "Cash Management"
    active_nav = "cash"


class OnlineExpensesPageView(BasePageView):
    template_name = "online/expenses.html"
    page_title = "Online Payments — Expenses"
    active_nav = "online_expenses"


class OnlineIncomePageView(BasePageView):
    template_name = "online/income.html"
    page_title = "Online Payments — Income"
    active_nav = "online_income"


class DailyReportPageView(BasePageView):
    template_name = "reports/daily.html"
    page_title = "Daily Financial Report"
    active_nav = "daily_report"


class HistoricalReportsPageView(BasePageView):
    template_name = "reports/history.html"
    page_title = "Historical Reports"
    active_nav = "history"


class ExpenseCategoriesPageView(BasePageView):
    template_name = "categories/expenses.html"
    page_title = "Expense Categories"
    active_nav = "expense_categories"


class IncomeCategoriesPageView(BasePageView):
    template_name = "categories/income.html"
    page_title = "Income Sources"
    active_nav = "income_categories"


class UsersPageView(BasePageView):
    template_name = "accounts/users.html"
    page_title = "User Management & Audit Logs"
    active_nav = "users"


class ThermalPrintingPageView(BasePageView):
    template_name = "printing/preview.html"
    page_title = "58mm Thermal Receipt Preview"
    active_nav = "printing"
