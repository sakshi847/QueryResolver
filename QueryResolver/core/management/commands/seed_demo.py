import os
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from admin_app.models import Category
from subjects.models import Department, Subject, TeacherSubject

User = get_user_model()


class Command(BaseCommand):
    help = "Idempotently seeds demo admin, teacher, student accounts and sample department/subject/category."

    def handle(self, *args, **options):
        admin_pw = os.environ.get("DEMO_ADMIN_PASSWORD", "Admin@123")
        teacher_pw = os.environ.get("DEMO_TEACHER_PASSWORD", "Teacher@123")
        student_pw = os.environ.get("DEMO_STUDENT_PASSWORD", "Student@123")

        dept, _ = Department.objects.get_or_create(
            name="Computer Science",
            defaults={"code": "CS", "status": True},
        )
        subj, _ = Subject.objects.get_or_create(
            name="Python Programming",
            department=dept,
            defaults={"code": "CS101", "is_active": True},
        )
        Category.objects.get_or_create(
            name="Academic",
            defaults={"department": dept, "is_active": True},
        )

        admin_user, admin_created = User.objects.get_or_create(
            username="demo_admin",
            defaults={
                "email": "demo_admin@example.com",
                "first_name": "Demo",
                "last_name": "Admin",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if admin_created:
            admin_user.set_password(admin_pw)
            admin_user.save()
        admin_profile = admin_user.profile
        admin_profile.role = "admin"
        admin_profile.can_receive_direct_tickets = True
        admin_profile.save()

        teacher_user, teacher_created = User.objects.get_or_create(
            username="demo_teacher",
            defaults={
                "email": "demo_teacher@example.com",
                "first_name": "Demo",
                "last_name": "Teacher",
                "is_staff": False,
                "is_superuser": False,
            },
        )
        if teacher_created:
            teacher_user.set_password(teacher_pw)
            teacher_user.save()
        teacher_profile = teacher_user.profile
        teacher_profile.role = "teacher"
        teacher_profile.department = dept
        teacher_profile.can_receive_direct_tickets = True
        teacher_profile.save()

        TeacherSubject.objects.get_or_create(
            subject=subj,
            defaults={"teacher": teacher_profile.teacher_profile},
        )

        student_user, student_created = User.objects.get_or_create(
            username="demo_student",
            defaults={
                "email": "demo_student@example.com",
                "first_name": "Demo",
                "last_name": "Student",
                "is_staff": False,
                "is_superuser": False,
            },
        )
        if student_created:
            student_user.set_password(student_pw)
            student_user.save()
        student_profile = student_user.profile
        student_profile.role = "student"
        student_profile.department = dept
        student_profile.save()

        self.stdout.write(self.style.SUCCESS("Demo accounts and sample setup ready."))
