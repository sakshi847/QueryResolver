# subjects/models.py
from django.db import models
from django.utils import timezone


class Department(models.Model):
    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(
        max_length=30,
        blank=True,
        help_text="Short code for the department (optional).",
    )
    description = models.TextField(blank=True)
    status = models.BooleanField(default=True)  # active/inactive
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "Department"
        verbose_name_plural = "Departments"

    def __str__(self):
        return f"{self.name} ({self.code})" if self.code else self.name


class Subject(models.Model):
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, blank=True)
    department = models.ForeignKey(
        "subjects.Department",
        on_delete=models.CASCADE,
        related_name="subjects",
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("name", "department")
        ordering = ("department__name", "name")
        verbose_name = "Subject"
        verbose_name_plural = "Subjects"

    def __str__(self):
        return f"{self.name} - {self.department.name}"


class TeacherSubject(models.Model):

    teacher = models.ForeignKey(
        "accounts.Teacher",
        on_delete=models.CASCADE,
        related_name="subject_assignments",
    )
    subject = models.OneToOneField(
        "subjects.Subject",
        on_delete=models.CASCADE,
        related_name="teacher_assignment",
    )

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Teacher–Subject Mapping"
        verbose_name_plural = "Teacher–Subject Mappings"

    def __str__(self):
        return f"{self.teacher} -> {self.subject}"
