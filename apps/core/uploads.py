"""فحص الملفات المرفوعة: الامتداد والحجم والتوقيع الفعلي للملف (وليس الامتداد وحده)."""
from django.core.exceptions import ValidationError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
SIGNATURES = {
    ".pdf": [b"%PDF-"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
}


def validate_upload(f, max_bytes=MAX_UPLOAD_BYTES):
    name = (getattr(f, "name", "") or "").lower()
    ext = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in SIGNATURES:
        raise ValidationError("الصيغ المسموحة: PDF وJPG وPNG.")
    if f.size > max_bytes:
        raise ValidationError("حجم الملف يجب ألا يتجاوز 10 ميغابايت.")
    head = f.read(16)
    f.seek(0)
    if not any(head.startswith(sig) for sig in SIGNATURES[ext]):
        raise ValidationError("محتوى الملف لا يطابق امتداده.")
    return f
