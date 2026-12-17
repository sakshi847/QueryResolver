# mailer/utils.py
from notifications.utils import send_mail_notification


def build_notification_subject(notification, data):
    title = data.get("title") or data.get("query_title")

    if title:
        return f"QueryResolver: {title}"

    if data.get("query_id") and notification.verb:
        return f"QueryResolver: Update on query #{data['query_id']}"

    if notification.verb:
        return f"QueryResolver: {notification.verb.capitalize()}"

    return "QueryResolver: New notification"


def build_notification_message(notification, data):

    lines = []

    actor = getattr(notification.actor, "username", None) or str(notification.actor or "System")
    lines.append(f"{actor} {notification.verb}.")

    if data.get("title"):
        lines.append(f"Query title: {data['title']}")
    elif data.get("query_title"):
        lines.append(f"Query title: {data['query_title']}")

    if data.get("query_id"):
        lines.append(f"Query ID: {data['query_id']}")

    lines.append("")
    lines.append("This message was sent from the QueryResolver portal.")

    return "\n".join(lines).strip()


def send_notification_email(notification):
    recipient = getattr(notification, "recipient", None)
    if not recipient:
        return False

    to_email = getattr(recipient, "email", None)
    if not to_email:
        return False

    if hasattr(notification, "get_data"):
        data = notification.get_data()
    else:
        data = {}

    subject = build_notification_subject(notification, data)
    message = build_notification_message(notification, data)

    context = {"message": message}

    return send_mail_notification(
        subject=subject,
        to_email=to_email,
        context=context,
        template_txt=None, 
    )
