# accounts/models.py
from django.conf import settings
from django.db import models
from django.utils import timezone
from datetime import timedelta


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ("student", "Student"),
        ("teacher", "Teacher"),
        ("admin", "Admin"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    middle_name = models.CharField(max_length=50, blank=True)

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default="student",
    )

    department = models.ForeignKey(
        "subjects.Department",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="profiles",
    )

    can_receive_direct_tickets = models.BooleanField(default=False)
    is_exam_officer = models.BooleanField(default=False)
    on_leave = models.BooleanField(default=False)

    backup_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="backup_for",
    )

    def __str__(self):
        return f"Profile of {self.user.username}"


class Student(models.Model):
    profile = models.OneToOneField(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )

    roll_number = models.CharField(max_length=30, blank=True)
    semester = models.PositiveSmallIntegerField(null=True, blank=True)

    CLASS_CHOICES = [
        ("FY", "First Year"),
        ("SY", "Second Year"),
        ("TY", "Third Year"),
        
    ]
    class_year = models.CharField(
        max_length=5,
        choices=CLASS_CHOICES,
        blank=True,
    )

    def __str__(self):
        return (
            f"Student: "
            f"{self.profile.user.get_full_name() or self.profile.user.username}"
        )


class Teacher(models.Model):
    profile = models.OneToOneField(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="teacher_profile",
    )

    department = models.ForeignKey(
        "subjects.Department",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="teachers",
    )

    employee_id = models.CharField(
        max_length=30,
        blank=True,
        help_text="Institute employee ID (optional).",
    )
    designation = models.CharField(
        max_length=100,
        blank=True,
        help_text="e.g. Assistant Professor, HOD (optional).",
    )

    def __str__(self):
        return (
            f"Teacher: "
            f"{self.profile.user.get_full_name() or self.profile.user.username}"
        )

class PasswordResetOTP(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    otp = models.CharField(max_length=6)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    def is_expired(self):
        return timezone.now() > self.created_at + timedelta(minutes=5)

    def has_exceeded_attempts(self):
        max_attempts = getattr(settings, "OTP_MAX_ATTEMPTS", 5)
        return self.attempts >= max_attempts

    def __str__(self):
        return f"OTP for {self.user.username}"