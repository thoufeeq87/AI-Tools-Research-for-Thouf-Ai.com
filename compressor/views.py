import os

from django.conf import settings
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from tools.media_views import range_file_response

from . import ffmpeg
from .forms import ACCEPT, CompressForm
from .models import CompressionJob


def _housekeeping():
    ffmpeg.mark_stale_jobs()
    ffmpeg.cleanup_old_jobs()


def _wants_json(request):
    return "application/json" in request.headers.get("Accept", "")


def _error(request, form, message=None, status=400):
    errors = {k: [str(e) for e in v] for k, v in form.errors.items()} if form else {}
    if message:
        errors.setdefault("file", []).append(message)
    if _wants_json(request):
        return JsonResponse({"ok": False, "errors": errors}, status=status)
    return None


def compress_home(request):
    _housekeeping()
    form = CompressForm()
    if request.method == "POST":
        max_bytes = settings.COMPRESS_MAX_BYTES
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        if length > max_bytes + 1024 * 1024:  # reject before reading a huge body
            form = CompressForm()
            form.add_error("file", f"File is too large (max {max_bytes / 1024**3:g} GB).")
            return _error(request, form) or render(request, "compressor/form.html", _ctx(form), status=400)

        form = CompressForm(request.POST, request.FILES)
        if form.is_valid():
            f = form.cleaned_data["file"]
            job = CompressionJob.objects.create(
                original_name=f.name[:255], input_file=f,
                crf=form.cleaned_data["crf"], input_size=f.size)
            try:
                job.duration = ffmpeg.probe_duration(job.input_file.path)
            except ffmpeg.ProbeError:
                job.delete()
                form.add_error("file", "This doesn't look like a valid video file.")
                return _error(request, form) or render(request, "compressor/form.html", _ctx(form), status=400)
            job.save(update_fields=["duration"])
            ffmpeg.start_job(job)
            url = reverse("compress_detail", args=[job.pk])
            if _wants_json(request):
                return JsonResponse({"ok": True, "url": url})
            return redirect(url)
        return _error(request, form) or render(request, "compressor/form.html", _ctx(form), status=400)
    return render(request, "compressor/form.html", _ctx(form))


def _ctx(form):
    return {
        "form": form,
        "accept": ACCEPT,
        "max_gb": settings.COMPRESS_MAX_BYTES / 1024**3,
        "ttl_hours": settings.COMPRESS_JOB_TTL_HOURS,
        "jobs": CompressionJob.objects.all()[:15],
    }


def compress_detail(request, pk):
    ffmpeg.mark_stale_jobs()
    job = get_object_or_404(CompressionJob, pk=pk)
    return render(request, "compressor/detail.html", {"job": job, "ttl_hours": settings.COMPRESS_JOB_TTL_HOURS})


def compress_status(request, pk):
    ffmpeg.mark_stale_jobs()
    job = get_object_or_404(CompressionJob, pk=pk)
    return JsonResponse({
        "status": job.status,
        "status_label": job.get_status_display(),
        "progress": job.progress,
        "error": job.error,
        "input_size": job.input_size,
        "output_size": job.output_size,
        "saved_percent": job.saved_percent,
        "download_url": reverse("compress_download", args=[job.pk]) if job.status == job.Status.DONE else "",
    })


def compress_download(request, pk):
    job = get_object_or_404(CompressionJob, pk=pk, status=CompressionJob.Status.DONE)
    if not job.output_path or not os.path.isfile(job.output_path):
        raise Http404
    return range_file_response(request, job.output_path, download_name=job.download_name)
