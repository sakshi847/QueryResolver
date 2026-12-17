# attachments/signals.py
import os
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver
from .models import Attachment


@receiver(post_delete, sender=Attachment)
def delete_file_on_attachment_delete(sender, instance, **kwargs):
    
    try:
        if instance.file and hasattr(instance.file, "path") and os.path.isfile(instance.file.path):
            os.remove(instance.file.path)
    except Exception:
        pass


@receiver(pre_save, sender=Attachment)
def delete_old_file_on_change(sender, instance, **kwargs):
   
    if not instance.pk:
        return
    try:
        old = Attachment.objects.get(pk=instance.pk)
    except Attachment.DoesNotExist:
        return

    old_file = getattr(old, "file", None)
    new_file = getattr(instance, "file", None)

    if old_file and new_file and old_file.name != new_file.name:
        try:
            if hasattr(old_file, "path") and os.path.isfile(old_file.path):
                os.remove(old_file.path)
        except Exception:
            pass
