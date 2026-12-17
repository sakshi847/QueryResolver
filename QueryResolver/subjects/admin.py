# subjects/admin.py
from django.contrib import admin
from .models import Department, Subject, TeacherSubject


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "code", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "code")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "department", "is_active", "created_at")
    list_filter = ("department", "is_active")
    search_fields = ("name", "code", "department__name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(TeacherSubject)
class TeacherSubjectAdmin(admin.ModelAdmin):
    list_display = ("id", "teacher", "subject", "created_at")
    list_filter = ("subject__department",)
    search_fields = (
        "teacher__profile__user__username",
        "teacher__profile__user__first_name",
        "teacher__profile__user__last_name",
        "subject__name",
    )
    readonly_fields = ("created_at",)
