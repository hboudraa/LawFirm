import uuid

from django.conf import settings
from django.db import models


class AuditError(Exception):
    pass


class AppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AuditError("سجل النشاطات لا يُعدَّل.")

    def delete(self):
        raise AuditError("سجل النشاطات لا يُحذف.")


class Action(models.TextChoices):
    CREATE = "create", "إضافة"
    UPDATE = "update", "تعديل"
    ARCHIVE = "archive", "أرشفة"
    RESTORE = "restore", "استعادة"
    LOGIN = "login", "دخول"
    LOGOUT = "logout", "خروج"
    LOGIN_FAILED = "login_failed", "محاولة دخول فاشلة"
    PERMISSIONS = "permissions", "تغيير صلاحيات"
    PASSWORD_RESET = "password_reset", "إعادة تعيين كلمة المرور"
    PRINT = "print", "طباعة"
    EXPORT = "export", "تصدير"
    BACKUP = "backup", "نسخ احتياطي"
    BACKUP_RESTORE = "backup_restore", "استعادة نسخة احتياطية"
    LOCKOUT = "lockout", "قفل حساب مؤقت"
    PASSWORD_CHANGE = "password_change", "تغيير كلمة المرور"
    TWOFA_ENABLE = "twofa_enable", "تفعيل التحقق بخطوتين"
    TWOFA_DISABLE = "twofa_disable", "إيقاف التحقق بخطوتين"
    TWOFA_FAILED = "twofa_failed", "فشل التحقق بخطوتين"
    TWOFA_RESET = "twofa_reset", "إعادة تعيين التحقق بخطوتين"


class AuditLog(models.Model):
    """سجل للإضافة فقط: لا تعديل ولا حذف عبر التطبيق."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField("الوقت", auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+", verbose_name="المستخدم",
    )
    username = models.CharField("اسم المستخدم", max_length=150, blank=True)
    action = models.CharField("العملية", max_length=20, choices=Action.choices, db_index=True)
    model_label = models.CharField("النموذج", max_length=100, blank=True)
    object_id = models.CharField("المعرّف", max_length=64, blank=True)
    object_repr = models.CharField("السجل", max_length=255, blank=True)
    changes = models.JSONField("التغييرات", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("عنوان IP", null=True, blank=True)

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        verbose_name = "سجل نشاط"
        verbose_name_plural = "سجل النشاطات"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["model_label", "object_id"])]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise AuditError("سجل النشاطات لا يُعدَّل.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditError("سجل النشاطات لا يُحذف.")
