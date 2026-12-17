# notifications/context_processors.py
from django.apps import apps


def notifications_summary(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}

    try:
        Notification = apps.get_model("notifications", "Notification")
    except LookupError:
        return {}

    qs = Notification.objects.filter(recipient=user).order_by("-created_at")
    unread_count = qs.filter(unread=True).count()
    recent = qs[:5]

    return {
        "notifications_unread_count": unread_count,
        "notifications_recent": recent,
    }
