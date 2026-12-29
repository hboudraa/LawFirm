import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.core.models import BaseModel, LookupBase, SequenceCounter
from apps.core.storage import private_storage


class CaseType(LookupBase):
    class Meta(LookupBase.Meta):
        verbose_name = "نوع قضية"
        verbose_name_plural = "أنواع القضايا"


class CaseStage(LookupBase):
    class Meta(LookupBase.Meta):
        verbose_name = "مرحلة قضية"
        verbose_name_plural = "مراحل القضايا"


class Court(LookupBase):
    class CourtType(models.TextChoices):
        COURT = "court", "محكمة"
        COUNCIL = "council", "مجلس قضائي"
        ADMIN_COURT = "admin_court", "محكمة إدارية"
        SUPREME = "supreme", "المحكمة العليا"
        STATE_COUNCIL = "state_council", "مجلس الدولة"
        OTHER = "other", "أخرى"

    court_type = models.CharField("نوع الجهة", max_length=20, choices=CourtType.choices, default=CourtType.COURT)
    wilaya = models.CharField("الولاية", max_length=100, blank=True)

    class Meta(LookupBase.Meta):
        verbose_name = "جهة قضائية"
        verbose_name_plural = "الجهات القضائية"


class FileStatus(models.TextChoices):
    OPEN = "open", "مفتوح"
    CLOSED = "closed", "مغلق"


class CaseFile(BaseModel):
    """الملف (Dossier): وعاء يضم قضية أو أكثر وموكلاً أو أكثر."""

    number = models.CharField("رقم الملف", max_length=30, unique=True, editable=False)
    opened_on = models.DateField("تاريخ فتح الملف", default=timezone.localdate)
    status = models.CharField("حالة الملف", max_length=10, choices=FileStatus.choices, default=FileStatus.OPEN, db_index=True)
    clients = models.ManyToManyField("clients.Client", verbose_name="الموكلون", related_name="case_files")
    lead_lawyer = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="المحامي المسؤول", null=True, blank=True,
        on_delete=models.PROTECT, related_name="led_files",
    )
    assistant = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="المساعد المسؤول", null=True, blank=True,
        on_delete=models.PROTECT, related_name="assisted_files",
    )
    is_confidential = models.BooleanField("سري", default=False)
    notes = models.TextField("ملاحظات", blank=True)

    class Meta:
        verbose_name = "ملف"
        verbose_name_plural = "الملفات"
        ordering = ["-opened_on", "-created_at"]

    def __str__(self):
        return self.number

    def save(self, *args, **kwargs):
        if not self.number:
            from apps.lawyers.models import OfficeSettings

            year = self.opened_on.year if self.opened_on else timezone.localdate().year
            prefix = OfficeSettings.load().file_prefix
            self.number = f"{prefix}-{year}-{SequenceCounter.next_value('casefile', year):04d}"
        super().save(*args, **kwargs)


class LegalCase(BaseModel):
    """القضية (Affaire) داخل الملف: لكل جهة قضائية ورقم قضية."""

    case_file = models.ForeignKey(CaseFile, verbose_name="الملف", on_delete=models.PROTECT, related_name="legal_cases")
    court = models.ForeignKey(Court, verbose_name="الجهة القضائية", on_delete=models.PROTECT, related_name="legal_cases")
    case_number = models.CharField("رقم القضية", max_length=50, blank=True)
    case_type = models.ForeignKey(CaseType, verbose_name="نوع القضية", on_delete=models.PROTECT, related_name="legal_cases")
    stage = models.ForeignKey(CaseStage, verbose_name="مرحلة القضية", on_delete=models.PROTECT, related_name="legal_cases")
    subject = models.CharField("موضوع الدعوى أو التهمة", max_length=255)
    first_hearing_date = models.DateField("تاريخ أول جلسة", null=True, blank=True)
    notes = models.TextField("ملاحظات", blank=True)

    class Meta:
        verbose_name = "قضية"
        verbose_name_plural = "القضايا"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["court", "case_number"], condition=~models.Q(case_number=""),
                name="uniq_court_case_number",
            )
        ]

    def __str__(self):
        return f"{self.case_number or 'بدون رقم'} — {self.subject}"


class PartySide(models.TextChoices):
    CLIENT = "client", "في حق الموكل"
    OPPONENT = "opponent", "خصم"


class PartyCapacity(models.TextChoices):
    PLAINTIFF = "plaintiff", "مدعٍ"
    DEFENDANT = "defendant", "مدعى عليه"
    OTHER = "other", "أخرى"


class CaseParty(BaseModel):
    legal_case = models.ForeignKey(LegalCase, verbose_name="القضية", on_delete=models.PROTECT, related_name="parties")
    side = models.CharField("طبيعة الطرف", max_length=10, choices=PartySide.choices)
    name = models.CharField("الاسم واللقب", max_length=200)
    birth_date = models.DateField("تاريخ الميلاد", null=True, blank=True)
    birth_place = models.CharField("مكان الميلاد", max_length=150, blank=True)
    capacity = models.CharField("الصفة", max_length=10, choices=PartyCapacity.choices)
    is_detained = models.BooleanField("موقوف", default=False)
    linked_client = models.ForeignKey(
        "clients.Client", verbose_name="الموكل", null=True, blank=True,
        on_delete=models.PROTECT, related_name="party_roles",
    )
    mandate_date = models.DateField("تاريخ التوكيل", null=True, blank=True)
    notes = models.TextField("ملاحظات", blank=True)

    class Meta:
        verbose_name = "طرف"
        verbose_name_plural = "الأطراف"
        ordering = ["side", "created_at"]

    def __str__(self):
        return self.name

    def clean(self):
        errors = {}
        if self.side == PartySide.OPPONENT:
            if self.linked_client_id:
                errors["linked_client"] = "الخصم لا يُربط بموكل."
            if self.mandate_date:
                errors["mandate_date"] = "تاريخ التوكيل خاص بالطرف الموكِّل."
        if errors:
            raise ValidationError(errors)


class EventKind(models.TextChoices):
    POSTPONEMENT = "postponement", "تأجيل"
    RULING = "ruling", "منطوق"
    JUDGMENT = "judgment", "صدور حكم"
    APPEAL_FILED = "appeal_filed", "طعن"
    APPEAL = "appeal", "استئناف"
    OTHER = "other", "إجراء آخر"


class ImmutableError(Exception):
    pass


class CaseEvent(models.Model):
    """حدث في السجل الزمني للقضية: يُضاف ولا يُعدَّل ولا يُحذف."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    legal_case = models.ForeignKey(LegalCase, verbose_name="القضية", on_delete=models.PROTECT, related_name="events")
    kind = models.CharField("نوع الإجراء", max_length=20, choices=EventKind.choices)
    event_date = models.DateField("تاريخ الإجراء")
    reason = models.CharField("السبب", max_length=255, blank=True)
    details = models.TextField("التفاصيل", blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="سجّله", null=True, on_delete=models.PROTECT, related_name="+",
    )
    created_at = models.DateTimeField("تاريخ التسجيل", auto_now_add=True)

    class Meta:
        verbose_name = "حدث قضية"
        verbose_name_plural = "أحداث القضايا"
        ordering = ["-event_date", "-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} — {self.event_date}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableError("أحداث القضية لا تُعدَّل: أضف حدثاً جديداً للتصحيح.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableError("أحداث القضية لا تُحذف.")


class Judgment(BaseModel):
    legal_case = models.ForeignKey(LegalCase, verbose_name="القضية", on_delete=models.PROTECT, related_name="judgments")
    index_number = models.CharField("رقم الفهرس", max_length=50, blank=True)
    judgment_date = models.DateField("تاريخ الحكم أو القرار")
    is_delivered = models.BooleanField("تسليم الحكم أو القرار", default=False)
    executory_copy_delivered = models.BooleanField("تسليم النسخة التنفيذية", default=False)
    ruling_text = models.TextField("منطوق الحكم", blank=True)
    notes = models.TextField("ملاحظات", blank=True)
    file = models.FileField("نسخة إلكترونية", upload_to="judgments/", storage=private_storage, blank=True)

    class Meta:
        verbose_name = "حكم أو قرار"
        verbose_name_plural = "الأحكام والقرارات"
        ordering = ["-judgment_date", "-created_at"]

    def __str__(self):
        return f"{self.index_number or 'بدون فهرس'} — {self.judgment_date}"
