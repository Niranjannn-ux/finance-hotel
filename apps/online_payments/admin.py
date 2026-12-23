from django.contrib import admin
from .models import DailyOnlineBalance, OnlineExpense, OnlineIncome


@admin.register(OnlineExpense)
class OnlineExpenseAdmin(admin.ModelAdmin):
    list_display = ("date", "category", "amount", "is_cancelled", "created_by", "created_at")
    list_filter = ("date", "category", "is_cancelled")
    search_fields = ("category__name", "note")


@admin.register(OnlineIncome)
class OnlineIncomeAdmin(admin.ModelAdmin):
    list_display = ("date", "income_source", "amount", "is_cancelled", "created_by", "created_at")
    list_filter = ("date", "income_source", "is_cancelled")
    search_fields = ("income_source__name", "note")


@admin.register(DailyOnlineBalance)
class DailyOnlineBalanceAdmin(admin.ModelAdmin):
    list_display = ("date", "opening_balance", "created_by", "updated_at")
    list_filter = ("date",)
