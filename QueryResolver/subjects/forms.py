# subjects/forms.py
from django import forms
from .models import Department, Subject

class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ("name", "code", "description", "status")
        widgets = {
            "name": forms.TextInput(attrs={"class":"form-control"}),
            "code": forms.TextInput(attrs={"class":"form-control"}),
            "description": forms.Textarea(attrs={"class":"form-control","rows":3}),
            "status": forms.CheckboxInput(),
        }

class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ("name", "code", "department", "description", "is_active")
        widgets = {
            "name": forms.TextInput(attrs={"class":"form-control"}),
            "code": forms.TextInput(attrs={"class":"form-control"}),
            "department": forms.Select(attrs={"class":"form-select"}),
            "description": forms.Textarea(attrs={"class":"form-control","rows":3}),
            "is_active": forms.CheckboxInput(),
        }
