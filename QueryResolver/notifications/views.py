# notifications/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.apps import apps
from django.http import JsonResponse
from django.utils.http import url_has_allowed_host_and_scheme


@login_required
def list_notifications(request):
    Notification = apps.get_model("notifications", "Notification")
    qs = Notification.objects.filter(recipient=request.user).order_by("-created_at")
    return render(request, "notifications/list.html", {"notifications": qs})


@login_required
def mark_read(request, pk):
    Notification = apps.get_model("notifications", "Notification")
    n = get_object_or_404(Notification, pk=pk, recipient=request.user)
    n.mark_read()

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True})

    next_url = request.GET.get("next") or ""
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("notifications:list")


@login_required
@require_POST
def mark_all_read(request):
    Notification = apps.get_model("notifications", "Notification")
    updated = Notification.objects.filter(recipient=request.user, unread=True).update(unread=False)

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "marked_count": updated})

    return redirect("notifications:list")


@login_required
def unread_count_json(request):
    Notification = apps.get_model("notifications", "Notification")
    unread_qs = Notification.objects.filter(recipient=request.user, unread=True)
    count = unread_qs.count()
    recent = [
        {
            "id": n.id,
            "actor": str(n.actor) if n.actor else "System",
            "verb": n.verb,
            "data": n.get_data(),
            "created_at": n.created_at.isoformat(),
        }
        for n in unread_qs.order_by("-created_at")[:5]
    ]
    return JsonResponse({"unread_count": count, "recent": recent})
