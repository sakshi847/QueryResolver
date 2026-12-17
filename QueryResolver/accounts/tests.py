from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import PasswordResetOTP

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetOTPTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="student1",
            email="Student1@Example.com",
            password="OldPassword123!",
        )

    def test_case_insensitive_email_and_otp_reset_flow(self):
        resp = self.client.post(
            reverse("accounts:password_reset"),
            {"email": "student1@example.com"},
        )
        self.assertRedirects(resp, reverse("accounts:verify_otp"))
        self.assertEqual(len(mail.outbox), 1)

        otp_obj = PasswordResetOTP.objects.get(user=self.user, is_used=False)
        resp = self.client.post(
            reverse("accounts:verify_otp"),
            {"otp": otp_obj.otp},
        )
        self.assertRedirects(resp, reverse("accounts:set_new_password"))

        # Weak password rejected by Django password validators
        resp = self.client.post(
            reverse("accounts:set_new_password"),
            {"password1": "123", "password2": "123"},
        )
        self.assertRedirects(resp, reverse("accounts:set_new_password"))

        resp = self.client.post(
            reverse("accounts:set_new_password"),
            {"password1": "StrongPass987!", "password2": "StrongPass987!"},
        )
        self.assertRedirects(resp, reverse("accounts:login"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("StrongPass987!"))

    def test_otp_lockout_after_max_attempts(self):
        self.client.post(reverse("accounts:password_reset"), {"email": "student1@example.com"})
        otp_obj = PasswordResetOTP.objects.get(user=self.user, is_used=False)

        for i in range(5):
            resp = self.client.post(reverse("accounts:verify_otp"), {"otp": "000000"})
            if i < 4:
                self.assertRedirects(resp, reverse("accounts:verify_otp"))
            else:
                self.assertRedirects(resp, reverse("accounts:password_reset"))

        otp_obj.refresh_from_db()
        self.assertTrue(otp_obj.is_used)
        self.assertEqual(otp_obj.attempts, 5)

    def test_expired_otp_rejected(self):
        self.client.post(reverse("accounts:password_reset"), {"email": "student1@example.com"})
        otp_obj = PasswordResetOTP.objects.get(user=self.user, is_used=False)
        PasswordResetOTP.objects.filter(pk=otp_obj.pk).update(
            created_at=timezone.now() - timedelta(minutes=10)
        )

        resp = self.client.post(reverse("accounts:verify_otp"), {"otp": otp_obj.otp})
        self.assertRedirects(resp, reverse("accounts:password_reset"))
