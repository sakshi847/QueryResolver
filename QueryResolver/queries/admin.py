# queries/admin.py
from django.contrib import admin
from .models import Query, Comment, QueryHistory, CannedResponse, FAQEntry


@admin.register(Query)
class QueryAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "category",
        "priority",
        "status",
        "created_by",
        "target_user",
        "created_at",
    )
    list_filter = ("category", "priority", "status")
    search_fields = (
        "title",
        "description",
        "created_by__username",
        "target_user__username",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "query", "created_by", "created_at")
    search_fields = ("text", "created_by__username")


@admin.register(QueryHistory)
class QueryHistoryAdmin(admin.ModelAdmin):
    list_display = ("id", "query", "action", "actor", "from_value", "to_value", "created_at")
    list_filter = ("action",)
    search_fields = ("query__title", "actor__username", "note")


@admin.register(CannedResponse)
class CannedResponseAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "category", "created_by", "is_shared", "updated_at")
    list_filter = ("is_shared", "category")
    search_fields = ("title", "body")


@admin.register(FAQEntry)
class FAQEntryAdmin(admin.ModelAdmin):
    list_display = ("id", "question", "category", "is_published", "updated_at")
    list_filter = ("is_published", "category")
    search_fields = ("question", "answer")
