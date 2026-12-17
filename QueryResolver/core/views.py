# core/views.py
from django.shortcuts import render, redirect
from django.apps import apps
from django.contrib.auth.decorators import login_required


def home(request):
    return render(request, "core/home.html")


@login_required
def dashboard_redirect(request):
    user = request.user
    profile = getattr(user, "profile", None)   
    role = getattr(profile, "role", None) if profile else None

    if user.is_staff or user.is_superuser or role in ("admin", "exam_officer"):
        if apps.is_installed("admin_app"):
            return redirect("admin_app:dashboard")
        if apps.is_installed("reports"):
            return redirect("reports:dashboard")
        if apps.is_installed("queries"):
            return redirect("queries:list")
        return redirect("core:home")

    if role == "teacher" and apps.is_installed("teacher_app"):
        return redirect("teacher_app:dashboard")

    if role == "student" and apps.is_installed("student_app"):
        return redirect("student_app:dashboard")

    if apps.is_installed("queries"):
        return redirect("queries:list")
    return redirect("core:home")
