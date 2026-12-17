# core/management/commands/seed_all.py
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()

class Command(BaseCommand):
    help = "Creates default superuser only. Does NOT create subjects, teachers, categories, or departments."

    def handle(self, *args, **kwargs):
        username = "admin"
        email = "gatesakship@gmail.com"
        password = "123"

        if not User.objects.filter(username=username).exists():
            User.objects.create_superuser(username, email, password)
            self.stdout.write(self.style.SUCCESS("Superuser created (admin / admin123)"))
        else:
            self.stdout.write(self.style.WARNING("Superuser already exists."))

        self.stdout.write(self.style.SUCCESS("✔ Seeding complete — Only admin created."))
