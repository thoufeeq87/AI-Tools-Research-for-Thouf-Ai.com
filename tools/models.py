from django.db import models


class AITool(models.Model):
    PRICE_TIER_PRESETS = ["Free", "Freemium", "Low", "Mid", "Premium"]

    class Application(models.TextChoices):
        YES = "Yes", "Yes"
        NO = "No", "No"

    name = models.CharField(max_length=200)
    features = models.TextField(blank=True)
    manual_vs_ai = models.TextField("Manual Vs AI Tool", blank=True)
    website = models.URLField(max_length=500)
    price_tier = models.CharField(max_length=100, blank=True)
    affiliate_pay_rate = models.CharField(max_length=100, blank=True)
    time_frame = models.CharField(max_length=100, blank=True)
    blog_post = models.CharField(max_length=500, blank=True)
    affiliate_application = models.CharField(
        max_length=3, choices=Application.choices, default=Application.NO
    )
    # --- Hands-on test ---
    tier_used = models.CharField(max_length=100, blank=True)
    price_paid = models.CharField(max_length=100, blank=True)
    task_tested = models.TextField(blank=True)
    media_link = models.URLField("Screenshot or Video Link", max_length=500, blank=True)
    easy_to_use = models.CharField(
        max_length=6, blank=True,
        choices=[("yes", "Easy win"), ("partly", "Some work"), ("no", "Uphill")])
    worth_the_price = models.CharField(
        max_length=6, blank=True,
        choices=[("yes", "Pays off"), ("partly", "Breaks even"), ("no", "Costs me")])
    saves_time_or_money = models.CharField(
        max_length=6, blank=True,
        choices=[("yes", "Saves a lot"), ("partly", "Saves a little"), ("no", "Saves nothing")])
    verdict = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "AI tool"

    def __str__(self):
        return f"{self.pk}. {self.name}"


class Draft(models.Model):
    """The single in-progress form draft (single-user app, so one row, pk=1)."""

    data = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Draft: {self.data.get('name') or '(untitled)'}"


def media_upload_to(instance, filename):
    import os
    import uuid

    ext = os.path.splitext(filename)[1].lower()
    return f"tools/{instance.tool_id}/{uuid.uuid4().hex}{ext}"


class ToolMedia(models.Model):
    """A photo or screen recording attached to a tool (file on disk, record in DB)."""

    class Kind(models.TextChoices):
        IMAGE = "image", "Photo"
        VIDEO = "video", "Video"

    tool = models.ForeignKey(AITool, on_delete=models.CASCADE, related_name="media")
    file = models.FileField(upload_to=media_upload_to, max_length=300)
    kind = models.CharField(max_length=5, choices=Kind.choices)
    original_name = models.CharField(max_length=255, blank=True)
    size = models.PositiveBigIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at", "id"]
        verbose_name = "tool media file"

    def __str__(self):
        return f"{self.get_kind_display()}: {self.original_name or self.file.name}"


from django.db.models.signals import post_delete  # noqa: E402
from django.dispatch import receiver  # noqa: E402


@receiver(post_delete, sender=ToolMedia)
def delete_media_file(sender, instance, **kwargs):
    """Remove the file from disk when its record (or its tool) is deleted."""
    if instance.file:
        instance.file.delete(save=False)
