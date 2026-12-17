# queries/urls.py
from django.urls import path
from . import views

app_name = "queries"

urlpatterns = [
    path("", views.list_queries, name="list"),
    path("create/", views.create_query, name="create"),
    path("<int:pk>/", views.detail_query, name="detail"),
    path("<int:pk>/change-status/", views.change_status, name="change_status"),
    path("<int:pk>/escalate/", views.escalate_to_admin, name="escalate_to_admin"),
    path("<int:pk>/reopen/", views.reopen_query, name="reopen"),
    path("<int:pk>/rate/", views.rate_query, name="rate"),
    path("faqs.json", views.faq_list, name="faq_list"),
    path("canned-responses.json", views.canned_responses_json, name="canned_responses_json"),
]
