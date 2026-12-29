import uuid

from django.conf import settings
from django.db import models

from apps.core.models import BaseModel, LookupBase
from apps.core.storage import private_storage


class DocumentType(LookupBase):
    class Meta(LookupBase.Meta):
        verbose_name = "نوع وثيقة"
        verbose_name_plural = "أنواع الوثائق"


class Nature(models.TextChoices):
    ORIGINAL = "original", "أصلية"
    COPY = "copy", "نسخة"


class DocStatus(models.TextChoices):
    AT_OFFICE = "at_office", "لدى المكتب"
    AT_COURT = "at_court", "لدى الجهة القضائية"
    RETURNED = "returned", "أُعيدت للموكل"


class MovementKind(models.TextChoices):
    RECEIVED = "received", "استلام من الموكل"
    SUBMITTED_COURT = "submitted_court", "تسليم للجهة القضائية"
    RETRIEVED_COURT = "retrieved_court", "استرجاع من الجهة القضائية"
    RETURNED_CLIENT = "returned_client", "إرجاع للموكل"


class ImmutableError(Exception):
    pass


class CaseDocument(BaseModel):
    case_file = models.ForeignKey("cases.CaseFile", verbose_name="الملف", on_delete=models.PROTECT, related_name="documents")
    client = models.ForeignKey("clients.Client", verbose_name="الموكل", on_delete=models.PROTECT, related_name="documents")
    name = models.CharField("اسم الوثيقة", max_length=200)
    document_type = models.ForeignKey(DocumentType, verbose_name="نوع الوثيقة", null=True, blank=True,
                                      on_delete=models.PROTECT, related_name="documents")
    nature = models.CharField("طبيعة الوثيقة", max_length=10, choices=Nature.choices)
    # الحالة تُحدَّث من خدمة تسجيل الحركات فقط، ولا تُعدَّل من أي نموذج
    status = models.CharField("الحالة", max_length=12, choices=DocStatus.choices, default=DocStatus.AT_OFFICE,
                              editable=False, db_index=True)
    received_on = models.DateField("تاريخ الاستلام")
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="المستلِم", null=True, editable=False,
                                    on_delete=models.PROTECT, related_name="+")
    expected_return_on = models.DateField("تاريخ الإرجاع المتوقع", null=True, blank=True)
    file = models.FileField("نسخة إلكترونية", upload_to="documents/", storage=private_storage, blank=True)
    notes = models.TextField("ملاحظات", blank=True)

    class Meta:
        verbose_name = "وثيقة"
        verbose_name_plural = "الوثائق"
        ordering = ["-received_on", "-created_at"]

    def __str__(self):
        return self.name

    @property
    def is_original(self):
        return self.nature == Nature.ORIGINAL


class DocumentMovement(models.Model):
    """سجل حركة الوثيقة: للإضافة فقط."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(CaseDocument, verbose_name="الوثيقة", on_delete=models.PROTECT, related_name="movements")
    kind = models.CharField("الحركة", max_length=20, choices=MovementKind.choices)
    movement_date = models.DateField("التاريخ")
    court = models.ForeignKey("cases.Court", verbose_name="الجهة القضائية", null=True, blank=True,
                              on_delete=models.PROTECT, related_name="+")
    receipt_number = models.CharField("رقم الوصل", max_length=30, blank=True, editable=False)
    notes = models.CharField("ملاحظات", max_length=255, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="سجّلها", null=True,
                                    on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField("تاريخ التسجيل", auto_now_add=True)

    class Meta:
        verbose_name = "حركة وثيقة"
        verbose_name_plural = "حركات الوثائق"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["receipt_number"], condition=~models.Q(receipt_number=""),
                                    name="uniq_document_receipt_number")
        ]

    def __str__(self):
        return f"{self.get_kind_display()} — {self.movement_date}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableError("حركات الوثائق لا تُعدَّل.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableError("حركات الوثائق لا تُحذف.")
