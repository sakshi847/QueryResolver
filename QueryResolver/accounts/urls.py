# accounts/urls.py
from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.RoleLoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(next_page="core:home"), name="logout"),

    path("register/", views.register_student, name="register"),
    path("register/student/", views.register_student, name="register_student"),

    path("admin/create-user/", views.admin_create_user, name="admin_create_user"),

    path("dashboard/", views.dashboard_redirect, name="dashboard"),
    path("profile/", views.profile, name="profile"),
    path("profile/edit/", views.edit_profile, name="edit_profile"),
    path("teachers/", views.teacher_list, name="teacher_list"),
    
   path("password-reset/", views.password_reset_request, name="password_reset"),
    path("verify-otp/", views.verify_otp, name="verify_otp"),
    path("set-new-password/", views.set_new_password, name="set_new_password"),

]
