# queries/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.urls import reverse
from django.db.models import Q

from .models import Query, Comment, CannedResponse, FAQEntry
from .forms import QueryCreateForm, CommentForm
from .utils import (
    apply_query_filters,
    auto_route_query_assignee,
    record_query_history,
    save_validated_attachments,
    user_label,
)

User = get_user_model()

try:
    from notifications.utils import send_mail_notification
except Exception:
    def send_mail_notification(*args, **kwargs):
        return False

try:
    from notifications.signals import _create_notification
except Exception:
    def _create_notification(*args, **kwargs):
        return None


def _get_attachment_model():
    try:
        return apps.get_model("attachments", "Attachment")
    except LookupError:
        return None


def _user_label(user):
    return user_label(user)


@login_required
def list_queries(request):
    user = request.user
    profile = getattr(user, "profile", None)
    role = getattr(profile, "role", None) if profile else None

    if role == "student":
        base_qs = Query.objects.filter(created_by=user)
    elif role == "teacher":
        base_qs = Query.objects.filter(target_user=user)
    elif role == "admin" or user.is_staff or user.is_superuser:
        base_qs = Query.objects.all()
    else:
        base_qs = Query.objects.filter(created_by=user)

    base_qs = apply_query_filters(
        base_qs.select_related("category", "subject", "target_user", "created_by"),
        request.GET,
    )

    open_statuses = ["new", "pending", "in_review"]
    closed_statuses = ["resolved", "closed"]

    open_queries = base_qs.filter(status__in=open_statuses)
    closed_queries = base_qs.filter(status__in=closed_statuses)

    ctx = {
        "open_queries": open_queries,
        "closed_queries": closed_queries,
        "role": role,
    }
    return render(request, "queries/list.html", ctx)


@login_required
def create_query(request):
    if request.method == "POST":
        form = QueryCreateForm(request.POST, user=request.user)
        files = request.FILES.getlist("attachments")
        if form.is_valid():
            q = form.save(commit=False)
            q.created_by = request.user

            routed_user = auto_route_query_assignee(
                subject=q.subject,
                category=q.category,
                explicit_target=q.target_user,
            )
            q.target_user = routed_user

            q.save()
            form.save_m2m()

            record_query_history(
                q,
                action="created",
                actor=request.user,
                to_value=q.status,
                note=f"Priority: {q.priority}",
            )
            if q.target_user:
                record_query_history(
                    q,
                    action="assigned",
                    actor=request.user,
                    to_value=_user_label(q.target_user),
                )

            _, attachment_errors = save_validated_attachments(files, q, request.user)
            for err in attachment_errors:
                messages.warning(request, f"Attachment skipped — {err}")

            messages.success(request, "Query created successfully.")
            return redirect(reverse("queries:detail", args=[q.id]))
    else:
        form = QueryCreateForm(user=request.user)

    return render(request, "queries/create.html", {"form": form})


@login_required
def detail_query(request, pk):
    Attachment = _get_attachment_model()
    q = get_object_or_404(Query, pk=pk)

    user = request.user
    profile = getattr(user, "profile", None)
    role = getattr(profile, "role", None) if profile else None

    allowed = False
    if q.created_by == user:
        allowed = True
    if q.target_user == user:
        allowed = True
    if role == "admin" or user.is_staff or user.is_superuser:
        allowed = True
    if not allowed:
        messages.error(request, "You do not have permission to view this query.")
        return redirect("queries:list")

    if request.method == "POST":
        form = CommentForm(request.POST)
        files = request.FILES.getlist("attachments")
        if form.is_valid():
            text = form.cleaned_data["text"]
            Comment.objects.create(query=q, created_by=user, text=text)
            record_query_history(q, action="commented", actor=user)

            _, attachment_errors = save_validated_attachments(files, q, request.user)
            for err in attachment_errors:
                messages.warning(request, f"Attachment skipped — {err}")

            messages.success(request, "Your reply was posted.")
            return redirect(reverse("queries:detail", args=[q.id]))
    else:
        form = CommentForm()

    attachments = []
    if Attachment:
        try:
            attachments = Attachment.objects.filter(
                content_type__app_label="queries", object_id=q.id
            )
        except Exception:
            attachments = Attachment.objects.filter(
                content_type__model="query", object_id=q.id
            )

    comments = q.comments.select_related("created_by").all()
    history = q.history.select_related("actor").all()

    status_choices = Query.STATUS_CHOICES
    is_admin = role == "admin" or user.is_staff or user.is_superuser
    can_change_status = is_admin or (role == "teacher" and q.target_user == user)
    can_escalate = role == "teacher" and q.target_user == user
    canned_responses = (
        CannedResponse.objects.filter(Q(is_shared=True) | Q(created_by=user))
        if (role == "teacher" or is_admin)
        else CannedResponse.objects.none()
    )

    ctx = {
        "query": q,
        "form": form,
        "attachments": attachments,
        "comments": comments,
        "history": history,
        "canned_responses": canned_responses,
        "status_choices": status_choices,
        "can_change_status": can_change_status,
        "can_escalate": can_escalate,
        "role": "admin" if is_admin else role,
    }

    return render(request, "queries/detail.html", ctx)


@login_required
@require_POST
def change_status(request, pk):
    q = get_object_or_404(Query, pk=pk)
    user = request.user
    profile = getattr(user, "profile", None)
    role = getattr(profile, "role", None) if profile else None
    is_admin = role == "admin" or user.is_staff or user.is_superuser

    if not is_admin and not (role == "teacher" and q.target_user == user):
        messages.error(request, "You are not authorized to change status.")
        return redirect("queries:detail", pk=pk)

    new_status = request.POST.get("status")
    valid_statuses = {s[0] for s in Query.STATUS_CHOICES}
    if new_status and new_status in valid_statuses:
        old_status = q.status
        q.status = new_status
        q.save()
        if old_status != new_status:
            record_query_history(
                q,
                action="status_changed",
                actor=user,
                from_value=old_status,
                to_value=new_status,
            )
            if q.created_by and q.created_by != user:
                _create_notification(
                    recipient=q.created_by,
                    actor=user,
                    verb=f"updated query status to {dict(Query.STATUS_CHOICES).get(new_status, new_status)}",
                    target=q,
                    data={"query_id": q.pk, "title": q.title},
                )
        messages.success(request, "Status updated.")

        if new_status in ("resolved", "closed"):
            solver = q.target_user
            solver_label = _user_label(solver)
            status_label = dict(Query.STATUS_CHOICES).get(new_status, new_status)

            subject = f"[QueryResolver] Your query #{q.pk} was {status_label}"
            message_lines = [
                f"Your query has been marked as {status_label}.",
                "",
                f"Title    : {q.title}",
                f"Query ID : {q.pk}",
                f"Solved by: {solver_label}",
                "",
                "Please login to QueryResolver to see the full details.",
            ]

            to_student = getattr(q.created_by, "email", None)
            if to_student:
                try:
                    send_mail_notification(
                        subject=subject,
                        to_email=to_student,
                        context={"message": "\n".join(message_lines)},
                    )
                except Exception:
                    pass

            to_solver = getattr(solver, "email", None)
            if to_solver:
                try:
                    send_mail_notification(
                        subject=f"[QueryResolver] You resolved query #{q.pk}",
                        to_email=to_solver,
                        context={"message": "\n".join(message_lines)},
                    )
                except Exception:
                    pass
    else:
        messages.error(request, "Invalid status.")
    return redirect("queries:detail", pk=pk)


@login_required
@require_POST
def escalate_to_admin(request, pk):

    q = get_object_or_404(Query, pk=pk)
    user = request.user
    profile = getattr(user, "profile", None)
    role = getattr(profile, "role", None) if profile else None

    if role != "teacher" or q.target_user != user:
        messages.error(request, "Only the assigned teacher can escalate this query.")
        return redirect("queries:detail", pk=pk)

    admin_user = (
        User.objects.filter(is_superuser=True, is_active=True).order_by("id").first()
        or User.objects.filter(profile__role="admin", is_active=True).order_by("id").first()
    )
    if not admin_user:
        messages.error(request, "No admin user found to escalate to.")
        return redirect("queries:detail", pk=pk)

    old_assignee = q.target_user
    q.target_user = admin_user
    if any(s[0] == "in_review" for s in Query.STATUS_CHOICES):
        q.status = "in_review"
    q.save()

    record_query_history(
        q,
        action="escalated",
        actor=user,
        from_value=_user_label(old_assignee),
        to_value=_user_label(admin_user),
    )

    _create_notification(
        recipient=admin_user,
        actor=user,
        verb="escalated a query to admin",
        target=q,
        data={"query_id": q.pk, "title": q.title},
    )
    if q.created_by and q.created_by != user:
        _create_notification(
            recipient=q.created_by,
            actor=user,
            verb="escalated your query to admin",
            target=q,
            data={"query_id": q.pk, "title": q.title},
        )

    admin_email = getattr(admin_user, "email", None)
    student_email = getattr(q.created_by, "email", None)

    subject = f"[QueryResolver] Query escalated to admin: #{q.pk} — {q.title}"
    message_lines = [
        f"The query has been escalated to admin by {_user_label(user)}.",
        "",
        f"Title    : {q.title}",
        f"Query ID : {q.pk}",
        f"Previous assignee: {_user_label(old_assignee)}",
        f"New assignee     : {_user_label(admin_user)}",
        "",
        "Please login to QueryResolver to view and respond.",
    ]
    msg = "\n".join(message_lines)

    if admin_email:
        try:
            send_mail_notification(
                subject=subject,
                to_email=admin_email,
                context={"message": msg},
            )
        except Exception:
            pass

    if student_email:
        try:
            send_mail_notification(
                subject=subject,
                to_email=student_email,
                context={"message": msg},
            )
        except Exception:
            pass

    messages.success(
        request,
        f"Query escalated to admin ({admin_user.username}).",
    )
    return redirect("queries:detail", pk=pk)


@login_required
@require_POST
def reopen_query(request, pk):
    """Allow the query creator (or admin) to reopen a resolved/closed query."""
    q = get_object_or_404(Query, pk=pk)
    user = request.user
    profile = getattr(user, "profile", None)
    role = getattr(profile, "role", None) if profile else None
    is_admin = role == "admin" or user.is_staff or user.is_superuser

    if q.created_by != user and not is_admin:
        messages.error(request, "You are not authorized to reopen this query.")
        return redirect("queries:detail", pk=pk)

    if q.status not in ("resolved", "closed"):
        messages.error(request, "Only resolved or closed queries can be reopened.")
        return redirect("queries:detail", pk=pk)

    old_status = q.status
    q.status = "pending"
    q.reopened_count += 1
    q.save()

    reason = (request.POST.get("reason") or "").strip()
    if reason:
        Comment.objects.create(query=q, created_by=user, text=f"[Reopened] {reason}")

    record_query_history(
        q,
        action="reopened",
        actor=user,
        from_value=old_status,
        to_value="pending",
        note=reason,
    )

    if q.target_user and q.target_user != user:
        _create_notification(
            recipient=q.target_user,
            actor=user,
            verb="reopened a query",
            target=q,
            data={"query_id": q.pk, "title": q.title},
        )

    messages.success(request, "Query has been reopened.")
    return redirect("queries:detail", pk=pk)


@login_required
@require_POST
def rate_query(request, pk):
    """Allow the query creator to submit a 1-5 satisfaction rating on a resolved/closed query."""
    q = get_object_or_404(Query, pk=pk)
    if q.created_by != request.user:
        messages.error(request, "Only the query creator can rate this resolution.")
        return redirect("queries:detail", pk=pk)

    if q.status not in ("resolved", "closed"):
        messages.error(request, "You can only rate resolved or closed queries.")
        return redirect("queries:detail", pk=pk)

    raw_rating = (request.POST.get("rating") or "").strip()
    try:
        rating_val = int(raw_rating)
    except ValueError:
        rating_val = 0

    if rating_val < 1 or rating_val > 5:
        messages.error(request, "Rating must be a number between 1 and 5.")
        return redirect("queries:detail", pk=pk)

    feedback = (request.POST.get("feedback") or "").strip()
    q.rating = rating_val
    q.feedback = feedback
    q.save(update_fields=["rating", "feedback", "updated_at"])

    record_query_history(
        q,
        action="rated",
        actor=request.user,
        to_value=f"{rating_val}/5",
        note=feedback,
    )

    messages.success(request, "Thank you for your feedback.")
    return redirect("queries:detail", pk=pk)


@login_required
def faq_list(request):
    """JSON/searchable endpoint for published FAQ entries."""
    qs = FAQEntry.objects.filter(is_published=True).select_related("category")
    q_text = (request.GET.get("q") or "").strip()
    if q_text:
        qs = qs.filter(Q(question__icontains=q_text) | Q(answer__icontains=q_text))
    cat_id = (request.GET.get("category") or "").strip()
    if cat_id.isdigit():
        qs = qs.filter(category_id=int(cat_id))

    data = [
        {
            "id": faq.id,
            "question": faq.question,
            "answer": faq.answer,
            "category": faq.category.name if faq.category else None,
        }
        for faq in qs
    ]
    return JsonResponse({"faqs": data})


@login_required
def canned_responses_json(request):
    """Return reusable reply templates for teachers and admins."""
    user = request.user
    profile = getattr(user, "profile", None)
    role = getattr(profile, "role", None) if profile else None
    if role not in ("teacher", "admin") and not user.is_staff and not user.is_superuser:
        return JsonResponse({"detail": "Forbidden"}, status=403)

    qs = CannedResponse.objects.filter(Q(is_shared=True) | Q(created_by=user)).select_related("category")
    data = [
        {
            "id": item.id,
            "title": item.title,
            "body": item.body,
            "category": item.category.name if item.category else None,
        }
        for item in qs
    ]
    return JsonResponse({"canned_responses": data})


