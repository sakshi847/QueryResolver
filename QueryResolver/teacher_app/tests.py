from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from queries.models import Query, QueryHistory
from notifications.models import Notification

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class TeacherForwardTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="tf_stud", email="tfs@example.com", password="Password123!"
        )
        self.teacher1 = User.objects.create_user(
            username="tf_teach1", email="tft1@example.com", password="Password123!"
        )
        self.teacher1.profile.role = "teacher"
        self.teacher1.profile.can_receive_direct_tickets = True
        self.teacher1.profile.save()

        self.teacher2 = User.objects.create_user(
            username="tf_teach2", email="tft2@example.com", password="Password123!"
        )
        self.teacher2.profile.role = "teacher"
        self.teacher2.profile.can_receive_direct_tickets = True
        self.teacher2.profile.save()

        self.backup = User.objects.create_user(
            username="tf_bak", email="tfb@example.com", password="Password123!"
        )
        self.backup.profile.role = "teacher"
        self.backup.profile.can_receive_direct_tickets = True
        self.backup.profile.save()

    def test_teacher_forward_respects_on_leave_and_records_history(self):
        self.teacher2.profile.on_leave = True
        self.teacher2.profile.backup_user = self.backup
        self.teacher2.profile.save()

        q = Query.objects.create(
            title="Need department transfer",
            description="Details",
            created_by=self.student,
            target_user=self.teacher1,
        )

        self.client.force_login(self.teacher1)
        resp = self.client.post(
            reverse("teacher_app:respond_to_query", args=[q.pk]),
            {
                "response": "Forwarding to colleague.",
                "status": "in_review",
                "forward_to": str(self.teacher2.pk),
            },
        )
        self.assertRedirects(
            resp,
            reverse("teacher_app:query_detail", args=[q.pk]),
            fetch_redirect_response=False,
        )
        q.refresh_from_db()
        self.assertEqual(q.target_user, self.backup)
        self.assertEqual(q.status, "in_review")
        self.assertTrue(QueryHistory.objects.filter(query=q, action="forwarded").exists())
        self.assertTrue(Notification.objects.filter(recipient=self.backup, target_object_id=q.pk).exists())
