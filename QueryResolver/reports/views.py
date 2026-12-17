import csv
from datetime import datetime, timedelta

from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.apps import apps
from django.http import HttpResponse
from django.db.models import Count, Avg, F, ExpressionWrapper, DurationField
from django.db.models.functions import Coalesce
from django.utils import timezone


def admin_required(user):
    return user.is_authenticated and (
        user.is_staff
        or (hasattr(user, "profile") and getattr(user.profile, "role", None) == "admin")
    )


def _get_model(app_label, model_name):
    try:
        return apps.get_model(app_label, model_name)
    except LookupError:
        return None


def _parse_date_filters(qs, params):
    """Filter queryset by optional start_date / end_date (YYYY-MM-DD)."""
    start_str = (params.get("start_date") or "").strip()
    end_str = (params.get("end_date") or "").strip()

    if start_str:
        try:
            start_dt = datetime.strptime(start_str, "%Y-%m-%d").date()
            qs = qs.filter(created_at__date__gte=start_dt)
        except ValueError:
            pass

    if end_str:
        try:
            end_dt = datetime.strptime(end_str, "%Y-%m-%d").date()
            qs = qs.filter(created_at__date__lte=end_dt)
        except ValueError:
            pass

    return qs


def _safe_csv_cell(value):
    """Neutralize spreadsheet formula injection in exported CSV cells."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


@login_required
@user_passes_test(admin_required)
def dashboard(request):

    Query = _get_model("queries", "Query")
    Department = _get_model("subjects", "Department")

    total_queries = 0
    resolved_count = 0
    pending_count = 0
    overdue_count = 0
    avg_rating = None
    category_counts = {}
    priority_counts = {}
    dept_breakdown = []
    avg_resolution = None
    avg_resolution_str = None
    top_assignees = []

    resolved_statuses = ["resolved", "closed"]

    if Query:
        qs_all = _parse_date_filters(Query.objects.all(), request.GET)

        total_queries = qs_all.count()
        resolved_count = qs_all.filter(status__in=resolved_statuses).count()
        pending_count = qs_all.exclude(status__in=resolved_statuses).count()
        overdue_count = (
            qs_all.filter(due_at__lt=timezone.now())
            .exclude(status__in=resolved_statuses)
            .count()
        )
        avg_rating = qs_all.filter(rating__isnull=False).aggregate(avg=Avg("rating"))["avg"]

        category_qs = qs_all.values("category__name").annotate(count=Count("id"))
        category_counts = {
            row["category__name"] or "Uncategorised": row["count"]
            for row in category_qs
        }

        priority_qs = qs_all.values("priority").annotate(count=Count("id"))
        priority_counts = {row["priority"]: row["count"] for row in priority_qs}

        resolved_qs = qs_all.filter(status__in=resolved_statuses)
        if resolved_qs.exists():
            try:
                duration_expr = ExpressionWrapper(
                    Coalesce("resolved_at", "updated_at") - F("created_at"),
                    output_field=DurationField(),
                )
                resolved_with_duration = resolved_qs.annotate(duration=duration_expr)
                avg_resolution = resolved_with_duration.aggregate(
                    avg_duration=Avg("duration")
                )["avg_duration"]
            except Exception:
                durations = []
                for q in resolved_qs:
                    end_time = q.resolved_at or q.updated_at
                    if end_time and q.created_at:
                        durations.append(end_time - q.created_at)
                if durations:
                    avg_resolution = sum(durations, timedelta(0)) / len(durations)

        if avg_resolution:
            total_seconds = max(0, int(avg_resolution.total_seconds()))
            days = total_seconds // 86400
            hours = (total_seconds % 86400) // 3600
            mins = (total_seconds % 3600) // 60
            if days > 0:
                avg_resolution_str = f"{days}d {hours}h {mins}m"
            elif hours > 0:
                avg_resolution_str = f"{hours}h {mins}m"
            else:
                avg_resolution_str = f"{mins}m"

        if Department:
            dept_qs = (
                qs_all.filter(subject__isnull=False)
                .values("subject__department__name")
                .annotate(count=Count("id"))
                .order_by("-count")
            )
            dept_breakdown = [
                {
                    "department": row["subject__department__name"] or "Unknown",
                    "count": row["count"],
                }
                for row in dept_qs
            ]

        top_assignees_qs = (
            qs_all.filter(target_user__isnull=False)
            .values("target_user__username")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        )
        top_assignees = [
            {
                "username": row["target_user__username"] or "Unknown",
                "count": row["count"],
            }
            for row in top_assignees_qs
        ]

    context = {
        "total_queries": total_queries,
        "resolved_count": resolved_count,
        "pending_count": pending_count,
        "overdue_count": overdue_count,
        "avg_rating": round(avg_rating, 2) if avg_rating is not None else None,
        "category_counts": category_counts,
        "priority_counts": priority_counts,
        "dept_breakdown": dept_breakdown,
        "avg_resolution_str": avg_resolution_str,
        "top_assignees": top_assignees,
    }
    return render(request, "reports/dashboard.html", context)


@login_required
@user_passes_test(admin_required)
def export_summary_csv(request):
    Query = _get_model("queries", "Query")
    if not Query:
        return HttpResponse("Queries app not available.", status=404)

    qs_all = _parse_date_filters(Query.objects.all(), request.GET)
    resolved_statuses = ["resolved", "closed"]

    total_queries = qs_all.count()
    resolved_count = qs_all.filter(status__in=resolved_statuses).count()
    pending_count = qs_all.exclude(status__in=resolved_statuses).count()
    overdue_count = (
        qs_all.filter(due_at__lt=timezone.now())
        .exclude(status__in=resolved_statuses)
        .count()
    )

    category_qs = qs_all.values("category__name").annotate(count=Count("id"))

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = "attachment; filename=queries_summary.csv"
    writer = csv.writer(response)

    writer.writerow(["Metric", "Value"])
    writer.writerow(["Total Queries", total_queries])
    writer.writerow(["Resolved / Closed", resolved_count])
    writer.writerow(["Pending / Open", pending_count])
    writer.writerow(["Overdue Open Queries", overdue_count])
    writer.writerow([])
    writer.writerow(["Category", "Count"])

    for row in category_qs:
        writer.writerow([_safe_csv_cell(row["category__name"] or "Uncategorised"), row["count"]])

    return response


@login_required
@user_passes_test(admin_required)
def export_departments_csv(request):
    Query = _get_model("queries", "Query")
    if not Query:
        return HttpResponse("Queries app not available.", status=404)

    qs_all = _parse_date_filters(Query.objects.all(), request.GET)
    dept_qs = (
        qs_all.filter(subject__isnull=False)
        .values("subject__department__name")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = "attachment; filename=department_breakdown.csv"
    writer = csv.writer(response)

    writer.writerow(["Department", "Query Count"])
    for row in dept_qs:
        writer.writerow([_safe_csv_cell(row["subject__department__name"] or "Unknown"), row["count"]])

    return response


@login_required
@user_passes_test(admin_required)
def export_queries_csv(request):
    Query = _get_model("queries", "Query")
    if not Query:
        return HttpResponse("Queries app not available.", status=404)

    qs = _parse_date_filters(
        Query.objects.select_related(
            "category",
            "category__department",
            "subject",
            "subject__department",
            "created_by",
            "target_user",
        ).order_by("-created_at"),
        request.GET,
    )

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = "attachment; filename=queries_export.csv"
    writer = csv.writer(response)

    writer.writerow([
        "ID",
        "Title",
        "Status",
        "Priority",
        "Category",
        "Subject",
        "Department",
        "Created By",
        "Assigned To",
        "Created At",
        "Due At",
        "Resolved At",
        "Overdue",
        "Rating",
        "Reopened Count",
    ])

    for q in qs:
        dept = None
        if q.subject and q.subject.department:
            dept = q.subject.department.name
        elif q.category and q.category.department:
            dept = q.category.department.name

        writer.writerow([
            q.pk,
            _safe_csv_cell(q.title),
            q.status,
            q.priority,
            _safe_csv_cell(q.category.name if q.category else ""),
            _safe_csv_cell(q.subject.name if q.subject else ""),
            _safe_csv_cell(dept or ""),
            _safe_csv_cell(q.created_by.username if q.created_by else ""),
            _safe_csv_cell(q.target_user.username if q.target_user else ""),
            q.created_at.isoformat() if q.created_at else "",
            q.due_at.isoformat() if q.due_at else "",
            q.resolved_at.isoformat() if q.resolved_at else "",
            "Yes" if q.is_overdue else "No",
            q.rating if q.rating is not None else "",
            q.reopened_count,
        ])

    return response
