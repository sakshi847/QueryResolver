from django import forms
from django.apps import apps


class NewQueryForm(forms.Form):
    title = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={"class": "form-control"})
    )

    category = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={"class": "form-select"}),
        empty_label="Select category",
        label="Category",
    )

    subject = forms.ChoiceField(
        choices=[("", "----")],
        required=False,
        widget=forms.Select(attrs={"class": "form-select"})
    )

    specific_person = forms.ChoiceField(
        choices=[("", "----")],
        required=False,
        widget=forms.Select(attrs={"class": "form-select"})
    )

    priority = forms.ChoiceField(
        choices=[("low", "Low"), ("medium", "Medium"), ("high", "High")],
        widget=forms.Select(attrs={"class": "form-select"})
    )

    description = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": "5"})
    )

    def __init__(self, *args, **kwargs):
        subjects = kwargs.pop("subjects", None)
        persons = kwargs.pop("persons", None)
        super().__init__(*args, **kwargs)

        Category = apps.get_model("admin_app", "Category")
        self.fields["category"].queryset = Category.objects.filter(is_active=True)

        self.fields["subject"].choices = [("", "----")] + (subjects or [])
        self.fields["specific_person"].choices = [("", "----")] + (persons or [])
