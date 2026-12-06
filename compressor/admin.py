from django.contrib import admin

from .models import CompressionJob


@admin.register(CompressionJob)
class CompressionJobAdmin(admin.ModelAdmin):
    list_display = ("original_name", "status", "crf", "progress", "input_size", "output_size", "created_at")
    list_filter = ("status", "crf")
    readonly_fields = ("id", "created_at", "finished_at", "heartbeat")
