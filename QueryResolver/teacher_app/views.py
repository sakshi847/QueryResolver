# teacher_app/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.apps import apps
from django.contrib.auth import get_user_model

from accounts.models import UserProfile
from queries.views import _user_label
from queries.utils import (
    apply_query_filters,
    record_query_history,
    resolve_available_assignee,
    save_validated_attachments,
)
from .forms import TeacherResponseForm, TeacherCreateToAdminForm

try:
    from notifications.signals import _create_notification
except Exception:
    def _create_notification(*args, **kwargs):
        return None

User = get_user_model()


def get_model(app_label, model_name):
    try:
        return apps.get_model(app_label, model_name)
    except LookupError:
        return None


def role_required(role_name):
    def decorator(view_func):
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.error(request, "Please login first.")
                return redirect("accounts:login")

            profile = getattr(request.user, "profile", None)
            if not profile or getattr(profile, "role", None) != role_name:
                messages.error(request, "You are not allowed to access this page.")
                return redirect("core:home")

            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator



@login_required
@role_required("teacher")
def dashboard(request):

    user = request.user
    Query = apps.get_model("queries", "Query")

    open_statuses = ["new", "pending", "in_review"]
    resolved_statuses = ["resolved", "closed"]

    assigned_open = Query.objects.filter(
        target_user=user,
        status__in=open_statuses,
    ).order_by("-created_at")[:10]

    assigned_resolved = Query.objects.filter(
        target_user=user,
        status__in=resolved_statuses,
    ).order_by("-created_at")[:10]

    total_assigned = Query.objects.filter(target_user=user).count()
    pending_count = Query.objects.filter(
        target_user=user,
        status__in=open_statuses,
    ).count()
    resolved_count = Query.objects.filter(
        target_user=user,
        status__in=resolved_statuses,
    ).count()

    teachers_list = (
        UserProfile.objects.filter(role="teacher")
        .select_related("user", "department")
        .order_by("user__first_name", "user__username")
    )

    return render(
        request,
        "teacher/dashboard.html",
        {
            "assigned_open": assigned_open,
            "assigned_resolved": assigned_resolved,
            "total_assigned": total_assigned,
            "pending_count": pending_count,
            "resolved": resolved_count,   
            "teachers_list": teachers_list,
        },
    )


@login_required
@role_required("teacher")
def assigned_list(request):
    Query = get_model("queries", "Query")
    queries = []

    if Query:
        queries = (
            Query.objects.filter(target_user=request.user)
            .select_related("category", "subject", "created_by")
            .order_by("-created_at")
        )
        queries = apply_query_filters(queries, request.GET)

    return render(request, "teacher/assigned_list.html", {"queries": queries})



@login_required
@role_required("teacher")
def query_detail(request, query_id):

    Query = get_model("queries", "Query")
    Comment = get_model("queries", "Comment")
    Attachment = get_model("attachments", "Attachment")

    if not Query:
        messages.error(request, "Query system not available.")
        return redirect("teacher_app:dashboard")

    query = get_object_or_404(Query, pk=query_id)

    profile = getattr(request.user, "profile", None)
    role = getattr(profile, "role", None) if profile else None
    if query.target_user != request.user and role != "admin":
        messages.error(request, "You do not have permission to view this query.")
        return redirect("teacher_app:assigned_list")

    comments = Comment.objects.filter(query=query).order_by("created_at") if Comment else []

    attachments = []
    if Attachment:
        try:
            attachments = Attachment.objects.filter(
                content_type__model="query",
                object_id=query.id,
            )
        except Exception:
            attachments = []

    context = {
        "query": query,
        "comments": comments,
        "attachments": attachments,
    }
    return render(request, "teacher/query_detail.html", context)


@login_required
@role_required("teacher")
def respond_to_query(request, query_id):

    Query = get_model("queries", "Query")
    Comment = get_model("queries", "Comment")
    Attachment = get_model("attachments", "Attachment")

    if not Query:
        messages.error(request, "Query system not available.")
        return redirect("teacher_app:dashboard")

    query = get_object_or_404(Query, pk=query_id)

    profile = getattr(request.user, "profile", None)
    role = getattr(profile, "role", None) if profile else None
    if query.target_user != request.user and role != "admin":
        messages.error(request, "You do not have permission to respond to this query.")
        return redirect("teacher_app:assigned_list")

    if request.method == "POST":
        form = TeacherResponseForm(request.POST)
        files = request.FILES.getlist("attachments")

        if form.is_valid():
            text = form.cleaned_data["response"]
            new_status = form.cleaned_data.get("status") or None
            forward_to = form.cleaned_data.get("forward_to") or ""
            old_status = query.status

            if Comment and text:
                Comment.objects.create(
                    query=query,
                    created_by=request.user,
                    text=text,
                )
                record_query_history(query, action="commented", actor=request.user)

            if new_status and new_status != old_status:
                query.status = new_status
                record_query_history(
                    query,
                    action="status_changed",
                    actor=request.user,
                    from_value=old_status,
                    to_value=new_status,
                )
                if query.created_by and query.created_by != request.user:
                    _create_notification(
                        recipient=query.created_by,
                        actor=request.user,
                        verb=f"updated query status to {dict(Query.STATUS_CHOICES).get(new_status, new_status)}",
                        target=query,
                        data={"query_id": query.pk, "title": query.title},
                    )

            if forward_to:
                old_owner = query.target_user
                try:
                    candidate_owner = User.objects.get(pk=int(forward_to))
                    new_owner = resolve_available_assignee(candidate_owner) or candidate_owner
                    query.target_user = new_owner

                    if new_status is None:
                        query.status = "in_review"
                except Exception:
                    new_owner = None

                if new_owner:
                    record_query_history(
                        query,
                        action="forwarded",
                        actor=request.user,
                        from_value=_user_label(old_owner),
                        to_value=_user_label(new_owner),
                    )
                    if new_owner != request.user:
                        _create_notification(
                            recipient=new_owner,
                            actor=request.user,
                            verb="forwarded a query to you",
                            target=query,
                            data={"query_id": query.pk, "title": query.title},
                        )

                try:
                    from notifications.utils import send_mail_notification as _send_mail
                except Exception:
                    def _send_mail(*args, **kwargs):
                        return False

                subject = f"[QueryResolver] Query forwarded to { _user_label(new_owner) if new_owner else 'new owner' }: #{query.pk}"

                lines = [
                    f"The query has been forwarded by {request.user.get_full_name() or request.user.username}.",
                    "",
                    f"Title    : {query.title}",
                    f"Query ID : {query.pk}",
                    f"Previous assignee: { _user_label(old_owner) }",
                    f"New assignee     : { _user_label(new_owner) }",
                    "",
                    "Please login to QueryResolver to view and respond.",
                ]
                msg = "\n".join(lines)

                if new_owner and new_owner.email:
                    _send_mail(subject, new_owner.email, {"message": msg})

                if query.created_by and query.created_by.email:
                    _send_mail(subject, query.created_by.email, {"message": msg})

            query.save()

            _, attachment_errors = save_validated_attachments(files, query, request.user)
            for err in attachment_errors:
                messages.warning(request, f"Attachment skipped — {err}")

            messages.success(request, "Response posted successfully.")
            return redirect("teacher_app:query_detail", query_id=query.id)
        else:
            messages.error(request, "Please correct the form errors.")
    else:
        form = TeacherResponseForm(initial={"status": query.status})

    return render(request, "teacher/respond.html", {"form": form, "query": query})


@login_required
@role_required("teacher")
def new_query_to_admin(request):
    """
    Teacher creates a new query for Admin / Exam.
    Optionally assigns to a specific admin/exam user.
    """
    Query = get_model("queries", "Query")
    Attachment = get_model("attachments", "Attachment")

    person_choices = []
    try:
        UserProfileModel = apps.get_model("accounts", "UserProfile")
        profiles = (
            UserProfileModel.objects
            .filter(can_receive_direct_tickets=True)
            .select_related("user")
        )
        for p in profiles:
            label = f"{p.user.get_full_name() or p.user.username} ({p.role})"
            person_choices.append((str(p.user.id), label))
    except Exception:
        person_choices = []

    if request.method == "POST":
        form = TeacherCreateToAdminForm(request.POST, persons=person_choices)
        files = request.FILES.getlist("attachments")

        if form.is_valid():
            data = form.cleaned_data

            if not Query:
                messages.error(request, "Query system is not ready.")
                return redirect("teacher_app:new_query_to_admin")

            q_kwargs = {
                "title": data["title"],
                "description": data["description"],
                "category": data["category"],
                "priority": data["priority"],
                "created_by": request.user,
            }

            target_person_id = data.get("target_person")
            if target_person_id:
                try:
                    target_user = User.objects.get(pk=int(target_person_id))
                    q_kwargs["target_user"] = resolve_available_assignee(target_user) or target_user
                except Exception:
                    pass

            query_obj = Query.objects.create(**q_kwargs)

            note = data.get("note_for_admin")
            if note and hasattr(query_obj, "note"):
                query_obj.note = note
                query_obj.save()

            record_query_history(
                query_obj,
                action="created",
                actor=request.user,
                to_value=query_obj.status,
                note=f"Priority: {query_obj.priority}",
            )
            if query_obj.target_user:
                record_query_history(
                    query_obj,
                    action="assigned",
                    actor=request.user,
                    to_value=_user_label(query_obj.target_user),
                )

            _, attachment_errors = save_validated_attachments(files, query_obj, request.user)
            for err in attachment_errors:
                messages.warning(request, f"Attachment skipped — {err}")

            messages.success(request, "Your query has been sent to Admin / Exam.")
            return redirect("teacher_app:assigned_list")
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = TeacherCreateToAdminForm(persons=person_choices)

    return render(request, "teacher/new_to_admin.html", {"form": form})
