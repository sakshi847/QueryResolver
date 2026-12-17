# student_app/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from queries.views import create_query
from queries.utils import apply_query_filters, record_query_history, save_validated_attachments
from accounts.models import UserProfile
from accounts.utils import role_required


User = get_user_model()


@login_required
@role_required("student")
def dashboard(request):
    user = request.user

    Query = apps.get_model("queries", "Query")

    open_queries = []
    resolved_queries = []
    total = 0
    resolved = 0
    
    if Query:
        open_statuses = ["new", "pending", "in_review"]
        resolved_statuses = ["resolved", "closed"]

        total = Query.objects.filter(created_by=user).count()
        resolved = Query.objects.filter(
            created_by=user,
            status__in=resolved_statuses,
        ).count()

        open_queries = (
            Query.objects.filter(
                created_by=user,
                status__in=open_statuses,
            )
            .select_related("category", "subject", "target_user")
            .order_by("-created_at")
        )

        resolved_queries = (
            Query.objects.filter(
                created_by=user,
                status__in=resolved_statuses,
            )
            .select_related("category", "subject", "target_user")
            .order_by("-created_at")
        )

    teachers_list = (
        UserProfile.objects.filter(role="teacher")
        .select_related("user", "department")
        .order_by("user__first_name", "user__username")
    )

    context = {
        "total": total,                  
        "resolved": resolved,            
        "open_queries": open_queries,     
        "resolved_queries": resolved_queries,
        "teachers_list": teachers_list,  
    }
    return render(request, "student/dashboard.html", context)



@login_required
@role_required("student")
def new_query(request):
    return create_query(request)


@role_required("student")
def my_queries(request):
    try:
        Query = apps.get_model("queries", "Query")
        qs = (
            Query.objects.filter(created_by=request.user)
            .select_related("category", "subject", "target_user")
            .order_by("-created_at")
        )
        qs = apply_query_filters(qs, request.GET)
    except LookupError:
        qs = []

    paginator = Paginator(qs, 10)
    page = request.GET.get("page")
    page_obj = paginator.get_page(page)

    return render(request, "student/my_queries.html", {"page_obj": page_obj})


@role_required("student")
def query_detail(request, query_id):
    try:
        Query = apps.get_model("queries", "Query")
        Comment = apps.get_model("queries", "Comment")
        Attachment = apps.get_model("attachments", "Attachment")
    except LookupError:
        messages.error(request, "Query system not available.")
        return redirect("student_app:dashboard")

    q = get_object_or_404(Query, pk=query_id)

    if q.created_by != request.user:
        messages.error(request, "You are not allowed to view that query.")
        return redirect("student_app:my_queries")

    if request.method == "POST":
        content = request.POST.get("comment", "").strip()
        files = request.FILES.getlist("attachments")

        if content or files:
            if Comment and content:
                Comment.objects.create(query=q, created_by=request.user, text=content)
                record_query_history(q, action="commented", actor=request.user)

            _, attachment_errors = save_validated_attachments(files, q, request.user)
            for err in attachment_errors:
                messages.warning(request, f"Attachment skipped — {err}")

            messages.success(request, "Your reply has been posted.")
            return redirect("student_app:query_detail", query_id=query_id)
        else:
            messages.error(request, "Reply cannot be empty.")

    comments = (
        Comment.objects.filter(query=q).order_by("created_at") if Comment else []
    )
    attachments = []
    if Attachment:
        try:
            attachments = Attachment.objects.filter(
                content_type__model="query", object_id=q.id
            )
        except Exception:
            attachments = []

    return render(
        request,
        "student/query_detail.html",
        {
            "query": q,
            "comments": comments,
            "attachments": attachments,
        },
    )



