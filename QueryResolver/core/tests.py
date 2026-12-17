import tempfile
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import PasswordResetOTP
from admin_app.models import Category
from attachments.models import Attachment
from notifications.models import Notification
from queries.models import CannedResponse, FAQEntry, Query
from subjects.models import Department, Subject

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class EndToEndAllRolesTests(TestCase):
    def test_full_end_to_end_admin_teacher_student_workflows(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(MEDIA_ROOT=tmpdir):
                # 1. Public pages
                self.assertEqual(self.client.get(reverse("core:home")).status_code, 200)
                self.assertEqual(self.client.get(reverse("accounts:login")).status_code, 200)
                self.assertEqual(self.client.get(reverse("accounts:register_student")).status_code, 200)

                # 2. Student self-registration
                reg_resp = self.client.post(
                    reverse("accounts:register_student"),
                    {
                        "username": "e2e_student_1",
                        "email": "e2e_s1@example.com",
                        "first_name": "Test",
                        "middle_name": "M",
                        "last_name": "Student",
                        "class_year": "FY",
                        "roll_number": "101",
                        "semester": "1",
                        "password1": "TestPass123!",
                        "password2": "TestPass123!",
                    },
                )
                self.assertRedirects(reg_resp, reverse("accounts:login"))
                student1 = User.objects.get(username="e2e_student_1")

                # Second student for isolation checks
                student2 = User.objects.create_user(
                    username="e2e_student_2",
                    email="e2e_s2@example.com",
                    password="TestPass123!",
                )
                student2.profile.role = "student"
                student2.profile.save()

                # 3. Admin creates departments, subjects, categories, teachers, and routes queries
                admin_user = User.objects.create_superuser(
                    username="e2e_admin",
                    email="e2e_admin@example.com",
                    password="AdminPass123!",
                )
                self.assertTrue(
                    self.client.login(username="e2e_admin", password="AdminPass123!")
                )
                self.assertRedirects(
                    self.client.get(reverse("core:dashboard_redirect")),
                    reverse("admin_app:dashboard"),
                )
                self.assertEqual(self.client.get(reverse("admin_app:dashboard")).status_code, 200)

                # Create Department & Subject
                self.assertEqual(self.client.get(reverse("subjects:department_create")).status_code, 200)
                dept_resp = self.client.post(
                    reverse("subjects:department_create"),
                    {"name": "E2E Engineering", "code": "ENG", "description": "Dept", "status": True},
                )
                self.assertRedirects(dept_resp, reverse("subjects:departments_list"))
                dept = Department.objects.get(code="ENG")
                self.assertEqual(self.client.get(reverse("subjects:departments_list")).status_code, 200)
                self.assertEqual(
                    self.client.get(reverse("subjects:department_edit", args=[dept.pk])).status_code,
                    200,
                )

                self.assertEqual(self.client.get(reverse("subjects:subject_create")).status_code, 200)
                subj_resp = self.client.post(
                    reverse("subjects:subject_create"),
                    {
                        "name": "E2E Mechanics",
                        "code": "ENG101",
                        "department": dept.pk,
                        "description": "Subj",
                        "is_active": True,
                    },
                )
                self.assertRedirects(subj_resp, reverse("subjects:subjects_list"))
                subj = Subject.objects.get(code="ENG101")
                self.assertEqual(self.client.get(reverse("subjects:subjects_list")).status_code, 200)
                self.assertEqual(
                    self.client.get(reverse("subjects:subjects_by_department", args=[dept.pk])).status_code,
                    200,
                )
                self.assertEqual(
                    self.client.get(reverse("subjects:subject_edit", args=[subj.pk])).status_code,
                    200,
                )

                # Create Category
                self.assertEqual(self.client.get(reverse("admin_app:create_category")).status_code, 200)
                cat_resp = self.client.post(
                    reverse("admin_app:create_category"),
                    {"name": "E2E Coursework", "description": "Course issues", "department": dept.pk},
                )
                self.assertRedirects(cat_resp, reverse("admin_app:categories"))
                cat = Category.objects.get(name="E2E Coursework")
                self.assertEqual(self.client.get(reverse("admin_app:categories")).status_code, 200)

                # Admin creates Teacher 1 & Teacher 2 via admin_create_user
                self.assertEqual(self.client.get(reverse("accounts:admin_create_user")).status_code, 200)
                for uname, mail_addr in [
                    ("e2e_teacher_1", "e2e_t1@example.com"),
                    ("e2e_teacher_2", "e2e_t2@example.com"),
                ]:
                    resp = self.client.post(
                        reverse("accounts:admin_create_user"),
                        {
                            "username": uname,
                            "email": mail_addr,
                            "first_name": "Prof",
                            "last_name": uname,
                            "password1": "TeachPass123!",
                            "password2": "TeachPass123!",
                            "role": "teacher",
                            "is_staff": False,
                            "is_superuser": False,
                        },
                    )
                    self.assertRedirects(resp, reverse("accounts:teacher_list"))

                teacher1 = User.objects.get(username="e2e_teacher_1")
                teacher2 = User.objects.get(username="e2e_teacher_2")
                self.assertEqual(self.client.get(reverse("accounts:teacher_list")).status_code, 200)
                self.assertEqual(self.client.get(reverse("admin_app:users")).status_code, 200)

                # Edit teacher profiles (department, direct tickets, leave backup)
                for t in (teacher1, teacher2):
                    t.profile.department = dept
                    t.profile.save()

                self.assertEqual(
                    self.client.get(reverse("admin_app:edit_user_role", args=[teacher1.pk])).status_code,
                    200,
                )
                self.client.post(
                    reverse("admin_app:edit_user_role", args=[teacher1.pk]),
                    {
                        "role": "teacher",
                        "can_receive_direct_tickets": "on",
                        "backup_user": str(teacher2.pk),
                    },
                )
                self.client.post(
                    reverse("admin_app:edit_user_role", args=[teacher2.pk]),
                    {
                        "role": "teacher",
                        "can_receive_direct_tickets": "on",
                    },
                )

                # Assign Teacher 1 to Subject
                self.assertEqual(self.client.get(reverse("admin_app:assign_teacher")).status_code, 200)
                self.client.post(
                    reverse("admin_app:assign_teacher"),
                    {"teacher": teacher1.pk, "subject": subj.pk},
                )

                # Seed FAQ & CannedResponse
                FAQEntry.objects.create(
                    question="E2E FAQ Question",
                    answer="E2E FAQ Answer",
                    category=cat,
                    is_published=True,
                )
                CannedResponse.objects.create(
                    title="E2E Template",
                    body="Thank you for reaching out.",
                    category=cat,
                    created_by=teacher1,
                    is_shared=True,
                )

                # 4. Student logs in & tests all student flows
                self.client.logout()
                self.assertTrue(self.client.login(username="e2e_student_1", password="TestPass123!"))
                self.assertRedirects(
                    self.client.get(reverse("core:dashboard_redirect")),
                    reverse("student_app:dashboard"),
                )
                self.assertEqual(self.client.get(reverse("student_app:dashboard")).status_code, 200)
                self.assertEqual(self.client.get(reverse("student_app:my_queries")).status_code, 200)
                self.assertEqual(self.client.get(reverse("student_app:new_query")).status_code, 200)
                self.assertEqual(self.client.get(reverse("queries:list")).status_code, 200)
                self.assertEqual(self.client.get(reverse("queries:create")).status_code, 200)

                # Role isolation for student
                self.assertEqual(self.client.get(reverse("teacher_app:dashboard")).status_code, 302)
                self.assertEqual(self.client.get(reverse("admin_app:dashboard")).status_code, 302)
                self.assertEqual(self.client.get(reverse("reports:dashboard")).status_code, 302)

                # Student creates auto-routed query with valid attachment
                upload = SimpleUploadedFile("evidence.txt", b"sample data", content_type="text/plain")
                create_resp = self.client.post(
                    reverse("student_app:new_query"),
                    {
                        "title": "E2E Student Query",
                        "category": cat.pk,
                        "subject": subj.pk,
                        "priority": "high",
                        "description": "Need clarification on topic 1.",
                        "attachments": upload,
                    },
                )
                q1 = Query.objects.get(title="E2E Student Query")
                self.assertRedirects(create_resp, reverse("queries:detail", args=[q1.pk]))
                self.assertEqual(q1.target_user, teacher1)

                # Student views detail, downloads attachment, posts reply
                self.assertEqual(
                    self.client.get(reverse("student_app:query_detail", args=[q1.pk])).status_code,
                    200,
                )
                self.assertEqual(
                    self.client.get(reverse("queries:detail", args=[q1.pk])).status_code,
                    200,
                )
                att = Attachment.objects.get(object_id=q1.pk)
                dl_resp = self.client.get(reverse("attachments:download", args=[att.pk]))
                self.assertEqual(dl_resp.status_code, 200)
                dl_resp.close()

                self.client.post(
                    reverse("student_app:query_detail", args=[q1.pk]),
                    {"comment": "Adding extra info."},
                )
                self.assertEqual(q1.comments.count(), 1)

                # Student creates an unassigned query for Admin to route
                q_unassigned = Query.objects.create(
                    title="E2E General Ticket",
                    description="Needs admin assignment",
                    created_by=student1,
                    category=cat,
                    priority="medium",
                )

                # Profile & edit profile + FAQ
                self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 200)
                self.assertEqual(self.client.get(reverse("accounts:edit_profile")).status_code, 200)
                self.client.post(
                    reverse("accounts:edit_profile"),
                    {"first_name": "Updated", "last_name": "Student", "email": "e2e_s1@example.com"},
                )
                self.assertEqual(self.client.get(reverse("queries:faq_list")).status_code, 200)

                # Student 2 cannot view Student 1's query or download attachment
                self.client.force_login(student2)
                self.assertEqual(
                    self.client.get(reverse("student_app:query_detail", args=[q1.pk])).status_code,
                    302,
                )
                self.assertEqual(
                    self.client.get(reverse("attachments:download", args=[att.pk])).status_code,
                    403,
                )

                # 5. Teacher 1 logs in & tests all teacher flows
                self.client.logout()
                self.assertTrue(self.client.login(username="e2e_teacher_1", password="TeachPass123!"))
                self.assertRedirects(
                    self.client.get(reverse("core:dashboard_redirect")),
                    reverse("teacher_app:dashboard"),
                )
                self.assertEqual(self.client.get(reverse("teacher_app:dashboard")).status_code, 200)
                self.assertEqual(self.client.get(reverse("teacher_app:assigned_list")).status_code, 200)
                self.assertEqual(
                    self.client.get(reverse("teacher_app:query_detail", args=[q1.pk])).status_code,
                    200,
                )
                self.assertEqual(
                    self.client.get(reverse("teacher_app:respond_to_query", args=[q1.pk])).status_code,
                    200,
                )
                self.assertEqual(
                    self.client.get(reverse("teacher_app:new_query_to_admin")).status_code,
                    200,
                )
                self.assertEqual(
                    self.client.get(reverse("queries:canned_responses_json")).status_code,
                    200,
                )

                # Notifications for Teacher 1
                self.assertEqual(self.client.get(reverse("notifications:list")).status_code, 200)
                notif_json = self.client.get(reverse("notifications:unread_count_json")).json()
                self.assertGreaterEqual(notif_json["unread_count"], 1)
                first_notif = Notification.objects.filter(recipient=teacher1, unread=True).first()
                self.client.get(reverse("notifications:mark_read", args=[first_notif.pk]))
                self.client.post(reverse("notifications:mark_all_read"))
                self.assertEqual(
                    Notification.objects.filter(recipient=teacher1, unread=True).count(),
                    0,
                )

                # Teacher 1 responds and resolves q1
                self.client.post(
                    reverse("teacher_app:respond_to_query", args=[q1.pk]),
                    {"response": "Here is the answer.", "status": "resolved"},
                )
                q1.refresh_from_db()
                self.assertEqual(q1.status, "resolved")

                # Teacher 1 submits a ticket to Admin
                self.client.post(
                    reverse("teacher_app:new_query_to_admin"),
                    {
                        "title": "E2E Teacher to Admin",
                        "category": cat.pk,
                        "priority": "medium",
                        "target_person": "",
                        "description": "Projector issue",
                        "note_for_admin": "Room 204",
                    },
                )
                self.assertTrue(Query.objects.filter(title="E2E Teacher to Admin").exists())

                # Role isolation for teacher
                self.assertEqual(self.client.get(reverse("student_app:dashboard")).status_code, 302)
                self.assertEqual(self.client.get(reverse("admin_app:dashboard")).status_code, 302)

                # 6. Student rates, reopens, then Teacher 1 forwards to Teacher 2, Teacher 2 escalates to Admin
                self.client.force_login(student1)
                self.client.post(reverse("queries:rate", args=[q1.pk]), {"rating": "5", "feedback": "Great"})
                self.client.post(reverse("queries:reopen", args=[q1.pk]), {"reason": "Follow-up"})
                q1.refresh_from_db()
                self.assertEqual(q1.status, "pending")
                self.assertEqual(q1.reopened_count, 1)

                self.client.force_login(teacher1)
                self.client.post(
                    reverse("teacher_app:respond_to_query", args=[q1.pk]),
                    {"response": "Forwarding to colleague.", "forward_to": str(teacher2.pk)},
                )
                q1.refresh_from_db()
                self.assertEqual(q1.target_user, teacher2)

                self.client.force_login(teacher2)
                self.client.post(reverse("queries:escalate_to_admin", args=[q1.pk]))
                q1.refresh_from_db()
                self.assertEqual(q1.target_user, admin_user)

                # 7. Admin assigns unassigned query, resolves escalated query, checks reports & CSV exports
                self.client.force_login(admin_user)
                self.assertEqual(self.client.get(reverse("admin_app:unassigned_queries")).status_code, 200)
                self.assertEqual(
                    self.client.get(reverse("admin_app:assign_query", args=[q_unassigned.pk])).status_code,
                    200,
                )
                self.client.post(
                    reverse("admin_app:assign_query", args=[q_unassigned.pk]),
                    {
                        "department": dept.pk,
                        "department_user": teacher1.pk,
                        "status": "pending",
                    },
                )
                q_unassigned.refresh_from_db()
                self.assertEqual(q_unassigned.target_user, teacher1)

                self.client.post(
                    reverse("queries:change_status", args=[q1.pk]),
                    {"status": "closed"},
                )
                q1.refresh_from_db()
                self.assertEqual(q1.status, "closed")

                self.assertEqual(self.client.get(reverse("reports:dashboard")).status_code, 200)
                self.assertEqual(self.client.get(reverse("reports:export_summary_csv")).status_code, 200)
                self.assertEqual(self.client.get(reverse("reports:export_departments_csv")).status_code, 200)
                self.assertEqual(self.client.get(reverse("reports:export_queries_csv")).status_code, 200)

                # 8. OTP Password Reset end-to-end
                self.client.logout()
                self.client.post(reverse("accounts:password_reset"), {"email": "e2e_s1@example.com"})
                otp_obj = PasswordResetOTP.objects.get(user=student1, is_used=False)
                self.client.post(reverse("accounts:verify_otp"), {"otp": otp_obj.otp})
                self.client.post(
                    reverse("accounts:set_new_password"),
                    {"password1": "NewE2EPass123!", "password2": "NewE2EPass123!"},
                )
                self.assertTrue(self.client.login(username="e2e_student_1", password="NewE2EPass123!"))

    def test_seed_demo_command_is_idempotent(self):
        call_command("seed_demo")
        call_command("seed_demo")
        self.assertEqual(User.objects.filter(username="demo_admin").count(), 1)
        self.assertEqual(User.objects.filter(username="demo_teacher").count(), 1)
        self.assertEqual(User.objects.filter(username="demo_student").count(), 1)
