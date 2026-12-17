# attachments/forms.py
from django import forms
from .models import Attachment


class AttachmentForm(forms.ModelForm):
    class Meta:
        model = Attachment
        fields = ("file",)

    def clean_file(self):
        f = self.cleaned_data.get("file")
        if not f:
            return f

        ALLOWED_MIME_PREFIX = ("image/", "application/pdf", "text/")
        MAX_BYTES = 10 * 1024 * 1024  

        content_type = getattr(f, "content_type", "")
        if not any(content_type.startswith(p) for p in ALLOWED_MIME_PREFIX):
            allowed_ext = (".pdf", ".png", ".jpg", ".jpeg", ".txt", ".doc", ".docx")
            name = f.name.lower()
            if not any(name.endswith(ext) for ext in allowed_ext):
                raise forms.ValidationError(
                    "Unsupported file type. Allowed: pdf, images, txt, doc/docx."
                )

        if f.size > MAX_BYTES:
            raise forms.ValidationError("File too large. Max size is 10 MB.")
        return f
