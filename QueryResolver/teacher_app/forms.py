# teacher_app/forms.py
from django import forms
from django.apps import apps
from django.db import models


class TeacherResponseForm(forms.Form):
    response = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        label="Response",
    )
    status = forms.ChoiceField(
        choices=(
            ("new", "New"),
            ("pending", "Pending"),
            ("in_review", "In Review"),
            ("resolved", "Resolved"),
            ("closed", "Closed"),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
        required=False,
        label="Update status (optional)",
    )

    forward_to = forms.ChoiceField(
        required=False,
        label="Forward to Admin",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        try:
            UserProfile = apps.get_model("accounts", "UserProfile")
            profiles = UserProfile.objects.filter(
                models.Q(role="admin") | models.Q(can_receive_direct_tickets=True)
            ).select_related("user")

            choices = [("", "— Do not forward —")]
            for p in profiles:
                label = f"{p.user.get_full_name() or p.user.username} ({p.role})"
                choices.append((str(p.user.id), label))

            self.fields["forward_to"].choices = choices
        except Exception:
            self.fields["forward_to"].choices = [("", "No admin/exam users configured")]


class TeacherCreateToAdminForm(forms.Form):
    title = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={"class": "form-control"}),
        label="Title",
    )

    category = forms.ChoiceField(
        choices=(),
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Category",
    )

    priority = forms.ChoiceField(
        choices=(("low", "Low"), ("medium", "Medium"), ("high", "High")),
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Priority",
    )

    target_person = forms.ChoiceField(
        choices=[("", "Send to Admin/Exam queue")],
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Assign directly to",
    )

    description = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        label="Description",
    )

    note_for_admin = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        label="Internal note (visible to admin only)",
    )

    def __init__(self, *args, **kwargs):
        persons = kwargs.pop("persons", None)
        super().__init__(*args, **kwargs)

        try:
            Category = apps.get_model("admin_app", "Category")
            self.fields["category"] = forms.ModelChoiceField(
                queryset=Category.objects.all(),
                widget=forms.Select(attrs={"class": "form-select"}),
                empty_label="Select category",
                label="Category",
            )
        except LookupError:
            self.fields["category"].choices = [("", "No categories available")]

        if persons:
            self.fields["target_person"].choices = [("", "Send to Admin/Exam queue")] + list(persons)
        else:
            self.fields["target_person"].choices = [("", "Send to Admin/Exam queue")]
