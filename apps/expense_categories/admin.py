from django.contrib import admin
from .models import ExpenseCategory


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "category_type", "is_active", "created_by", "created_at")
    list_filter = ("category_type", "is_active")
    search_fields = ("name", "description")
