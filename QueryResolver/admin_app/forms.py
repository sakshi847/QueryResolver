# admin_app/forms.py
from django import forms
from django.contrib.auth import get_user_model
from django.apps import apps

from subjects.models import Department
from queries.models import Query
from .models import Category

User = get_user_model()
Subject = apps.get_model("subjects", "Subject")


class AdminAssignQueryForm(forms.Form):
    """
    Form used by Admin to route a query to a department and/or a specific user.
    """
    department = forms.ModelChoiceField(
        queryset=Department.objects.filter(status=True),
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Department",
        help_text="Choose which department should handle this query.",
    )

    department_user = forms.ModelChoiceField(
        queryset=User.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Department user",
        help_text="Optional: choose a specific user from that department.",
    )

    status = forms.ChoiceField(
        choices=Query.STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Status",
        initial="pending",
    )

    def __init__(self, *args, **kwargs):
        department_initial = kwargs.pop("department_initial", None)
        super().__init__(*args, **kwargs)

        user_qs = User.objects.filter(
            profile__department__isnull=False
        ).order_by("username")

        if department_initial:
            user_qs = user_qs.filter(profile__department=department_initial)
            self.fields["department"].initial = department_initial

        self.fields["department_user"].queryset = user_qs
        self.fields["department"].empty_label = "---- Select department ----"
        self.fields["department_user"].empty_label = "---- (optional) select department user ----"


class UserRoleForm(forms.ModelForm):
    role = forms.ChoiceField(
        choices=(
            ("student", "Student"),
            ("teacher", "Teacher"),
            ("admin", "Admin"),
        ),
        required=True,
    )
    on_leave = forms.BooleanField(required=False)
    can_receive_direct_tickets = forms.BooleanField(required=False)

    class Meta:
        model = User
        fields = []  


class AssignTeacherForm(forms.Form):
    teacher = forms.ModelChoiceField(
        queryset=User.objects.none(),
        label="Teacher",
        required=True,
    )
    subject = forms.ModelChoiceField(
        queryset=None,
        label="Subject",
        required=True,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["teacher"].queryset = (
            User.objects.filter(profile__role="teacher")
            .order_by("first_name", "last_name", "username")
        )

        def teacher_label(user):
            full = user.get_full_name()
            return full if full else user.username

        self.fields["teacher"].label_from_instance = teacher_label

        Subject = apps.get_model("subjects", "Subject")
        self.fields["subject"].queryset = (
            Subject.objects.select_related("department").all().order_by("name")
        )

        def subject_label(obj):
            dept_name = obj.department.name if obj.department else "No department"
            return f"{obj.name} ({dept_name})"

        self.fields["subject"].label_from_instance = subject_label
