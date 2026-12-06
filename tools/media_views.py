import mimetypes
import os

from django.conf import settings
from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.utils._os import safe_join
from django.utils.http import content_disposition_header

CHUNK = 1024 * 1024


def _iter_range(path, start, length):
    with open(path, "rb") as fh:
        fh.seek(start)
        remaining = length
        while remaining > 0:
            data = fh.read(min(CHUNK, remaining))
            if not data:
                break
            remaining -= len(data)
            yield data


def range_file_response(request, full, download_name=None):
    """Stream a file with HTTP Range support (for video seeking and resumable downloads)."""
    size = os.path.getsize(full)
    ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"

    start, end, status = 0, size - 1, 200
    rng = request.headers.get("Range", "")
    if rng.startswith("bytes=") and "," not in rng:
        a, _, b = rng[6:].partition("-")
        try:
            if a == "":  # suffix range: last N bytes
                start = max(size - int(b), 0)
            else:
                start = int(a)
                if b:
                    end = min(int(b), size - 1)
        except ValueError:
            start, end = 0, size - 1
        else:
            if start > end or start >= size:
                resp = HttpResponse(status=416)
                resp["Content-Range"] = f"bytes */{size}"
                return resp
            status = 206

    length = end - start + 1
    resp = StreamingHttpResponse(_iter_range(full, start, length), status=status, content_type=ctype)
    resp["Content-Length"] = str(length)
    resp["Accept-Ranges"] = "bytes"
    resp["X-Content-Type-Options"] = "nosniff"
    if download_name:
        resp["Content-Disposition"] = content_disposition_header(True, download_name)
        resp["Cache-Control"] = "private, no-store"
    else:
        resp["Cache-Control"] = "private, max-age=3600"
    if status == 206:
        resp["Content-Range"] = f"bytes {start}-{end}/{size}"
    return resp


def serve_media(request, path):
    """Serve uploaded files (photos) with Range support."""
    try:
        full = safe_join(settings.MEDIA_ROOT, path)
    except Exception:
        raise Http404
    if not os.path.isfile(full):
        raise Http404
    return range_file_response(request, full)
