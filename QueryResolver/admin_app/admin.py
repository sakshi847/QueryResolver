# admin_app/admin.py
from django.contrib import admin
from .models import Category, AuditLog


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "department", "is_active", "created_at")
    list_filter = ("is_active", "department")
    search_fields = ("name", "description")
    readonly_fields = ("created_at", "updated_at")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("id", "performed_by", "action", "target", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("target", "note", "performed_by__username")
    readonly_fields = ("created_at",)


