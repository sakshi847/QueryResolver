# accounts/forms.py
from django import forms
from django.contrib.auth import get_user_model
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.apps import apps

from .models import Student  

User = get_user_model()


class StudentRegistrationForm(forms.ModelForm):
    middle_name = forms.CharField(
        label="Middle name",
        max_length=50,
        required=False,
    )

    roll_number = forms.CharField(
        label="Roll number",
        max_length=30,
        required=False,
    )

    semester = forms.IntegerField(
        label="Semester",
        required=False,
        min_value=1,
        max_value=12,
    )

    class_year = forms.ChoiceField(
        label="Class / Year",
        required=False,
        choices=Student.CLASS_CHOICES,
    )

    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput,
        min_length=6,
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput,
        min_length=6,
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        ordered = [
            "username",
            "email",
            "first_name",
            "middle_name",
            "last_name",
            "class_year",
            "roll_number",
            "semester",
            "password1",
            "password2",
        ]
        self.order_fields(ordered)

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if email:
            validate_email(email)
        return email

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            raise ValidationError("Passwords do not match.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])

        if commit:
            user.save()

            UserProfile = apps.get_model("accounts", "UserProfile")
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = "student"
            profile.middle_name = self.cleaned_data.get("middle_name", "")
            profile.save()

            student, _ = Student.objects.get_or_create(profile=profile)
            student.roll_number = self.cleaned_data.get("roll_number", "")
            student.semester = self.cleaned_data.get("semester")
            student.class_year = self.cleaned_data.get("class_year", "") or ""
            student.save()

        return user


class AdminCreateForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput,
        min_length=8,
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput,
        min_length=8,
    )
    is_staff = forms.BooleanField(
        label="Staff status",
        initial=True,
        required=False,
    )
    is_superuser = forms.BooleanField(
        label="Superuser",
        initial=False,
        required=False,
    )

    ROLE_CHOICES = (
        ("admin", "Admin"),
        ("teacher", "Teacher"),
    )
    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        initial="admin",
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name")

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if email:
            validate_email(email)
        return email

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            raise ValidationError("Passwords do not match.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        user.is_staff = self.cleaned_data.get("is_staff", True)
        user.is_superuser = self.cleaned_data.get("is_superuser", False)
        chosen_role = self.cleaned_data.get("role", "admin")

        if commit:
            user.save()
            UserProfile = apps.get_model("accounts", "UserProfile")
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = chosen_role
            if chosen_role in ("teacher", "admin"):
                profile.can_receive_direct_tickets = True
            profile.save()

        return user
