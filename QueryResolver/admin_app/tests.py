from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from queries.models import Query, QueryHistory
from subjects.models import Department
from .models import AuditLog, Category

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AdminAssignQueryTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Mathematics", code="MATH")
        self.cat = Category.objects.create(name="Exam", department=self.dept)

        self.admin = User.objects.create_superuser(
            username="adm1", email="adm@example.com", password="Password123!"
        )
        self.student = User.objects.create_user(
            username="stu_adm", email="sa@example.com", password="Password123!"
        )
        self.teacher = User.objects.create_user(
            username="t_math", email="tm@example.com", password="Password123!"
        )
        self.teacher.profile.role = "teacher"
        self.teacher.profile.department = self.dept
        self.teacher.profile.save()

        self.backup = User.objects.create_user(
            username="t_math_bak", email="tmb@example.com", password="Password123!"
        )
        self.backup.profile.role = "teacher"
        self.backup.profile.department = self.dept
        self.backup.profile.save()

    def test_assign_query_resolves_department_and_on_leave_backup(self):
        self.teacher.profile.on_leave = True
        self.teacher.profile.backup_user = self.backup
        self.teacher.profile.save()

        q = Query.objects.create(
            title="Revaluation",
            description="Paper check",
            created_by=self.student,
            category=self.cat,
        )

        self.client.force_login(self.admin)
        get_resp = self.client.get(reverse("admin_app:assign_query", args=[q.pk]))
        self.assertEqual(get_resp.status_code, 200)

        post_resp = self.client.post(
            reverse("admin_app:assign_query", args=[q.pk]),
            {
                "department": self.dept.pk,
                "department_user": self.teacher.pk,
                "status": "pending",
            },
        )
        self.assertRedirects(post_resp, reverse("admin_app:unassigned_queries"))
        q.refresh_from_db()
        self.assertEqual(q.target_user, self.backup)
        self.assertEqual(q.status, "pending")
        self.assertTrue(AuditLog.objects.filter(action="assign_query", target=f"query:{q.pk}").exists())
        self.assertTrue(QueryHistory.objects.filter(query=q, action="assigned").exists())
