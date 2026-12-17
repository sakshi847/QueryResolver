# accounts/views.py
from django.shortcuts import render, redirect
from django.urls import reverse_lazy
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.views import LoginView
from django.apps import apps


import logging
import secrets
from django.core.mail import send_mail
from django.conf import settings
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password

from .models import PasswordResetOTP



from .forms import StudentRegistrationForm, AdminCreateForm

User = get_user_model()
logger = logging.getLogger(__name__)


def _is_admin(user):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    profile = getattr(user, "profile", None)
    return bool(profile and getattr(profile, "role", "") == "admin")


def _is_teacher(user):
    if not user or not user.is_authenticated:
        return False
    profile = getattr(user, "profile", None)
    return bool(profile and getattr(profile, "role", "") == "teacher")


class RoleLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        user = self.request.user
        profile = getattr(user, "profile", None)
        role = getattr(profile, "role", None) if profile else None

        if role == "student":
            return (
                reverse_lazy("student_app:dashboard")
                if apps.is_installed("student_app")
                else reverse_lazy("queries:list")
            )
        if role == "teacher":
            return (
                reverse_lazy("teacher_app:dashboard")
                if apps.is_installed("teacher_app")
                else reverse_lazy("queries:list")
            )
        if role == "admin" or user.is_staff or user.is_superuser:
            return (
                reverse_lazy("admin_app:dashboard")
                if apps.is_installed("admin_app")
                else reverse_lazy("reports:dashboard")
            )
        return reverse_lazy("core:dashboard_redirect")


def register_student(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard_redirect")

    if request.method == "POST":
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Registration successful. Please log in.")
            return redirect("accounts:login")
        messages.error(request, "Please fix the errors below.")
    else:
        form = StudentRegistrationForm()

    return render(request, "accounts/register_student.html", {"form": form})


@login_required
@user_passes_test(_is_admin)
def admin_create_user(request):
    if request.method == "POST":
        form = AdminCreateForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f"User {user.username} created.")
            return redirect("accounts:teacher_list")
        messages.error(request, "Please fix the errors below.")
    else:
        form = AdminCreateForm()

    return render(request, "accounts/admin_create_user.html", {"form": form})


@login_required
def profile(request):
    profile_obj = getattr(request.user, "profile", None)
    return render(
        request,
        "accounts/profile.html",
        {"user": request.user, "profile": profile_obj},
    )


@login_required
def edit_profile(request):
    user = request.user
    profile = getattr(user, "profile", None)

    if request.method == "POST":
        first = request.POST.get("first_name", "").strip()
        last = request.POST.get("last_name", "").strip()
        email = request.POST.get("email", "").strip().lower()

        if not email:
            messages.error(request, "Email cannot be empty.")
            return redirect("accounts:edit_profile")

        existing = User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists()
        if existing:
            messages.error(request, "That email is already used.")
            return redirect("accounts:edit_profile")

        user.first_name = first
        user.last_name = last
        user.email = email
        user.save()

        messages.success(request, "Profile updated.")
        return redirect("accounts:profile")

    return render(request, "accounts/edit_profile.html", {"user": user})


@login_required
@user_passes_test(_is_admin)
def teacher_list(request):
   
    UserProfile = apps.get_model("accounts", "UserProfile")

    if UserProfile:
        teachers = (
            UserProfile.objects.filter(role="teacher")
            .select_related("user", "department")
            .order_by("user__first_name", "user__username")
        )
    else:
        teachers = []

    return render(request, "accounts/teacher_list.html", {"teachers": teachers})


@login_required
def dashboard_redirect(request):
   
    user = request.user
    profile = getattr(user, "profile", None)
    role = getattr(profile, "role", None) if profile else None

    if user.is_staff or user.is_superuser or role == "admin":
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


def how_to_register(request):
    return render(request, "accounts/how_to_register.html")

def password_reset_request(request):
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()

        if not email:
            messages.error(request, "Please enter a valid email address.")
            return redirect("accounts:password_reset")

        users = User.objects.filter(email__iexact=email, is_active=True)

        if not users.exists():
            messages.error(request, "No account found with this email.")
            return redirect("accounts:password_reset")

        user = users.first()

        # Invalidate prior unused OTPs before issuing a new one
        PasswordResetOTP.objects.filter(user=user, is_used=False).update(is_used=True)

        otp = str(secrets.randbelow(900000) + 100000)
        PasswordResetOTP.objects.create(user=user, otp=otp)

        try:
            send_mail(
                subject="Password Reset OTP",
                message=f"Your OTP is {otp}. It is valid for 5 minutes.",
                from_email=None,
                recipient_list=[user.email],
                fail_silently=False,
            )
        except Exception:
            logger.exception("Failed to send password reset OTP email to %s", user.email)
            messages.error(request, "Could not send OTP email right now. Please try again.")
            return redirect("accounts:password_reset")

        request.session["reset_user_id"] = user.id
        request.session.pop("otp_verified", None)
        messages.success(request, "OTP sent to your email.")
        return redirect("accounts:verify_otp")

    return render(request, "accounts/password_reset.html")


def verify_otp(request):
    user_id = request.session.get("reset_user_id")

    if not user_id:
        return redirect("accounts:password_reset")

    user = User.objects.filter(id=user_id, is_active=True).first()
    if not user:
        request.session.pop("reset_user_id", None)
        messages.error(request, "Account not found. Please start password reset again.")
        return redirect("accounts:password_reset")

    if request.method == "POST":
        entered_otp = (request.POST.get("otp") or "").strip()

        latest_otp = PasswordResetOTP.objects.filter(
            user=user,
            is_used=False,
        ).last()

        if not latest_otp:
            messages.error(request, "No active OTP found. Please request a new one.")
            return redirect("accounts:password_reset")

        if latest_otp.is_expired():
            latest_otp.is_used = True
            latest_otp.save(update_fields=["is_used"])
            messages.error(request, "OTP expired. Please resend.")
            return redirect("accounts:password_reset")

        if latest_otp.has_exceeded_attempts():
            latest_otp.is_used = True
            latest_otp.save(update_fields=["is_used"])
            messages.error(request, "Too many invalid attempts. Please request a new OTP.")
            return redirect("accounts:password_reset")

        if latest_otp.otp != entered_otp:
            latest_otp.attempts += 1
            if latest_otp.has_exceeded_attempts():
                latest_otp.is_used = True
                latest_otp.save(update_fields=["attempts", "is_used"])
                messages.error(request, "Too many invalid attempts. Please request a new OTP.")
                return redirect("accounts:password_reset")
            latest_otp.save(update_fields=["attempts"])
            messages.error(request, "Invalid OTP.")
            return redirect("accounts:verify_otp")

        latest_otp.is_used = True
        latest_otp.save(update_fields=["is_used"])

        request.session["otp_verified"] = True
        return redirect("accounts:set_new_password")

    return render(request, "accounts/verify_otp.html")


def set_new_password(request):
    if not request.session.get("otp_verified") or not request.session.get("reset_user_id"):
        return redirect("accounts:password_reset")

    user = User.objects.filter(id=request.session.get("reset_user_id"), is_active=True).first()
    if not user:
        request.session.pop("reset_user_id", None)
        request.session.pop("otp_verified", None)
        return redirect("accounts:password_reset")

    if request.method == "POST":
        p1 = request.POST.get("password1") or ""
        p2 = request.POST.get("password2") or ""

        if p1 != p2:
            messages.error(request, "Passwords do not match.")
            return redirect("accounts:set_new_password")

        try:
            validate_password(p1, user=user)
        except ValidationError as exc:
            for err in exc.messages:
                messages.error(request, err)
            return redirect("accounts:set_new_password")

        user.set_password(p1)
        user.save()

        request.session.pop("reset_user_id", None)
        request.session.pop("otp_verified", None)
        messages.success(request, "Password reset successful.")
        return redirect("accounts:login")

    return render(request, "accounts/set_new_password.html")