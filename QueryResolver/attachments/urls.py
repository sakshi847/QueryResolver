# attachments/urls.py
from django.urls import path
from . import views

app_name = "attachments"

urlpatterns = [
    path("download/<int:pk>/", views.download_attachment, name="download"),
    path("delete/<int:pk>/", views.delete_attachment, name="delete"),
]
