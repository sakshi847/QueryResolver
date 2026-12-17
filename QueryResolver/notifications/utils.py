# notifications/utils.py
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string


def send_mail_notification(subject, to_email, context=None, template_txt=None):
    if not to_email:
        return False

    if isinstance(to_email, str):
        to_email = [to_email]

    context = context or {}

    if template_txt:
        message = render_to_string(template_txt, context)
    else:
        message = context.get("message", "You have a new notification from QueryResolver.")

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", None)
    if not from_email:
        from_email = getattr(settings, "EMAIL_HOST_USER", "noreply@example.com")

    try:
        send_mail(
            subject,
            message,
            from_email,
            to_email,
            fail_silently=False,
        )
        return True
    except Exception as e:
        print("Email sending error:", e)
        return False
