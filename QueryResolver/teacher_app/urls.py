# teacher_app/urls.py
from django.urls import path
from . import views

app_name = "teacher_app"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("assigned/", views.assigned_list, name="assigned_list"),
    path("query/<int:query_id>/", views.query_detail, name="query_detail"),
    path("query/<int:query_id>/respond/", views.respond_to_query, name="respond_to_query"),
    path("new-to-admin/", views.new_query_to_admin, name="new_query_to_admin"),
]
