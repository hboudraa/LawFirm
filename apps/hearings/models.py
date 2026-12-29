from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.core.models import BaseModel, LookupBase


class HearingType(LookupBase):
    class Meta(LookupBase.Meta):
        verbose_name = "نوع جلسة"
        verbose_name_plural = "أنواع الجلسات"


class Hearing(BaseModel):
    legal_case = models.ForeignKey("cases.LegalCase", verbose_name="القضية", on_delete=models.PROTECT, related_name="hearings")
    court = models.ForeignKey("cases.Court", verbose_name="الجهة القضائية", on_delete=models.PROTECT, related_name="hearings")
    hearing_date = models.DateField("تاريخ الجلسة", db_index=True)
    hearing_time = models.TimeField("ساعة الجلسة", null=True, blank=True)
    room = models.CharField("رقم القاعة", max_length=30, blank=True)
    hearing_type = models.ForeignKey(HearingType, verbose_name="نوع الجلسة", null=True, blank=True,
                                     on_delete=models.PROTECT, related_name="hearings")
    lawyer = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="المحامي المكلف", null=True, blank=True,
                               on_delete=models.PROTECT, related_name="hearings")
    outcome = models.TextField("نتيجة الجلسة", blank=True)
    is_postponed = models.BooleanField("تم التأجيل", default=False)
    postponement_reason = models.CharField("سبب التأجيل", max_length=255, blank=True)
    next_hearing_date = models.DateField("تاريخ الجلسة القادمة", null=True, blank=True)
    notes = models.TextField("ملاحظات", blank=True)

    class Meta:
        verbose_name = "جلسة"
        verbose_name_plural = "الجلسات"
        ordering = ["hearing_date", "hearing_time"]
        indexes = [models.Index(fields=["hearing_date", "is_archived"])]

    def __str__(self):
        return f"{self.hearing_date} — {self.legal_case}"

    @property
    def days_remaining(self):
        """الأيام المتبقية تُحسب دائماً من تاريخ اليوم (سالبة = متأخرة)."""
        return (self.hearing_date - timezone.localdate()).days

    @property
    def needs_outcome(self):
        """جلسة مضت دون تسجيل نتيجة أو تأجيل."""
        return self.hearing_date < timezone.localdate() and not self.outcome.strip() and not self.is_postponed

    def clean(self):
        errors = {}
        if self.is_postponed and not self.next_hearing_date:
            errors["next_hearing_date"] = "حدّد تاريخ الجلسة القادمة عند التأجيل."
        if self.next_hearing_date and isinstance(self.hearing_date, date) and self.next_hearing_date <= self.hearing_date:
            errors["next_hearing_date"] = "الجلسة القادمة يجب أن تكون بعد تاريخ هذه الجلسة."
        if errors:
            raise ValidationError(errors)
