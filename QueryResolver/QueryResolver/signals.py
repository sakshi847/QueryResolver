# mailer/signals.py
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from queries.models import Query
from .utils import send_safe_mail


@receiver(post_save, sender=Query)
def query_created_email(sender, instance, created, **kwargs):
    if not created:
        return

    user = instance.created_by
    email = getattr(user, "email", None)

    if not email:
        return

    subject = f"[QueryResolver] Query #{instance.pk} submitted"
    context = {
        "user": user,
        "query": instance,
    }

    send_safe_mail(
        subject=subject,
        to_email=email,
        template_name="mailer/query_created_email.txt",
        context=context,
        fallback_message=(
            f"Your query '{instance.title}' (ID: {instance.pk}) "
            f"has been submitted with status '{instance.get_status_display()}'."
        ),
    )


@receiver(pre_save, sender=Query)
def query_resolved_email(sender, instance, **kwargs):
    

    if not instance.pk:
        return

    try:
        previous = sender.objects.get(pk=instance.pk)
    except sender.DoesNotExist:
        return
    if previous.status == "resolved" or instance.status != "resolved":
        return

    user = instance.created_by
    email = getattr(user, "email", None)

    if not email:
        return

    subject = f"[QueryResolver] Your query #{instance.pk} has been resolved"
    context = {
        "user": user,
        "query": instance,
        "old_status": previous.status,
    }

    send_safe_mail(
        subject=subject,
        to_email=email,
        template_name="mailer/query_resolved_email.txt",
        context=context,
        fallback_message=(
            f"Your query '{instance.title}' (ID: {instance.pk}) "
            "has been marked as resolved. Please check the system for details."
        ),
    )
