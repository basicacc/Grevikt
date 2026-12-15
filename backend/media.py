"""Post-processing for received media files (screenshots, webcam frames, clipboard images)."""
from pathlib import Path

_IMAGE_TAGS = {"SCREENSHOT", "WEBCAM", "CLIPBOARD_IMG"}
MAX_WIDTH    = 1280
JPEG_QUALITY = 80


def compress_image(path: Path) -> Path:
    """Convert path to JPEG, resize to MAX_WIDTH if wider. Returns new path (may differ).
    Replaces the original file on disk. Returns original path unchanged on failure."""
    if path.suffix.lower() in (".jpg", ".jpeg"):
        return path  # already JPEG — nothing to do
    try:
        from PIL import Image
        import io as _io
        img = Image.open(path)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        if img.width > MAX_WIDTH:
            ratio = MAX_WIDTH / img.width
            img = img.resize((MAX_WIDTH, int(img.height * ratio)), Image.LANCZOS)
        buf = _io.BytesIO()
        img.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        new_path = path.with_suffix(".jpg")
        new_path.write_bytes(buf.getvalue())
        if new_path != path:
            path.unlink(missing_ok=True)
        return new_path
    except Exception:
        return path


def maybe_compress(tag: str, path: Path) -> Path:
    """Compress if this is an image tag. Returns (possibly new) path."""
    if tag.upper() in _IMAGE_TAGS:
        return compress_image(path)
    return path
