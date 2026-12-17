from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("export/summary/csv/", views.export_summary_csv, name="export_summary_csv"),
    path("export/departments/csv/", views.export_departments_csv, name="export_departments_csv"),
    path("export/queries/csv/", views.export_queries_csv, name="export_queries_csv"),
]
