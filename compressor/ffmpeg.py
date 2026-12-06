"""ffmpeg/ffprobe helpers and the background compression runner."""
import fcntl
import json
import os
import shutil
import subprocess
import threading
import time

from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

FFMPEG = os.environ.get("FFMPEG_BIN", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE_BIN", "ffprobe")
STALE_SECONDS = 90  # a queued/processing job with no heartbeat this long is dead


class ProbeError(Exception):
    pass


def build_command(src, dst, crf):
    """The user's ffmpeg recipe as an argv list (no shell involved).

    min(1080,ih) keeps videos smaller than 1080p from being enlarged.
    """
    cmd = [
        FFMPEG, "-y", "-i", src,
        "-vf", "fps=30,scale=-2:min(1080\\,ih)",
        "-c:v", "libx264", "-crf", str(int(crf)), "-preset", "slow",
        "-c:a", "aac", "-b:a", "96k",
        "-movflags", "+faststart",
        "-progress", "pipe:1", "-nostats", "-loglevel", "error",
        dst,
    ]
    nice = shutil.which("nice")
    return [nice, "-n", "10", *cmd] if nice else cmd


def probe_duration(path):
    """Return the duration in seconds; raise ProbeError if it is not a video."""
    try:
        out = subprocess.run(
            [FFPROBE, "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=codec_type:format=duration", "-of", "json", path],
            capture_output=True, text=True, timeout=60, check=True,
        ).stdout
        data = json.loads(out or "{}")
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ProbeError(str(exc)) from exc
    if not data.get("streams"):
        raise ProbeError("no video stream")
    try:
        return float(data["format"]["duration"])
    except (KeyError, TypeError, ValueError):
        return None


def parse_progress(line, duration):
    """Turn an ffmpeg `-progress` line into a percentage (0-99), or None."""
    key, _, value = line.strip().partition("=")
    if key not in ("out_time_us", "out_time_ms") or not duration:
        return None
    try:
        seconds = int(value) / 1_000_000  # both keys are microseconds in practice
    except ValueError:
        return None
    return max(0, min(99, int(seconds * 100 / duration)))


class _Lock:
    """Cross-process lock so only one encode runs at a time on the server."""

    def __init__(self):
        os.makedirs(os.path.join(settings.MEDIA_ROOT, "compress"), exist_ok=True)
        self.fd = os.open(os.path.join(settings.MEDIA_ROOT, "compress", ".lock"), os.O_CREAT | os.O_RDWR)

    def try_acquire(self):
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def release(self):
        try:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
        finally:
            os.close(self.fd)


def _touch(job, **fields):
    from .models import CompressionJob

    fields["heartbeat"] = timezone.now()
    CompressionJob.objects.filter(pk=job.pk).update(**fields)


def run_job(job_id):
    from .models import CompressionJob

    close_old_connections()
    job = CompressionJob.objects.get(pk=job_id)
    lock = _Lock()
    try:
        while not lock.try_acquire():  # wait our turn, keeping the heartbeat alive
            _touch(job)
            time.sleep(2)
        _touch(job, status=CompressionJob.Status.PROCESSING, progress=0)
        _encode(job)
    except Exception as exc:  # never leave a job hanging
        _fail(job, f"Unexpected error: {exc}")
    finally:
        lock.release()
        close_old_connections()


def _fail(job, message):
    from .models import CompressionJob

    _touch(job, status=CompressionJob.Status.FAILED, error=message[-600:], finished_at=timezone.now())
    out = os.path.join(job.folder, "output.mp4")
    if os.path.exists(out):
        os.remove(out)


def _encode(job):
    from .models import CompressionJob

    src = job.input_file.path
    out = os.path.join(job.folder, "output.mp4")
    log_path = os.path.join(job.folder, "ffmpeg.log")
    with open(log_path, "w") as log:
        proc = subprocess.Popen(build_command(src, out, job.crf), stdout=subprocess.PIPE,
                                stderr=log, text=True)
        last, last_t = -1, 0.0
        for line in proc.stdout:
            pct = parse_progress(line, job.duration)
            now = time.monotonic()
            if pct is not None and pct != last and now - last_t >= 1:
                last, last_t = pct, now
                _touch(job, progress=pct)
        code = proc.wait()
    if code != 0 or not os.path.exists(out):
        tail = ""
        try:
            tail = open(log_path).read()[-500:]
        except OSError:
            pass
        _fail(job, f"ffmpeg failed (exit {code}). {tail}".strip())
        return
    size = os.path.getsize(out)
    if os.path.exists(src):
        os.remove(src)  # free disk: the original is no longer needed
    _touch(job, status=CompressionJob.Status.DONE, progress=100, output_size=size,
           output_file=os.path.relpath(out, settings.MEDIA_ROOT), finished_at=timezone.now())


def start_job(job):
    threading.Thread(target=run_job, args=(job.pk,), daemon=True, name=f"compress-{job.pk}").start()


def mark_stale_jobs():
    """Fail jobs whose worker died (restart/crash): no heartbeat for STALE_SECONDS."""
    from datetime import timedelta

    from .models import CompressionJob

    cutoff = timezone.now() - timedelta(seconds=STALE_SECONDS)
    CompressionJob.objects.filter(
        status__in=[CompressionJob.Status.QUEUED, CompressionJob.Status.PROCESSING],
        heartbeat__lt=cutoff,
    ).update(status=CompressionJob.Status.FAILED, finished_at=timezone.now(),
             error="Interrupted (the server restarted). Please upload again.")


def cleanup_old_jobs(hours=None):
    """Delete jobs (and their files) older than the retention window."""
    from datetime import timedelta

    from .models import CompressionJob

    hours = hours or settings.COMPRESS_JOB_TTL_HOURS
    old = CompressionJob.objects.filter(created_at__lt=timezone.now() - timedelta(hours=hours))
    count = 0
    for job in old:  # delete one by one so post_delete removes each folder
        job.delete()
        count += 1
    return count
