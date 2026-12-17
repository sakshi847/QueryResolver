# admin_app/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.models import User
from django.urls import reverse
from django.db.models import Count
from django.apps import apps
from django.contrib.auth.decorators import login_required, user_passes_test

from accounts.models import UserProfile
from accounts.utils import role_required
from queries.models import Query
from queries.utils import record_query_history, resolve_available_assignee, user_label
from .models import Category, AuditLog
from .forms import AdminAssignQueryForm
from subjects.models import Department

try:
    from notifications.signals import _create_notification
except Exception:
    def _create_notification(*args, **kwargs):
        return None


def admin_required(user):
    
    return user.is_authenticated and (
        user.is_staff
        or (hasattr(user, "profile") and getattr(user.profile, "role", None) == "admin")
    )


@role_required("admin")
def dashboard(request):
    
    users_count = User.objects.count()
    categories_count = Category.objects.count()

    try:
        queries_count = Query.objects.count()
        unresolved_count = Query.objects.exclude(
            status__in=["resolved", "closed"]
        ).count()
    except Exception:
        queries_count = None
        unresolved_count = None

    recent_logs = AuditLog.objects.order_by("-created_at")[:10]

    teachers_list = (
        UserProfile.objects.filter(role="teacher")
        .select_related("user", "department")
        .order_by("user__first_name", "user__username")
    )

    context = {
        "users_count": users_count,
        "categories_count": categories_count,
        "queries_count": queries_count,
        "unresolved_count": unresolved_count,
        "recent_logs": recent_logs,
        "teachers_list": teachers_list,
    }
    return render(request, "admin_app/dashboard.html", context)


@role_required("admin")
def users_list(request):
    qs = User.objects.select_related("profile").all().order_by("username")
    return render(request, "admin_app/users.html", {"users": qs})


@role_required("admin")
def edit_user_role(request, user_id):
    user_obj = get_object_or_404(User, pk=user_id)

    profile, created = UserProfile.objects.get_or_create(user=user_obj)

    if request.method == "POST":
        role = request.POST.get("role") or profile.role
        on_leave = bool(request.POST.get("on_leave"))
        can_receive = bool(request.POST.get("can_receive_direct_tickets"))
        backup_user_id = request.POST.get("backup_user") or None

        profile.role = role
        profile.on_leave = on_leave
        profile.can_receive_direct_tickets = can_receive

        if backup_user_id:
            try:
                backup_user = User.objects.get(pk=int(backup_user_id))
                profile.backup_user = backup_user
            except Exception:
                profile.backup_user = None
        else:
            profile.backup_user = None

        profile.save()
        AuditLog.objects.create(
            performed_by=request.user,
            action="update_user",
            target=f"user:{user_obj.username}",
            note=f"Role changed to {role}",
        )
        messages.success(request, "User updated successfully.")
        return redirect("admin_app:users")

    backups = User.objects.filter(
        profile__role__in=["teacher", "admin"]
    ).order_by("username")

    return render(
        request,
        "admin_app/edit_user_role.html",
        {"user_obj": user_obj, "profile": profile, "backups": backups},
    )


@role_required("admin")
def assign_teacher_to_subject(request):
    from .forms import AssignTeacherForm

    TeacherModel = apps.get_model("accounts", "Teacher")
    TeacherSubject = apps.get_model("subjects", "TeacherSubject")

    if request.method == "POST":
        form = AssignTeacherForm(request.POST)
        if form.is_valid():
            user_obj = form.cleaned_data["teacher"]
            subject = form.cleaned_data["subject"]

            profile = getattr(user_obj, "profile", None)
            if profile is None:
                profile = UserProfile.objects.create(
                    user=user_obj,
                    role="teacher",
                )

            teacher_obj, _ = TeacherModel.objects.get_or_create(
                profile=profile,
                defaults={
                    "department": profile.department,
                },
            )

            ts, created = TeacherSubject.objects.update_or_create(
                subject=subject,
                defaults={"teacher": teacher_obj},
            )

            if created:
                note = f"Assigned {user_obj.username} to {subject.name}"
            else:
                note = f"Reassigned {subject.name} to {user_obj.username}"

            AuditLog.objects.create(
                performed_by=request.user,
                action="assign_teacher",
                target=f"user:{user_obj.username}",
                note=note,
            )
            messages.success(request, "Teacher assigned to subject.")
            return redirect("admin_app:dashboard")
    else:
        form = AssignTeacherForm()

    return render(request, "admin_app/assign_teacher.html", {"form": form})


@role_required("admin")
def categories_list(request):
    cats = Category.objects.all().order_by("-created_at")
    return render(request, "admin_app/categories.html", {"categories": cats})


@role_required("admin")
def create_category(request):
    departments = Department.objects.filter(status=True).order_by("name")

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        desc = request.POST.get("description", "").strip()
        dept_id = request.POST.get("department") or None

        department = None
        if dept_id:
            try:
                department = Department.objects.get(pk=int(dept_id))
            except Department.DoesNotExist:
                department = None

        if not name:
            messages.error(request, "Name is required.")
        else:
            Category.objects.create(
                name=name,
                description=desc,
                department=department,
                is_active=True,
            )
            AuditLog.objects.create(
                performed_by=request.user,
                action="other",
                target="category",
                note=f"Created category {name}",
            )
            messages.success(request, "Category created.")
            return redirect("admin_app:categories")

    return render(
        request,
        "admin_app/create_category.html",
        {"departments": departments},
    )


@login_required
@user_passes_test(admin_required)
def unassigned_queries(request):
    qs = Query.objects.filter(target_user__isnull=True).order_by("-created_at")
    return render(request, "admin_app/unassigned_queries.html", {"queries": qs})


@login_required
@user_passes_test(admin_required)
def assign_query(request, pk):

    query_obj = get_object_or_404(Query, pk=pk)

    department_initial = None
    if query_obj.category and getattr(query_obj.category, "department", None):
        department_initial = query_obj.category.department

    if request.method == "POST":
        form = AdminAssignQueryForm(request.POST, department_initial=department_initial)
        if form.is_valid():
            dept_user = form.cleaned_data["department_user"]
            status = form.cleaned_data["status"]
            old_status = query_obj.status
            old_assignee = query_obj.target_user

            query_obj.status = status

            if dept_user:
                resolved_user = resolve_available_assignee(dept_user) or dept_user
                query_obj.target_user = resolved_user
            else:
                query_obj.target_user = None

            query_obj.save()

            if old_status != status:
                record_query_history(
                    query_obj,
                    action="status_changed",
                    actor=request.user,
                    from_value=old_status,
                    to_value=status,
                )

            if query_obj.target_user != old_assignee:
                record_query_history(
                    query_obj,
                    action="assigned",
                    actor=request.user,
                    from_value=user_label(old_assignee) if old_assignee else "Unassigned",
                    to_value=user_label(query_obj.target_user) if query_obj.target_user else "Unassigned",
                )
                AuditLog.objects.create(
                    performed_by=request.user,
                    action="assign_query",
                    target=f"query:{query_obj.pk}",
                    note=f"Assigned to {user_label(query_obj.target_user) if query_obj.target_user else 'Unassigned'}",
                )
                if query_obj.target_user and query_obj.target_user != request.user:
                    _create_notification(
                        recipient=query_obj.target_user,
                        actor=request.user,
                        verb="assigned a query to you",
                        target=query_obj,
                        data={"query_id": query_obj.pk, "title": query_obj.title},
                    )

            messages.success(request, "Query has been assigned successfully.")
            return redirect("admin_app:unassigned_queries")
        else:
            messages.error(request, "Please correct the form errors below.")
    else:
        form = AdminAssignQueryForm(
            department_initial=department_initial,
            initial={"status": query_obj.status},
        )

    return render(
        request,
        "admin_app/assign_query.html",
        {
            "query": query_obj,
            "form": form,
        },
    )
