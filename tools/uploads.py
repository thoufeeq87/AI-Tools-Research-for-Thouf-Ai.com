import os

MB = 1024 * 1024
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
MAX_IMAGE_BYTES = 10 * MB
ACCEPT = ",".join(sorted(IMAGE_EXTS))


def validate_uploads(files):
    """Return ([(file, kind)], [error messages]) for a list of uploaded files."""
    ok, errors = [], []
    for f in files:
        ext = os.path.splitext(f.name)[1].lower()
        if ext in IMAGE_EXTS:
            kind, limit = "image", MAX_IMAGE_BYTES
        else:
            errors.append(f"{f.name}: unsupported type (photos only: jpg, png, gif, webp). Put videos on YouTube and paste the link.")
            continue
        if f.size > limit:
            errors.append(f"{f.name}: too large ({f.size // MB} MB; max {limit // MB} MB).")
            continue
        ok.append((f, kind))
    return ok, errors


def save_uploads(tool, validated):
    from .models import ToolMedia

    for f, kind in validated:
        ToolMedia.objects.create(
            tool=tool, file=f, kind=kind, original_name=f.name[:255], size=f.size)
