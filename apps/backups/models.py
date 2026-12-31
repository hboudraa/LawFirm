import uuid

from django.conf import settings
from django.db import models


class BackupRecord(models.Model):
    class Kind(models.TextChoices):
        MANUAL = "manual", "يدوية"
        SCHEDULED = "scheduled", "مجدولة"
        PRE_RESTORE = "pre_restore", "قبل استعادة"

    class Status(models.TextChoices):
        RUNNING = "running", "جارية"
        OK = "ok", "تمت"
        VERIFIED = "verified", "تمت وتم التحقق منها"
        FAILED = "failed", "فشلت"
        CORRUPT = "corrupt", "تالفة"
        PRUNED = "pruned", "حُذفت وفق سياسة الاحتفاظ"

    class CopyStatus(models.TextChoices):
        NONE = "none", "لا نسخة ثانية"
        OK = "ok", "نُسخت"
        FAILED = "failed", "فشل النسخ"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField("تاريخ النسخة", auto_now_add=True, db_index=True)
    kind = models.CharField("النوع", max_length=12, choices=Kind.choices, default=Kind.MANUAL)
    filename = models.CharField("اسم الملف", max_length=200)
    size_bytes = models.BigIntegerField("الحجم", default=0)
    sha256 = models.CharField("بصمة الملف", max_length=64, blank=True)
    status = models.CharField("الحالة", max_length=10, choices=Status.choices, default=Status.RUNNING, db_index=True)
    copy_status = models.CharField("النسخة الثانية", max_length=6, choices=CopyStatus.choices, default=CopyStatus.NONE)
    verified_at = models.DateTimeField("آخر تحقق", null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
                                   related_name="+", verbose_name="أنشأها")
    note = models.CharField("ملاحظة", max_length=255, blank=True)
    error = models.TextField("الخطأ", blank=True)

    class Meta:
        verbose_name = "نسخة احتياطية"
        verbose_name_plural = "النسخ الاحتياطية"
        ordering = ["-created_at"]

    def __str__(self):
        return self.filename
