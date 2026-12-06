import os

from django import forms
from django.conf import settings

from .models import CompressionJob

ALLOWED_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
ACCEPT = ",".join(sorted(ALLOWED_EXTS))


class CompressForm(forms.Form):
    file = forms.FileField()
    crf = forms.TypedChoiceField(
        choices=CompressionJob.QUALITY_CHOICES, coerce=int, initial=26, label="Quality")

    def clean_file(self):
        f = self.cleaned_data["file"]
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in ALLOWED_EXTS:
            raise forms.ValidationError("Unsupported type. Use mp4, mov, mkv, webm, avi or m4v.")
        if f.size > settings.COMPRESS_MAX_BYTES:
            gb = settings.COMPRESS_MAX_BYTES / 1024**3
            raise forms.ValidationError(f"File is too large (max {gb:g} GB).")
        return f
