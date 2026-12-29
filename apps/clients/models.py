import re

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import BaseModel, SequenceCounter

from . import geo as dz_geo


PHONE_FIELDS = ("phone_landline", "mobile_1", "mobile_2", "mobile_3")


def normalize_phone(value):
    """يحذف المسافات والنقاط والشرطات والأقواس ليسهل البحث؛ ويُبقي علامة + في البداية."""
    return re.sub(r"[\s.\-()]", "", value or "")


class ClientType(models.TextChoices):
    MALE = "male", "ذكر"
    FEMALE = "female", "أنثى"
    ORGANIZATION = "organization", "مؤسسة"


class IdDocType(models.TextChoices):
    NATIONAL_ID = "national_id", "بطاقة التعريف الوطنية"
    DRIVING_LICENSE = "driving_license", "رخصة السياقة"
    PASSPORT = "passport", "جواز السفر"


class Client(BaseModel):
    number = models.CharField("رقم الموكل", max_length=30, unique=True, editable=False)
    client_type = models.CharField("نوع الموكل", max_length=15, choices=ClientType.choices, default=ClientType.MALE)

    # شخص طبيعي
    last_name = models.CharField("اللقب", max_length=100, blank=True)
    first_name = models.CharField("الاسم", max_length=100, blank=True)
    birth_date = models.DateField("تاريخ الميلاد", null=True, blank=True)
    birth_place = models.CharField("مكان الميلاد", max_length=150, blank=True)
    father_name = models.CharField("اسم الأب", max_length=150, blank=True)
    mother_name = models.CharField("اسم ولقب الأم", max_length=150, blank=True)

    # وثيقة الهوية
    id_doc_type = models.CharField("نوع وثيقة الهوية", max_length=20, choices=IdDocType.choices, blank=True)
    id_doc_number = models.CharField("رقم الوثيقة", max_length=50, blank=True)
    id_doc_issued_on = models.DateField("تاريخ الإصدار", null=True, blank=True)

    # العنوان (رموز الولاية/الدائرة/البلدية من algeria-geo)
    daira = models.CharField("الدائرة", max_length=10, choices=dz_geo.daira_choices, blank=True)
    commune = models.CharField("البلدية", max_length=10, choices=dz_geo.commune_choices, blank=True)
    wilaya = models.CharField("الولاية", max_length=10, choices=dz_geo.wilaya_choices, blank=True, db_index=True)
    address = models.CharField("العنوان", max_length=255, blank=True)

    # الاتصال
    phone_landline = models.CharField("الهاتف الثابت", max_length=30, blank=True)
    mobile_1 = models.CharField("الهاتف المحمول الأول", max_length=30, blank=True)
    mobile_2 = models.CharField("الهاتف المحمول الثاني", max_length=30, blank=True)
    mobile_3 = models.CharField("الهاتف المحمول الثالث", max_length=30, blank=True)
    email = models.EmailField("البريد الإلكتروني", blank=True)

    # مؤسسة
    org_name = models.CharField("اسم المؤسسة", max_length=200, blank=True)
    legal_form = models.CharField("الشكل القانوني", max_length=100, blank=True)
    commercial_register = models.CharField("رقم السجل التجاري", max_length=50, blank=True)
    tax_id = models.CharField("الرقم الجبائي", max_length=50, blank=True)
    head_office = models.CharField("المقر الاجتماعي", max_length=255, blank=True)
    legal_representative = models.CharField("الممثل القانوني", max_length=150, blank=True)

    notes = models.TextField("ملاحظات", blank=True)

    class Meta:
        verbose_name = "موكل"
        verbose_name_plural = "الموكلون"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["last_name", "first_name"]), models.Index(fields=["org_name"])]

    def __str__(self):
        return f"{self.number} — {self.display_name}"

    @property
    def is_organization(self):
        return self.client_type == ClientType.ORGANIZATION

    @property
    def display_name(self):
        if self.is_organization:
            return self.org_name
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def phones(self):
        return [p for p in (self.mobile_1, self.mobile_2, self.mobile_3, self.phone_landline) if p]

    @property
    def wilaya_name(self):
        return dz_geo.wilaya_name(self.wilaya)

    @property
    def daira_name(self):
        return dz_geo.daira_name(self.daira)

    @property
    def commune_name(self):
        return dz_geo.commune_name(self.commune)

    @property
    def wilaya_label(self):
        return dz_geo.wilaya_label(self.wilaya)

    @property
    def full_address(self):
        parts = [p for p in (self.address, self.commune_name, self.daira_name, self.wilaya_name) if p]
        return "، ".join(parts)

    def clean(self):
        errors = {}
        if self.is_organization:
            if not self.org_name.strip():
                errors["org_name"] = "اسم المؤسسة مطلوب."
        else:
            if not self.first_name.strip():
                errors["first_name"] = "الاسم مطلوب."
            if not self.last_name.strip():
                errors["last_name"] = "اللقب مطلوب."
        if self.id_doc_number and not self.id_doc_type:
            errors["id_doc_type"] = "حدّد نوع وثيقة الهوية."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        for name in PHONE_FIELDS:
            setattr(self, name, normalize_phone(getattr(self, name)))
        if not self.number:
            from apps.lawyers.models import OfficeSettings

            prefix = OfficeSettings.load().client_prefix
            self.number = f"{prefix}-{SequenceCounter.next_value('client'):05d}"
        super().save(*args, **kwargs)