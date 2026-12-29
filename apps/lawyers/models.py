import uuid

from django.db import models

from apps.core.storage import private_storage


class SingletonModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    updated_at = models.DateTimeField("آخر تعديل", auto_now=True)

    class Meta:
        abstract = True

    @classmethod
    def load(cls):
        obj = cls.objects.order_by("updated_at").first()
        return obj or cls.objects.create()


class OfficeSettings(SingletonModel):
    name = models.CharField("اسم المكتب", max_length=150, default="ANIE LAW OFFICE")
    subtitle = models.CharField("وصف المكتب", max_length=150, default="نظام إدارة مكتب المحاماة", blank=True)
    address = models.CharField("العنوان", max_length=255, blank=True)
    phone_1 = models.CharField("الهاتف الأول", max_length=30, blank=True)
    phone_2 = models.CharField("الهاتف الثاني", max_length=30, blank=True)
    email = models.EmailField("البريد الإلكتروني", blank=True)
    tax_id = models.CharField("الرقم الجبائي (اختياري، يُطبع إن وُجد)", max_length=50, blank=True)
    logo = models.ImageField("الشعار", upload_to="office/", storage=private_storage, blank=True)
    footer_text = models.CharField("تذييل المستندات", max_length=255, blank=True)
    client_prefix = models.CharField("بادئة رقم الموكل", max_length=10, default="M")
    file_prefix = models.CharField("بادئة رقم الملف", max_length=10, default="D")
    receipt_prefix = models.CharField("بادئة رقم الإيصال", max_length=10, default="F")
    hearing_alert_days = models.PositiveSmallIntegerField("التنبيه بالجلسات القادمة خلال (أيام)", default=7)
    document_hold_days = models.PositiveSmallIntegerField("اعتبار الوثيقة متأخرة الإرجاع بعد (أيام)", default=30)
    stale_case_days = models.PositiveSmallIntegerField("اعتبار القضية غير محدّثة بعد (أيام)", default=30)

    class Meta:
        verbose_name = "إعدادات المكتب"
        verbose_name_plural = "إعدادات المكتب"

    def __str__(self):
        return self.name


class LawyerProfile(SingletonModel):
    full_name = models.CharField("الاسم واللقب", max_length=150, blank=True)
    national_number = models.CharField("الرقم الوطني", max_length=50, blank=True)
    jurisdiction = models.CharField("الجهة القضائية", max_length=150, blank=True)
    bar_council = models.CharField("مجلس قضاء الانتماء", max_length=150, blank=True)
    address = models.CharField("عنوان المكتب", max_length=255, blank=True)
    phone_1 = models.CharField("الهاتف الأول", max_length=30, blank=True)
    extra_phones = models.CharField("أرقام هاتف إضافية", max_length=255, blank=True)
    email = models.EmailField("البريد الإلكتروني", blank=True)
    photo = models.ImageField("الصورة", upload_to="lawyer/", storage=private_storage, blank=True)
    extra_info = models.TextField("معلومات إضافية", blank=True)

    class Meta:
        verbose_name = "ملف المحامي"
        verbose_name_plural = "ملف المحامي"

    def __str__(self):
        return self.full_name or "ملف المحامي"
