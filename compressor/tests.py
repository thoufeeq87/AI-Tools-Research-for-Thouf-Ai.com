import json
import os
import shutil
import stat
import tempfile
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import ffmpeg
from .models import CompressionJob

_ROOT = tempfile.mkdtemp()
_BIN = tempfile.mkdtemp()

# Test doubles for ffmpeg/ffprobe (shell scripts written for the tests, not the real tools).
FAKE_FFPROBE = """#!/bin/sh
f="$(eval echo \\${$#})"
if head -c 5 "$f" | grep -q VIDEO; then
  echo '{"streams":[{"codec_type":"video"}],"format":{"duration":"10.0"}}'
else
  exit 1
fi
"""
FAKE_FFMPEG_OK = """#!/bin/sh
for a; do out="$a"; done
echo "out_time_us=5000000"
echo "out_time_us=10000000"
echo "progress=end"
printf 'SMALL' > "$out"
"""
FAKE_FFMPEG_FAIL = """#!/bin/sh
echo "boom: bad codec" >&2
exit 1
"""


def _write_script(name, body):
    path = os.path.join(_BIN, name)
    with open(path, "w") as f:
        f.write(body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    return path


class Base(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_ROOT, ignore_errors=True)

    def setUp(self):
        self.user = get_user_model().objects.create_user("me", password="pw12345!")
        self.client.force_login(self.user)
        patches = [
            override_settings(MEDIA_ROOT=_ROOT, FILE_UPLOAD_TEMP_DIR=None),
            mock.patch.object(ffmpeg, "FFPROBE", _write_script("ffprobe", FAKE_FFPROBE)),
            mock.patch.object(ffmpeg, "FFMPEG", _write_script("ffmpeg", FAKE_FFMPEG_OK)),
            mock.patch.object(ffmpeg, "close_old_connections", lambda: None),
            mock.patch.object(ffmpeg, "start_job", lambda job: None),  # run jobs by hand
        ]
        for p in patches:
            p.enable() if hasattr(p, "enable") else p.start()
            self.addCleanup(p.disable if hasattr(p, "disable") else p.stop)

    def upload(self, name="clip.mp4", content=b"VIDEO" + b"0" * 100, crf=26):
        return self.client.post(
            reverse("compress_home"),
            {"file": SimpleUploadedFile(name, content), "crf": crf},
            HTTP_ACCEPT="application/json",
        )


class UnitTests(TestCase):
    def test_command_has_users_recipe(self):
        cmd = ffmpeg.build_command("in.mov", "out.mp4", 23)
        joined = " ".join(cmd)
        for part in ("-crf 23", "-preset slow", "libx264", "-c:a aac", "-b:a 96k",
                     "+faststart", "fps=30,scale=-2:min(1080\\,ih)"):
            self.assertIn(part, joined)
        self.assertEqual(cmd[-1], "out.mp4")
        self.assertIsInstance(cmd, list)

    def test_progress_parsing(self):
        self.assertEqual(ffmpeg.parse_progress("out_time_us=5000000\n", 10), 50)
        self.assertEqual(ffmpeg.parse_progress("out_time_us=99999999999", 10), 99)
        self.assertIsNone(ffmpeg.parse_progress("out_time_us=N/A", 10))
        self.assertIsNone(ffmpeg.parse_progress("frame=3", 10))
        self.assertIsNone(ffmpeg.parse_progress("out_time_us=5", None))

    def test_download_name(self):
        j = CompressionJob(original_name="Home Page of Website.mp4")
        self.assertEqual(j.download_name, "Home Page of Website small.mp4")


class AccessTests(TestCase):
    def test_login_required(self):
        import uuid
        pk = uuid.uuid4()
        for name, args in [("compress_home", []), ("compress_detail", [pk]),
                           ("compress_status", [pk]), ("compress_download", [pk])]:
            r = self.client.get(reverse(name, args=args))
            self.assertEqual(r.status_code, 302, name)
            self.assertTrue(r["Location"].startswith("/login/"), name)


class UploadTests(Base):
    def test_form_page(self):
        r = self.client.get(reverse("compress_home"))
        self.assertContains(r, "Compress a video")
        self.assertContains(r, "Better quality (CRF 23)")

    def test_rejects_bad_extension(self):
        r = self.upload(name="x.exe")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Unsupported type", json.dumps(r.json()))
        self.assertEqual(CompressionJob.objects.count(), 0)

    def test_rejects_too_large(self):
        with self.settings(COMPRESS_MAX_BYTES=50):
            r = self.upload()
        self.assertEqual(r.status_code, 400)
        self.assertIn("too large", json.dumps(r.json()))
        self.assertEqual(CompressionJob.objects.count(), 0)

    def test_rejects_non_video_and_cleans_up(self):
        r = self.upload(content=b"just text, not a video")
        self.assertEqual(r.status_code, 400)
        self.assertIn("valid video", json.dumps(r.json()))
        self.assertEqual(CompressionJob.objects.count(), 0)

    def test_html_fallback_redirects(self):
        r = self.client.post(reverse("compress_home"),
                             {"file": SimpleUploadedFile("a.mp4", b"VIDEO" + b"0" * 10), "crf": 28})
        job = CompressionJob.objects.get()
        self.assertRedirects(r, reverse("compress_detail", args=[job.pk]))
        self.assertEqual(job.crf, 28)

    def test_upload_creates_queued_job(self):
        r = self.upload(crf=23)
        job = CompressionJob.objects.get()
        self.assertEqual(r.json(), {"ok": True, "url": reverse("compress_detail", args=[job.pk])})
        self.assertEqual((job.status, job.crf, job.duration), ("queued", 23, 10.0))
        self.assertTrue(os.path.exists(job.input_file.path))


class RunnerTests(Base):
    def make_job(self):
        self.upload()
        return CompressionJob.objects.get()

    def test_successful_run_and_download(self):
        job = self.make_job()
        src = job.input_file.path
        ffmpeg.run_job(job.pk)
        job.refresh_from_db()
        self.assertEqual((job.status, job.progress, job.output_size), ("done", 100, 5))
        self.assertFalse(os.path.exists(src), "original is removed after success")
        st = self.client.get(reverse("compress_status", args=[job.pk])).json()
        self.assertEqual(st["status"], "done")
        self.assertTrue(st["download_url"])
        r = self.client.get(reverse("compress_download", args=[job.pk]))
        self.assertEqual(b"".join(r.streaming_content), b"SMALL")
        self.assertIn('filename="clip small.mp4"', r["Content-Disposition"])
        part = self.client.get(reverse("compress_download", args=[job.pk]), HTTP_RANGE="bytes=1-2")
        self.assertEqual((part.status_code, b"".join(part.streaming_content)), (206, b"MA"))
        self.assertContains(self.client.get(reverse("compress_detail", args=[job.pk])), "clip.mp4")

    def test_failed_run_reports_error(self):
        job = self.make_job()
        with mock.patch.object(ffmpeg, "FFMPEG", _write_script("ffmpeg_fail", FAKE_FFMPEG_FAIL)):
            ffmpeg.run_job(job.pk)
        job.refresh_from_db()
        self.assertEqual(job.status, "failed")
        self.assertIn("bad codec", job.error)
        self.assertEqual(self.client.get(reverse("compress_download", args=[job.pk])).status_code, 404)

    def test_download_unavailable_until_done(self):
        job = self.make_job()
        self.assertEqual(self.client.get(reverse("compress_download", args=[job.pk])).status_code, 404)


class HousekeepingTests(Base):
    def test_cleanup_deletes_only_old_jobs_and_files(self):
        self.upload(name="old.mp4"); self.upload(name="new.mp4")
        old = CompressionJob.objects.get(original_name="old.mp4")
        folder = old.folder
        CompressionJob.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(hours=25))
        self.assertEqual(ffmpeg.cleanup_old_jobs(), 1)
        self.assertEqual(list(CompressionJob.objects.values_list("original_name", flat=True)), ["new.mp4"])
        self.assertFalse(os.path.exists(folder))

    def test_stale_jobs_marked_failed(self):
        self.upload(name="a.mp4"); self.upload(name="b.mp4")
        a = CompressionJob.objects.get(original_name="a.mp4")
        CompressionJob.objects.filter(pk=a.pk).update(
            status="processing", heartbeat=timezone.now() - timedelta(seconds=300))
        ffmpeg.mark_stale_jobs()
        self.assertEqual(CompressionJob.objects.get(pk=a.pk).status, "failed")
        self.assertEqual(CompressionJob.objects.get(original_name="b.mp4").status, "queued")

    def test_management_command(self):
        from django.core.management import call_command
        self.upload()
        CompressionJob.objects.update(created_at=timezone.now() - timedelta(hours=30))
        call_command("cleanup_compression")
        self.assertEqual(CompressionJob.objects.count(), 0)
