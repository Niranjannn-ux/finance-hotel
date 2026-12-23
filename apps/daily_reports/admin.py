from django.contrib import admin
from .models import DailyReportSnapshot


@admin.register(DailyReportSnapshot)
class DailyReportSnapshotAdmin(admin.ModelAdmin):
    list_display = (
        "date",
        "total_cash",
        "total_online_payment_income",
        "total_business",
        "total_expense",
        "total_balance",
        "is_finalized",
    )
    list_filter = ("is_finalized", "date")
