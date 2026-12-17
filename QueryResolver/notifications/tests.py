from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from queries.models import Query
from .models import Notification

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class NotificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="notif_u", email="n@example.com", password="Password123!"
        )
        self.other = User.objects.create_user(
            username="notif_other", email="o@example.com", password="Password123!"
        )

    def test_mark_all_read_and_unread_count_json(self):
        q = Query.objects.create(
            title="Test notif",
            description="desc",
            created_by=self.other,
            target_user=self.user,
        )
        self.assertEqual(Notification.objects.filter(recipient=self.user, unread=True).count(), 1)

        Notification.objects.create(recipient=self.user, actor=self.other, verb="ping", target=q)
        self.client.force_login(self.user)

        json_resp = self.client.get(reverse("notifications:unread_count_json"))
        self.assertEqual(json_resp.status_code, 200)
        payload = json_resp.json()
        self.assertEqual(payload["unread_count"], 2)
        self.assertEqual(len(payload["recent"]), 2)

        # GET mark_all_read rejected, POST marks all read
        self.assertEqual(self.client.get(reverse("notifications:mark_all_read")).status_code, 405)
        post_resp = self.client.post(
            reverse("notifications:mark_all_read"),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(post_resp.status_code, 200)
        self.assertEqual(post_resp.json()["marked_count"], 2)
        self.assertEqual(Notification.objects.filter(recipient=self.user, unread=True).count(), 0)
