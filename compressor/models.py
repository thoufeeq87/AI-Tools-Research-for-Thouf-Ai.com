import os
import shutil
import uuid

from django.conf import settings
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone


def input_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"compress/{instance.id}/input{ext}"


class CompressionJob(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        PROCESSING = "processing", "Compressing"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    QUALITY_CHOICES = [
        (23, "Better quality (CRF 23)"),
        (26, "Balanced (CRF 26)"),
        (28, "Smaller file (CRF 28)"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    original_name = models.CharField(max_length=255)
    input_file = models.FileField(upload_to=input_path, max_length=300, blank=True)
    output_file = models.CharField(max_length=300, blank=True)  # path relative to MEDIA_ROOT
    crf = models.PositiveSmallIntegerField(choices=QUALITY_CHOICES, default=26)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    progress = models.PositiveSmallIntegerField(default=0)
    duration = models.FloatField(null=True, blank=True)
    error = models.TextField(blank=True)
    input_size = models.PositiveBigIntegerField(default=0)
    output_size = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    heartbeat = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.original_name} ({self.status})"

    @property
    def folder(self):
        return os.path.join(settings.MEDIA_ROOT, "compress", str(self.id))

    @property
    def output_path(self):
        return os.path.join(settings.MEDIA_ROOT, self.output_file) if self.output_file else ""

    @property
    def download_name(self):
        stem = os.path.splitext(self.original_name)[0] or "video"
        return f"{stem} small.mp4"

    @property
    def saved_percent(self):
        if self.status == self.Status.DONE and self.input_size:
            return round(100 - self.output_size * 100 / self.input_size)
        return None


@receiver(post_delete, sender=CompressionJob)
def remove_job_files(sender, instance, **kwargs):
    """Delete the job's whole folder (input, output, logs) from disk."""
    folder = os.path.join(settings.MEDIA_ROOT, "compress", str(instance.id))
    shutil.rmtree(folder, ignore_errors=True)
