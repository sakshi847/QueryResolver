# queries/models.py
from datetime import timedelta
from django.db import models
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.utils import timezone


class Query(models.Model):
    PRIORITY_CHOICES = (
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
    )

    STATUS_CHOICES = (
        ("new", "New"),
        ("pending", "Pending"),
        ("in_review", "In Review"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    )

    title = models.CharField(max_length=255)
    description = models.TextField()

    # Who created the query (student/teacher)
    # null=True to avoid migration asking for default value
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="queries_created",
    )

    # FK to admin_app.Category
    category = models.ForeignKey(
        "admin_app.Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="queries",
    )

    # FK to subjects.Subject
    subject = models.ForeignKey(
        "subjects.Subject",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="queries",
    )

    # Assigned teacher/admin
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_queries",
    )

    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default="medium",
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="new",
    )

    note = models.TextField(blank=True)

    due_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    feedback = models.TextField(blank=True)
    reopened_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def save(self, *args, **kwargs):
        if self.due_at is None:
            sla_map = getattr(settings, "QUERY_SLA_HOURS", {"high": 24, "medium": 72, "low": 168})
            sla_hours = sla_map.get(self.priority, 72)
            base_time = self.created_at or timezone.now()
            self.due_at = base_time + timedelta(hours=sla_hours)

        if self.status in ("resolved", "closed"):
            if self.resolved_at is None:
                self.resolved_at = timezone.now()
        elif self.resolved_at is not None:
            self.resolved_at = None

        super().save(*args, **kwargs)

    @property
    def is_overdue(self):
        return (
            self.status not in ("resolved", "closed")
            and self.due_at is not None
            and timezone.now() > self.due_at
        )

    @property
    def resolution_duration(self):
        if self.resolved_at and self.created_at:
            return self.resolved_at - self.created_at
        return None

    def __str__(self):
        return f"{self.title} ({self.pk})"


class Comment(models.Model):
    """
    Thread of replies on a Query.
    Used in:
    - queries/detail view
    - student_app.query_detail
    - teacher_app.query_detail/respond_to_query
    - notifications signals
    """
    query = models.ForeignKey(
        Query,
        related_name="comments",
        on_delete=models.CASCADE,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    text = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("created_at",)

    def __str__(self):
        return f"Comment by {self.created_by} on {self.query_id}"


class QueryHistory(models.Model):
    """Audit trail of status changes, routing, escalations, and reopens on a Query."""

    ACTION_CHOICES = (
        ("created", "Created"),
        ("assigned", "Assigned"),
        ("status_changed", "Status Changed"),
        ("forwarded", "Forwarded"),
        ("escalated", "Escalated"),
        ("reopened", "Reopened"),
        ("rated", "Rated"),
        ("commented", "Commented"),
    )

    query = models.ForeignKey(
        Query,
        related_name="history",
        on_delete=models.CASCADE,
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="query_history_actions",
    )
    action = models.CharField(max_length=32, choices=ACTION_CHOICES)
    from_value = models.CharField(max_length=255, blank=True)
    to_value = models.CharField(max_length=255, blank=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("created_at",)
        verbose_name_plural = "Query histories"

    def __str__(self):
        return f"{self.action} on Query #{self.query_id}"


class CannedResponse(models.Model):
    """Reusable reply template for teachers and admins."""

    title = models.CharField(max_length=150)
    body = models.TextField()
    category = models.ForeignKey(
        "admin_app.Category",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="canned_responses",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="canned_responses",
    )
    is_shared = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("title",)

    def __str__(self):
        return self.title


class FAQEntry(models.Model):
    """Knowledge base / FAQ entry optionally promoted from a resolved Query."""

    question = models.CharField(max_length=255)
    answer = models.TextField()
    category = models.ForeignKey(
        "admin_app.Category",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="faqs",
    )
    source_query = models.OneToOneField(
        Query,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="faq_entry",
    )
    is_published = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="faqs_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        verbose_name = "FAQ Entry"
        verbose_name_plural = "FAQ Entries"

    def __str__(self):
        return self.question
