# notifications/models.py
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
import json

User = settings.AUTH_USER_MODEL


class Notification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="notifications",
        on_delete=models.CASCADE,
    )

    actor_content_type = models.ForeignKey(
        ContentType,
        null=True,
        blank=True,
        related_name="+",
        on_delete=models.SET_NULL,
    )
    actor_object_id = models.PositiveIntegerField(null=True, blank=True)
    actor = GenericForeignKey("actor_content_type", "actor_object_id")

    verb = models.CharField(max_length=200)

    target_content_type = models.ForeignKey(
        ContentType,
        null=True,
        blank=True,
        related_name="notifications_target",
        on_delete=models.SET_NULL,
    )
    target_object_id = models.PositiveIntegerField(null=True, blank=True)
    target = GenericForeignKey("target_content_type", "target_object_id")

    data = models.TextField(blank=True, default="{}")
    unread = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["recipient", "unread"]),
        ]

    def __str__(self):
        return f"Notification({self.recipient}, {self.verb})"

    def save(self, *args, **kwargs):
        if isinstance(self.data, dict):
            try:
                self.data = json.dumps(self.data)
            except Exception:
                self.data = "{}"
        super().save(*args, **kwargs)

    def get_data(self):
        try:
            if isinstance(self.data, dict):
                return self.data
            return json.loads(self.data or "{}")
        except Exception:
            return {}

    def mark_read(self):
        if self.unread:
            self.unread = False
            self.save(update_fields=["unread"])
