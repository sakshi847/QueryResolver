# attachments/models.py
import os
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.text import get_valid_filename
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey


def attachment_upload_to(instance, filename):
   
    date_path = timezone.now().strftime("%Y/%m/%d")
    safe_name = get_valid_filename(os.path.basename(filename))
    uploader = getattr(instance, "uploaded_by", None)
    prefix = (uploader.username + "_") if uploader and hasattr(uploader, "username") else ""
    return f"attachments/{date_path}/{prefix}{safe_name}"


class Attachment(models.Model):
   
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey("content_type", "object_id")

    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attachments",
    )
    file = models.FileField(upload_to=attachment_upload_to, max_length=500)
    original_name = models.CharField(max_length=255, blank=True)
    content_type_str = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)  # bytes
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.original_name or os.path.basename(self.file.name)

    def save(self, *args, **kwargs):
        if self.file and not self.original_name:
            self.original_name = os.path.basename(self.file.name)

        try:
            ct = getattr(self.file, "content_type", "") or ""
            self.content_type_str = ct
        except Exception:
            pass

        try:
            self.size = self.file.size
        except Exception:
            pass

        super().save(*args, **kwargs)
