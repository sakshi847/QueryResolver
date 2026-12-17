# accounts/utils.py
from functools import wraps
from django.contrib import messages
from django.shortcuts import redirect
from django.contrib.auth.views import redirect_to_login

import secrets
from django.core.mail import send_mail
from django.conf import settings
from .models import PasswordResetOTP

def _get_user_role(user):
    profile = getattr(user, "profile", None)
    return getattr(profile, "role", None) if profile else None


def role_required(expected_role):
   
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user

            if not user.is_authenticated:
                return redirect_to_login(request.get_full_path())

            role = _get_user_role(user)

            if user.is_staff or user.is_superuser:
                if expected_role == "admin":
                    return view_func(request, *args, **kwargs)
                messages.error(request, "Admins should use the admin dashboard.")
                return redirect("accounts:dashboard")
            
            if role != expected_role:
                messages.error(request, "You are not allowed to access this page.")
                return redirect("accounts:dashboard")

            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator

def generate_otp():
    return str(secrets.randbelow(900000) + 100000)

def send_otp_email(user):
    otp = generate_otp()

    PasswordResetOTP.objects.create(
        user=user,
        otp=otp
    )

    send_mail(
        subject="Password Reset OTP",
        message=f"Your OTP for password reset is {otp}. It is valid for 5 minutes.",
        from_email=settings.EMAIL_HOST_USER,
        recipient_list=[user.email],
        fail_silently=False,
    )