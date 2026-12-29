from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.core.models import BaseModel


class TaskPriority(models.TextChoices):
    LOW = "low", "منخفضة"
    NORMAL = "normal", "عادية"
    HIGH = "high", "عالية"
    URGENT = "urgent", "عاجلة"


class TaskStatus(models.TextChoices):
    NEW = "new", "جديدة"
    IN_PROGRESS = "in_progress", "قيد التنفيذ"
    DONE = "done", "مكتملة"
    CANCELLED = "cancelled", "ملغاة"


OPEN_STATUSES = (TaskStatus.NEW, TaskStatus.IN_PROGRESS)


class Task(BaseModel):
    title = models.CharField("عنوان المهمة", max_length=200)
    description = models.TextField("الوصف", blank=True)
    case_file = models.ForeignKey("cases.CaseFile", verbose_name="الملف المرتبط", null=True, blank=True,
                                  on_delete=models.PROTECT, related_name="tasks")
    client = models.ForeignKey("clients.Client", verbose_name="الموكل المرتبط", null=True, blank=True,
                               on_delete=models.PROTECT, related_name="tasks")
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="المكلَّف", on_delete=models.PROTECT,
                                 related_name="assigned_tasks")
    start_date = models.DateField("تاريخ البداية", null=True, blank=True)
    due_date = models.DateField("الموعد النهائي", null=True, blank=True, db_index=True)
    priority = models.CharField("الأولوية", max_length=10, choices=TaskPriority.choices, default=TaskPriority.NORMAL)
    status = models.CharField("الحالة", max_length=12, choices=TaskStatus.choices, default=TaskStatus.NEW,
                              editable=False, db_index=True)
    completed_at = models.DateTimeField("أُنجزت في", null=True, blank=True, editable=False)
    notes = models.TextField("ملاحظات", blank=True)

    class Meta:
        verbose_name = "مهمة"
        verbose_name_plural = "المهام"
        ordering = ["due_date", "-created_at"]

    def __str__(self):
        return self.title

    @property
    def is_overdue(self):
        """«متأخرة» تُحسب من الموعد النهائي وتاريخ اليوم، ولا تُخزَّن كحالة."""
        return bool(self.due_date) and self.status in OPEN_STATUSES and self.due_date < timezone.localdate()

    @property
    def days_left(self):
        return (self.due_date - timezone.localdate()).days if self.due_date else None

    def clean(self):
        if self.start_date and self.due_date and self.due_date < self.start_date:
            raise ValidationError({"due_date": "الموعد النهائي لا يسبق تاريخ البداية."})
