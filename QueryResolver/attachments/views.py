# attachments/views.py
import mimetypes

from django.shortcuts import get_object_or_404, redirect
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.utils.http import url_has_allowed_host_and_scheme
from django.apps import apps

from .models import Attachment


def _user_can_access_attachment(user, attachment):
    
    if not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    if attachment.uploaded_by and attachment.uploaded_by == user:
        return True

    obj = attachment.content_object
    if not obj:
        return False

    creator = (
        getattr(obj, "created_by", None)
        or getattr(obj, "creator", None)
        or getattr(obj, "user", None)
    )
    if creator and getattr(creator, "id", None):
        try:
            if creator == user:
                return True
        except Exception:
            pass
        
    try:
        Query = apps.get_model("queries", "Query")
        if isinstance(obj, Query):
            target = getattr(obj, "target_user", None)
            if target and target == user:
                return True
            if hasattr(user, "profile") and user.profile.role in ("admin", "exam_officer"):
                return True
    except LookupError:
        pass

    return False


@login_required
def download_attachment(request, pk):
    att = get_object_or_404(Attachment, pk=pk)
    if not _user_can_access_attachment(request.user, att):
        return HttpResponseForbidden("You do not have permission to download this file.")

    file_field = att.file
    if not file_field:
        raise Http404("File not found.")

    return FileResponse(
        file_field.open("rb"),
        as_attachment=True,
        filename=att.original_name or file_field.name,
    )


@login_required
@require_POST
def delete_attachment(request, pk):
    att = get_object_or_404(Attachment, pk=pk)

    
    can_delete = False
    if request.user.is_superuser or request.user.is_staff:
        can_delete = True
    elif att.uploaded_by and att.uploaded_by == request.user:
        can_delete = True
    elif hasattr(request.user, "profile") and request.user.profile.role in ("admin", "exam_officer"):
        can_delete = True

    if not can_delete:
        return HttpResponseForbidden("Not allowed to delete this attachment.")

    candidate_next = (
        request.POST.get("next")
        or request.GET.get("next")
        or request.META.get("HTTP_REFERER")
        or "/"
    )
    if not url_has_allowed_host_and_scheme(candidate_next, allowed_hosts={request.get_host()}):
        candidate_next = "/"

    att.delete()
    return redirect(candidate_next)
