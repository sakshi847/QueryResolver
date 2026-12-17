# mailer/utils.py
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string


def send_safe_mail(subject, to_email, template_name=None, context=None, fallback_message=""):

    if not to_email:
        return False

    if isinstance(to_email, str):
        recipients = [to_email]
    else:
        recipients = list(to_email)

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", None) or getattr(
        settings, "EMAIL_HOST_USER", None
    )

    if not from_email:
        from_email = "no-reply@example.com"

    context = context or {}

    if template_name:
        message = render_to_string(template_name, context)
    else:
        message = fallback_message

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=recipients,
            fail_silently=True,  
        )
        return True
    except Exception:
        return False
