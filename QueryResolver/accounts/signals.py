# accounts/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings

from .models import UserProfile, Student, Teacher


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_profile(sender, instance, created, **kwargs):
    if not created:
        return

    default_role = "admin" if (instance.is_staff or instance.is_superuser) else "student"

    UserProfile.objects.get_or_create(
        user=instance,
        defaults={"role": default_role},
    )


@receiver(post_save, sender=UserProfile)
def ensure_role_specific_models(sender, instance, created, **kwargs):
    role = instance.role

    if role == "student":
        Student.objects.get_or_create(profile=instance)
        Teacher.objects.filter(profile=instance).delete()

    elif role == "teacher":
        teacher, _ = Teacher.objects.get_or_create(
            profile=instance,
            defaults={"department": instance.department},
        )

        if teacher.department != instance.department:
            teacher.department = instance.department
            teacher.save(update_fields=["department"])

        Student.objects.filter(profile=instance).delete()

    else:
        Student.objects.filter(profile=instance).delete()
        Teacher.objects.filter(profile=instance).delete()


@receiver(post_save, sender=Teacher)
def sync_profile_department_from_teacher(sender, instance, **kwargs):
    profile = instance.profile
    if profile.department != instance.department:
        profile.department = instance.department
        profile.save(update_fields=["department"])
