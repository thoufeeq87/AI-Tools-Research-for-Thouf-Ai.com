from django.core.management.base import BaseCommand

from compressor.ffmpeg import cleanup_old_jobs, mark_stale_jobs


class Command(BaseCommand):
    help = "Fail dead compression jobs and delete jobs/files older than the retention window."

    def handle(self, *args, **options):
        mark_stale_jobs()
        self.stdout.write(f"Deleted {cleanup_old_jobs()} old job(s).")
