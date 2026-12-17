# admin_app/urls.py
from django.urls import path
from . import views

app_name = "admin_app"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),

    path("users/", views.users_list, name="users"),
    path("users/<int:user_id>/edit/", views.edit_user_role, name="edit_user_role"),

    path("unassigned/", views.unassigned_queries, name="unassigned_queries"),
    path("assign/<int:pk>/", views.assign_query, name="assign_query"),

    path("assign/teacher/", views.assign_teacher_to_subject, name="assign_teacher"),

    path("categories/", views.categories_list, name="categories"),
    path("categories/create/", views.create_category, name="create_category"),
]
