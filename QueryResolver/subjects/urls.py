# subjects/urls.py
from django.urls import path
from . import views

app_name = "subjects"

urlpatterns = [
    path("departments/", views.departments_list, name="departments_list"),
    path("departments/new/", views.department_create, name="department_create"),
    path("departments/<int:pk>/edit/", views.department_edit, name="department_edit"),

    path("subjects/", views.subjects_list, name="subjects_list"),
    path("departments/<int:department_id>/subjects/", views.subjects_list, name="subjects_by_department"),
    path("subjects/new/", views.subject_create, name="subject_create"),
    path("subjects/<int:pk>/edit/", views.subject_edit, name="subject_edit"),
]
