# accounts/admin.py
from django.contrib import admin
from .models import UserProfile, Student, Teacher


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "role",
        "department",
        "can_receive_direct_tickets",
        "is_exam_officer",
        "on_leave",
        "backup_user",
    )
    search_fields = ("user__username", "user__email")
    list_filter = ("role", "department", "on_leave", "can_receive_direct_tickets")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("get_name", "roll_number", "semester", "class_year", "get_department")
    search_fields = (
        "profile__user__username",
        "profile__user__first_name",
        "profile__user__last_name",
        "roll_number",
    )

    def get_name(self, obj):
        return obj.profile.user.get_full_name() or obj.profile.user.username

    get_name.short_description = "Student"

    def get_department(self, obj):
        return obj.profile.department

    get_department.short_description = "Department"


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ("get_name", "department", "employee_id", "designation")
    list_filter = ("department",)
    search_fields = (
        "profile__user__username",
        "profile__user__first_name",
        "profile__user__last_name",
        "employee_id",
    )

    def get_name(self, obj):
        return obj.profile.user.get_full_name() or obj.profile.user.username

    get_name.short_description = "Teacher"
