import os

from django.apps import AppConfig
from django.conf import settings


class CompressorConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "compressor"

    def ready(self):
        # Upload temp files go on the media volume (same filesystem => no slow copy of big videos).
        try:
            os.makedirs(settings.FILE_UPLOAD_TEMP_DIR, exist_ok=True)
        except OSError:
            pass
