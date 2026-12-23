from django.contrib import admin
from .models import CashExpense, DailyCashBalance


@admin.register(CashExpense)
class CashExpenseAdmin(admin.ModelAdmin):
    list_display = ("date", "category", "amount", "is_cancelled", "created_by", "created_at")
    list_filter = ("date", "category", "is_cancelled")
    search_fields = ("category__name", "note")


@admin.register(DailyCashBalance)
class DailyCashBalanceAdmin(admin.ModelAdmin):
    list_display = ("date", "physical_cash_balance", "created_by", "updated_at")
    list_filter = ("date",)
