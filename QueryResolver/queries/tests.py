from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from admin_app.models import Category
from subjects.models import Department, Subject, TeacherSubject
from .models import CannedResponse, FAQEntry, Query, QueryHistory

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class QueryWorkflowTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Computer Science", code="CS")
        self.subject = Subject.objects.create(name="Algorithms", code="CS201", department=self.dept)
        self.category = Category.objects.create(name="Academic", department=self.dept, is_active=True)

        self.student = User.objects.create_user(
            username="stud1", email="stud1@example.com", password="Password123!"
        )
        self.student.profile.role = "student"
        self.student.profile.save()

        self.teacher_main = User.objects.create_user(
            username="teach1", email="teach1@example.com", password="Password123!"
        )
        self.teacher_main.profile.role = "teacher"
        self.teacher_main.profile.department = self.dept
        self.teacher_main.profile.can_receive_direct_tickets = True
        self.teacher_main.profile.save()

        self.teacher_backup = User.objects.create_user(
            username="teach_bak", email="bak@example.com", password="Password123!"
        )
        self.teacher_backup.profile.role = "teacher"
        self.teacher_backup.profile.department = self.dept
        self.teacher_backup.profile.can_receive_direct_tickets = True
        self.teacher_backup.profile.save()

        self.admin_user = User.objects.create_superuser(
            username="admin1", email="admin1@example.com", password="Password123!"
        )

        TeacherSubject.objects.create(
            teacher=self.teacher_main.profile.teacher_profile,
            subject=self.subject,
        )

    def test_auto_route_follows_on_leave_to_backup_user_and_sends_single_email(self):
        self.teacher_main.profile.on_leave = True
        self.teacher_main.profile.backup_user = self.teacher_backup
        self.teacher_main.profile.save()

        self.client.force_login(self.student)
        mail.outbox.clear()

        resp = self.client.post(
            reverse("queries:create"),
            {
                "title": "Assignment clarification",
                "category": self.category.pk,
                "subject": self.subject.pk,
                "priority": "high",
                "description": "Need help on Q3",
            },
        )
        self.assertEqual(resp.status_code, 302)
        q = Query.objects.get(title="Assignment clarification")
        self.assertEqual(q.target_user, self.teacher_backup)
        self.assertIsNotNone(q.due_at)
        # Exactly one email to backup teacher (no duplicate from mailer signal)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.teacher_backup.email])
        self.assertTrue(QueryHistory.objects.filter(query=q, action="created").exists())
        self.assertTrue(QueryHistory.objects.filter(query=q, action="assigned").exists())

    def test_on_leave_cycle_protection_falls_back_to_unassigned(self):
        self.teacher_main.profile.on_leave = True
        self.teacher_main.profile.backup_user = self.teacher_backup
        self.teacher_main.profile.save()

        self.teacher_backup.profile.on_leave = True
        self.teacher_backup.profile.backup_user = self.teacher_main
        self.teacher_backup.profile.save()

        self.client.force_login(self.student)
        self.client.post(
            reverse("queries:create"),
            {
                "title": "Cycle test",
                "category": self.category.pk,
                "subject": self.subject.pk,
                "priority": "medium",
                "description": "Testing cycle",
            },
        )
        q = Query.objects.get(title="Cycle test")
        self.assertIsNone(q.target_user)

    def test_internal_note_hidden_from_student_but_visible_to_teacher(self):
        q = Query.objects.create(
            title="Exam issue",
            description="Marks mismatch",
            created_by=self.student,
            target_user=self.teacher_main,
            note="SECRET_ADMIN_NOTE_123",
        )

        self.client.force_login(self.student)
        resp = self.client.get(reverse("queries:detail", args=[q.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, "SECRET_ADMIN_NOTE_123")

        self.client.force_login(self.teacher_main)
        resp = self.client.get(reverse("queries:detail", args=[q.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "SECRET_ADMIN_NOTE_123")

    def test_status_change_reopen_rate_and_escalation(self):
        q = Query.objects.create(
            title="Lab grading",
            description="Please review",
            created_by=self.student,
            target_user=self.teacher_main,
            priority="high",
        )

        # Unrelated teacher cannot change status or escalate
        self.client.force_login(self.teacher_backup)
        self.client.post(reverse("queries:change_status", args=[q.pk]), {"status": "resolved"})
        q.refresh_from_db()
        self.assertEqual(q.status, "new")

        # Assigned teacher resolves
        self.client.force_login(self.teacher_main)
        self.client.post(reverse("queries:change_status", args=[q.pk]), {"status": "resolved"})
        q.refresh_from_db()
        self.assertEqual(q.status, "resolved")
        self.assertIsNotNone(q.resolved_at)

        # Student rates and then reopens
        self.client.force_login(self.student)
        self.client.post(reverse("queries:rate", args=[q.pk]), {"rating": "5", "feedback": "Quick!"})
        q.refresh_from_db()
        self.assertEqual(q.rating, 5)

        self.client.post(reverse("queries:reopen", args=[q.pk]), {"reason": "Still seeing wrong grade"})
        q.refresh_from_db()
        self.assertEqual(q.status, "pending")
        self.assertIsNone(q.resolved_at)
        self.assertEqual(q.reopened_count, 1)

        # Assigned teacher escalates to admin
        self.client.force_login(self.teacher_main)
        self.client.post(reverse("queries:escalate_to_admin", args=[q.pk]))
        q.refresh_from_db()
        self.assertEqual(q.target_user, self.admin_user)
        self.assertEqual(q.status, "in_review")
        self.assertTrue(QueryHistory.objects.filter(query=q, action="escalated").exists())

    def test_search_filter_and_faq_and_canned_responses(self):
        q1 = Query.objects.create(
            title="WiFi not working",
            description="Hostel block A",
            created_by=self.student,
            priority="high",
            due_at=timezone.now() - timedelta(hours=2),
        )
        Query.objects.create(
            title="Library card",
            description="Renewal",
            created_by=self.student,
            priority="low",
        )
        FAQEntry.objects.create(
            question="How to reset WiFi?",
            answer="Visit IT portal.",
            category=self.category,
            is_published=True,
        )
        CannedResponse.objects.create(
            title="Standard Receipt",
            body="We received your request.",
            created_by=self.teacher_main,
            is_shared=True,
        )

        self.client.force_login(self.student)
        resp = self.client.get(reverse("queries:list"), {"q": "WiFi", "overdue": "1"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(list(resp.context["open_queries"]), [q1])

        faq_resp = self.client.get(reverse("queries:faq_list"), {"q": "WiFi"})
        self.assertEqual(faq_resp.status_code, 200)
        self.assertEqual(len(faq_resp.json()["faqs"]), 1)

        # Student forbidden from canned responses, teacher allowed
        self.assertEqual(self.client.get(reverse("queries:canned_responses_json")).status_code, 403)
        self.client.force_login(self.teacher_main)
        canned_resp = self.client.get(reverse("queries:canned_responses_json"))
        self.assertEqual(canned_resp.status_code, 200)
        self.assertEqual(len(canned_resp.json()["canned_responses"]), 1)
