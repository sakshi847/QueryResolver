from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from admin_app.models import Category
from queries.models import Query
from subjects.models import Department, Subject

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ReportsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="rep_admin", email="ra@example.com", password="Password123!"
        )
        self.student = User.objects.create_user(
            username="rep_stud", email="rs@example.com", password="Password123!"
        )
        self.dept = Department.objects.create(name="Physics", code="PHY")
        self.subj = Subject.objects.create(name="Optics", code="PHY101", department=self.dept)
        self.cat = Category.objects.create(name="Lab", department=self.dept)

        now = timezone.now()
        self.q1 = Query.objects.create(
            title="=SUM(A1:A2)",
            description="Formula injection test",
            created_by=self.student,
            category=self.cat,
            subject=self.subj,
            priority="high",
            status="resolved",
            rating=4,
            created_at=now - timedelta(hours=5),
            resolved_at=now - timedelta(hours=1),
        )
        self.q2 = Query.objects.create(
            title="Overdue ticket",
            description="Open and past SLA",
            created_by=self.student,
            category=self.cat,
            priority="high",
            status="new",
            due_at=now - timedelta(hours=1),
        )

    def test_dashboard_metrics_and_csv_export_formula_sanitization(self):
        self.client.force_login(self.admin)

        dash_resp = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(dash_resp.context["total_queries"], 2)
        self.assertEqual(dash_resp.context["resolved_count"], 1)
        self.assertEqual(dash_resp.context["overdue_count"], 1)
        self.assertEqual(dash_resp.context["avg_rating"], 4.0)

        csv_resp = self.client.get(reverse("reports:export_queries_csv"))
        self.assertEqual(csv_resp.status_code, 200)
        body = csv_resp.content.decode("utf-8")
        self.assertIn("'=SUM(A1:A2)", body)
        self.assertIn("Overdue ticket", body)
