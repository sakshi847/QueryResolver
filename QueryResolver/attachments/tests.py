import tempfile
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from queries.models import Query
from queries.utils import save_validated_attachments
from .models import Attachment

User = get_user_model()


class AttachmentSecurityTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="att_stud", email="s@example.com", password="Password123!"
        )
        self.other = User.objects.create_user(
            username="att_other", email="o@example.com", password="Password123!"
        )
        self.query = Query.objects.create(
            title="Attachment Test",
            description="Testing attachments",
            created_by=self.student,
        )

    def test_upload_validation_rejects_disallowed_extension_and_accepts_pdf(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(MEDIA_ROOT=tmpdir):
                bad_file = SimpleUploadedFile(
                    "malware.exe", b"MZ...", content_type="application/octet-stream"
                )
                good_file = SimpleUploadedFile(
                    "notes.pdf", b"%PDF-1.4", content_type="application/pdf"
                )
                saved, errors = save_validated_attachments(
                    [bad_file, good_file], self.query, self.student
                )
                self.assertEqual(len(saved), 1)
                self.assertEqual(len(errors), 1)
                self.assertIn("malware.exe", errors[0])

    def test_delete_requires_post_and_respects_permissions(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(MEDIA_ROOT=tmpdir):
                good_file = SimpleUploadedFile(
                    "doc.txt", b"hello", content_type="text/plain"
                )
                att = Attachment.objects.create(
                    content_object=self.query,
                    uploaded_by=self.student,
                    file=good_file,
                    original_name="doc.txt",
                )

                self.client.force_login(self.student)
                # GET is rejected (405 Method Not Allowed)
                get_resp = self.client.get(reverse("attachments:delete", args=[att.pk]))
                self.assertEqual(get_resp.status_code, 405)
                self.assertTrue(Attachment.objects.filter(pk=att.pk).exists())

                # Unrelated user gets 403
                self.client.force_login(self.other)
                other_resp = self.client.post(reverse("attachments:delete", args=[att.pk]))
                self.assertEqual(other_resp.status_code, 403)

                # Uploader can POST-delete
                self.client.force_login(self.student)
                del_resp = self.client.post(
                    reverse("attachments:delete", args=[att.pk]),
                    {"next": "https://evil.example.com/phish"},
                )
                self.assertRedirects(del_resp, "/", fetch_redirect_response=False)
                self.assertFalse(Attachment.objects.filter(pk=att.pk).exists())
