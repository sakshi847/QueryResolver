# notifications/signals.py

import json
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.apps import apps
from django.conf import settings


def _create_notification(recipient, actor, verb, target=None, data=None):
   
    if not recipient:
        return

    Notification = apps.get_model("notifications", "Notification")
    ContentType = apps.get_model("contenttypes", "ContentType")

    actor_ct = None
    actor_id = None
    target_ct = None
    target_id = None

    if actor is not None:
        actor_ct = ContentType.objects.get_for_model(actor.__class__)
        actor_id = actor.pk

    if target is not None:
        target_ct = ContentType.objects.get_for_model(target.__class__)
        target_id = target.pk

    data = data or {}
    try:
        data_json = json.dumps(data)
    except Exception:
        data_json = "{}"

    Notification.objects.create(
        recipient=recipient,
        actor_content_type=actor_ct,
        actor_object_id=actor_id,
        verb=verb,
        target_content_type=target_ct,
        target_object_id=target_id,
        data=data_json,
    )


def register_query_signals():
    try:
        Query = apps.get_model("queries", "Query")
    except LookupError:
        return

    try:
        Comment = apps.get_model("queries", "Comment")
    except LookupError:
        Comment = None

    try:
        from notifications.utils import send_mail_notification
    except Exception:  
        def send_mail_notification(*args, **kwargs):
            return False

    @receiver(post_save, sender=Query)
    def query_post_save(sender, instance, created, **kwargs):
       
        if not created:
            return

        created_by = getattr(instance, "created_by", None)
        target_user = getattr(instance, "target_user", None)

        def _user_label(u):
            if not u:
                return "Unknown"
            full = u.get_full_name()
            return full or u.username

        if target_user:
        
            try:
                _create_notification(
                    recipient=target_user,
                    actor=created_by,
                    verb="created a query assigned to you",
                    target=instance,
                    data={"query_id": instance.pk, "title": instance.title},
                )
            except Exception:
                pass

            to_email = getattr(target_user, "email", None)
            if to_email:
                subject = f"[QueryResolver] New query assigned: #{instance.pk} — {instance.title}"
                message_lines = [
                    f"A new query has been assigned to you.",
                    "",
                    f"Title      : {instance.title}",
                    f"Query ID   : {instance.pk}",
                    f"Created by : {_user_label(created_by)}",
                    f"Priority   : {instance.get_priority_display()}",
                    f"Category   : {getattr(instance.category, 'name', '—')}",
                    f"Subject    : {getattr(instance.subject, 'name', '—')}",
                    "",
                    "Please login to QueryResolver to view and respond.",
                ]
                try:
                    send_mail_notification(
                        subject=subject,
                        to_email=to_email,
                        context={"message": "\n".join(message_lines)},
                    )
                except Exception:
                    pass
            return

        try:
            if "." in settings.AUTH_USER_MODEL:
                app_label, model_name = settings.AUTH_USER_MODEL.split(".")
                User = apps.get_model(app_label, model_name)
            else:
                User = apps.get_model("auth", "User")

            admins = User.objects.filter(profile__role="admin")
            for admin in admins:
                try:
                    _create_notification(
                        recipient=admin,
                        actor=created_by,
                        verb="created an unassigned query",
                        target=instance,
                        data={"query_id": instance.pk, "title": instance.title},
                    )
                except Exception:
                    pass

                to_email = getattr(admin, "email", None)
                if to_email:
                    subject = f"[QueryResolver] New unassigned query: #{instance.pk} — {instance.title}"
                    message_lines = [
                        "A new query has been created and is currently UNASSIGNED.",
                        "",
                        f"Title      : {instance.title}",
                        f"Query ID   : {instance.pk}",
                        f"Created by : {_user_label(created_by)}",
                        f"Priority   : {instance.get_priority_display()}",
                        f"Category   : {getattr(instance.category, 'name', '—')}",
                        f"Subject    : {getattr(instance.subject, 'name', '—')}",
                        "",
                        "Please login to QueryResolver and assign this query.",
                    ]
                    try:
                        send_mail_notification(
                            subject=subject,
                            to_email=to_email,
                            context={"message": "\n".join(message_lines)},
                        )
                    except Exception:
                        pass
        except Exception:
            pass

    if Comment is not None:

        @receiver(post_save, sender=Comment)
        def comment_post_save(sender, instance, created, **kwargs):
            if not created:
                return

            q = getattr(instance, "query", None)
            if not q:
                return

            def _user_label(u):
                if not u:
                    return "Unknown"
                full = u.get_full_name()
                return full or u.username

            recipients = set()
            if getattr(q, "created_by", None) and q.created_by != instance.created_by:
                recipients.add(q.created_by)
            if getattr(q, "target_user", None) and q.target_user != instance.created_by:
                recipients.add(q.target_user)

            for r in recipients:
                try:
                    _create_notification(
                        recipient=r,
                        actor=instance.created_by,
                        verb="replied on a query",
                        target=instance,
                        data={"query_id": q.pk, "comment_id": instance.pk},
                    )
                except Exception:
                    pass

                try:
                    to_email = getattr(r, "email", None)
                    if not to_email:
                        continue

                    subject = f"[QueryResolver] New reply on query #{q.pk}: {q.title}"

                    text_preview = instance.text.strip()
                    if len(text_preview) > 300:
                        text_preview = text_preview[:300] + "..."

                    message_lines = [
                        f"{_user_label(instance.created_by)} replied on a query.",
                        "",
                        f"Query ID : {q.pk}",
                        f"Title    : {q.title}",
                        "",
                        "Reply:",
                        text_preview,
                        "",
                        "Please login to QueryResolver to view full details and respond.",
                    ]

                    send_mail_notification(
                        subject=subject,
                        to_email=to_email,
                        context={"message": "\n".join(message_lines)},
                    )
                except Exception:
                    pass

register_query_signals()
