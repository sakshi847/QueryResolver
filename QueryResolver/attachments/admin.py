# attachments/admin.py
from django.contrib import admin
from .models import Attachment


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "uploaded_by", "size", "created_at", "content_type_str")
    search_fields = ("original_name", "uploaded_by__username")
    readonly_fields = ("original_name", "content_type_str", "size", "created_at", "file")
