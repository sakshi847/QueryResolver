# queries/utils.py
from django.apps import apps
from django.db.models import Q
from django.utils import timezone


def user_label(user):
    """Return a readable display label for a User instance."""
    if not user:
        return "Unknown"
    full = user.get_full_name()
    return full or user.username


def resolve_available_assignee(user, max_hops=5):
    """
    Resolve an available assignee, following on_leave -> backup_user chains safely.
    Returns None if the target (and any backup chain) is inactive or on leave without a backup.
    """
    visited = set()
    current = user
    hops = 0

    while current is not None and hops < max_hops:
        if current.pk in visited or not getattr(current, "is_active", True):
            return None
        visited.add(current.pk)

        profile = getattr(current, "profile", None)
        if not profile or not getattr(profile, "on_leave", False):
            return current

        current = getattr(profile, "backup_user", None)
        hops += 1

    return None


def auto_route_query_assignee(subject=None, category=None, explicit_target=None):
    """
    Determine the initial target_user for a Query using explicit selection,
    subject-teacher mapping, or category department, respecting on_leave & backup_user.
    """
    if explicit_target is not None:
        return resolve_available_assignee(explicit_target)

    TeacherSubject = apps.get_model("subjects", "TeacherSubject")
    Teacher = apps.get_model("accounts", "Teacher")

    if subject is not None:
        try:
            ts = (
                TeacherSubject.objects
                .select_related("teacher__profile__user", "teacher__profile__backup_user")
                .get(subject=subject)
            )
            resolved = resolve_available_assignee(ts.teacher.profile.user)
            if resolved is not None:
                return resolved
        except TeacherSubject.DoesNotExist:
            pass
        except Exception:
            pass

    if category is not None and getattr(category, "department_id", None):
        try:
            dept_teachers = (
                Teacher.objects
                .select_related("profile__user", "profile__backup_user")
                .filter(department=category.department, profile__user__is_active=True)
                .order_by("profile__on_leave", "profile__user__first_name", "profile__user__username")
            )
            for teacher_obj in dept_teachers:
                resolved = resolve_available_assignee(teacher_obj.profile.user)
                if resolved is not None:
                    return resolved
        except Exception:
            pass

    return None


def save_validated_attachments(files, content_object, uploaded_by):
    """
    Validate uploaded files via AttachmentForm and persist valid ones.
    Returns (saved_attachments, error_messages).
    """
    if not files:
        return [], []

    try:
        Attachment = apps.get_model("attachments", "Attachment")
    except LookupError:
        return [], []

    from attachments.forms import AttachmentForm

    saved = []
    errors = []
    for f in files:
        form = AttachmentForm(files={"file": f})
        if form.is_valid():
            att = Attachment.objects.create(
                content_object=content_object,
                uploaded_by=uploaded_by,
                file=f,
                original_name=f.name,
                content_type_str=getattr(f, "content_type", ""),
            )
            saved.append(att)
        else:
            file_errors = "; ".join(str(e) for e in form.errors.get("file", []))
            errors.append(f"{f.name}: {file_errors or 'Invalid file.'}")

    return saved, errors


def record_query_history(query, action, actor=None, from_value="", to_value="", note=""):
    """Create a QueryHistory audit entry for a Query."""
    QueryHistory = apps.get_model("queries", "QueryHistory")
    return QueryHistory.objects.create(
        query=query,
        actor=actor,
        action=action,
        from_value=str(from_value or "")[:255],
        to_value=str(to_value or "")[:255],
        note=note or "",
    )


def apply_query_filters(queryset, params):
    """Apply optional search and attribute filters from query parameters."""
    if not params:
        return queryset

    q_text = (params.get("q") or "").strip()
    if q_text:
        text_filter = Q(title__icontains=q_text) | Q(description__icontains=q_text)
        if q_text.isdigit():
            text_filter |= Q(pk=int(q_text))
        queryset = queryset.filter(text_filter)

    status = (params.get("status") or "").strip()
    if status:
        queryset = queryset.filter(status=status)

    priority = (params.get("priority") or "").strip()
    if priority:
        queryset = queryset.filter(priority=priority)

    category_id = (params.get("category") or "").strip()
    if category_id.isdigit():
        queryset = queryset.filter(category_id=int(category_id))

    subject_id = (params.get("subject") or "").strip()
    if subject_id.isdigit():
        queryset = queryset.filter(subject_id=int(subject_id))

    overdue = (params.get("overdue") or "").strip().lower()
    if overdue in ("1", "true", "yes"):
        queryset = queryset.filter(
            due_at__lt=timezone.now()
        ).exclude(status__in=["resolved", "closed"])

    return queryset
