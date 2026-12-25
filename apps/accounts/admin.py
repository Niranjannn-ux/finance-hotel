from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import Business, User


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "phone", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug", "phone", "address")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "business", "email", "first_name", "last_name", "role", "is_active")
    list_filter = ("business", "role", "is_active", "is_staff")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Business & Role", {"fields": ("business", "role", "phone")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Business & Role", {"fields": ("business", "role", "phone")}),
    )
