# notifications/admin.py
from django.contrib import admin
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "recipient", "verb", "unread", "created_at")
    list_filter = ("unread", "created_at")
    search_fields = ("verb", "recipient__username")
    readonly_fields = ("created_at", "data")
