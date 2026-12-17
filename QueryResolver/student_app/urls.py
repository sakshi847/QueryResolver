from django.urls import path
from . import views

app_name = "student_app"

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("new/", views.new_query, name="new_query"),
    path("my-queries/", views.my_queries, name="my_queries"),
    path("query/<int:query_id>/", views.query_detail, name="query_detail"),
]
