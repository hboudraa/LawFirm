import uuid

from django.conf import settings
from django.db import models, transaction


class BaseModel(models.Model):
    """أساس كل النماذج: مفتاح UUID، تواريخ الإنشاء والتعديل، الأرشفة، ومنشئ السجل."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    updated_at = models.DateTimeField("تاريخ آخر تعديل", auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="أنشأه",
        null=True,
        blank=True,
        editable=False,
        on_delete=models.PROTECT,
        related_name="+",
    )
    is_archived = models.BooleanField("مؤرشف", default=False, db_index=True)

    class Meta:
        abstract = True


class LookupBase(BaseModel):
    """جدول مرجعي قابل للتعديل من الإعدادات (يُعطَّل ولا يُحذف)."""

    name = models.CharField("الاسم", max_length=150, unique=True)
    is_active = models.BooleanField("مفعّل", default=True)
    sort_order = models.PositiveIntegerField("الترتيب", default=0)

    class Meta:
        abstract = True
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class SequenceCounter(models.Model):
    """عدّاد تسلسلي آمن لا يتكرر (أرقام الموكلين والملفات والإيصالات)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=50)
    year = models.PositiveIntegerField(default=0)
    last_value = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "year"], name="uniq_sequence_name_year")]

    @classmethod
    def next_value(cls, name, year=0):
        with transaction.atomic():
            counter, _ = cls.objects.select_for_update().get_or_create(name=name, year=year)
            counter.last_value += 1
            counter.save(update_fields=["last_value"])
            return counter.last_value
