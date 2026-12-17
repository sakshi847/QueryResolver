from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from subjects.models import Department

class Category(models.Model):
    """
    Logical category for queries (e.g., Fees, Exam, Scholarship).
    Optional link to a Department so that routing can be automated.
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="categories",
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class AuditLog(models.Model):
   
    ACTION_CHOICES = (
        ("create_user", "Create User"),
        ("update_user", "Update User"),
        ("assign_teacher", "Assign Teacher"),
        ("assign_query", "Assign Query"),
        ("change_role", "Change Role"),
        ("other", "Other"),
    )
    performed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="performed_actions")
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    target = models.CharField(max_length=255, blank=True)  
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.action} by {self.performed_by} at {self.created_at:%Y-%m-%d %H:%M}"

