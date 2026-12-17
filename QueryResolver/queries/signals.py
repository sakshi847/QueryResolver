# queries/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Query

@receiver(post_save, sender=Query)
def query_post_save(sender, instance, created, **kwargs):
    # stub for notifications / analytics hooks
    if created:
        # TODO: send notifications to assigned person or queue
        pass
