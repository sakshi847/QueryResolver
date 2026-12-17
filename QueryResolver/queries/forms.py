# queries/forms.py
from django import forms
from django.contrib.auth import get_user_model

from .models import Query, Comment
from admin_app.models import Category
from subjects.models import Subject

User = get_user_model()


class QueryCreateForm(forms.ModelForm):
    class Meta:
        model = Query
        fields = ["title", "category", "subject", "target_user", "description", "priority"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "priority": forms.Select(attrs={"class": "form-select"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "subject": forms.Select(attrs={"class": "form-select"}),
            "target_user": forms.Select(attrs={"class": "form-select"}),
        }
        labels = {
            "target_user": "Specific person",
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)  # not used now, but kept if needed later
        super().__init__(*args, **kwargs)

        # Active categories
        try:
            self.fields["category"].queryset = Category.objects.filter(
                is_active=True
            ).order_by("name")
        except Exception:
            self.fields["category"].queryset = Category.objects.none()

        # Active subjects
        try:
            self.fields["subject"].queryset = Subject.objects.filter(
                is_active=True
            ).select_related("department").order_by("department__name", "name")
        except Exception:
            self.fields["subject"].queryset = Subject.objects.none()

        # Specific person (teacher / admin who can receive direct tickets)
        qs = User.objects.filter(
            profile__role__in=["teacher", "admin"],
            profile__can_receive_direct_tickets=True,
        ).select_related("profile")

        self.fields["target_user"].queryset = qs
        self.fields["target_user"].required = False
        self.fields["target_user"].empty_label = "----"


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["text"]
        widgets = {
            "text": forms.Textarea(
                attrs={"class": "form-control", "rows": 3, "placeholder": "Write a reply..."}
            )
        }
