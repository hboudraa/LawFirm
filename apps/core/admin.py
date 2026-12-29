"""أساسات مشتركة للوحة إدارة Django (/admin/)."""
from django.contrib import admin
from django.db import models

from apps.core.forms import PrivateFileWidget
from apps.core.storage import private_storage


class ViewOnlyAdmin(admin.ModelAdmin):
    """للسجلات المضافة فقط (لا تُعدَّل ولا تُحذف): تُعرض للقراءة دون أي إمكانية تغيير.

    يحمي اللوحة من كسر قاعدة «الإضافة فقط» التي يفرضها النموذج نفسه
    (الدفعات، سجلات العكس، أحداث القضايا، حركات الوثائق، سجل النشاطات):
    النموذج يرمي استثناءً عند أي تعديل أو حذف، واللوحة تمنع العملية من الأساس.
    """

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        # تُعرض كل حقول السجل للقراءة فقط داخل نموذج التغيير بدل تركه فارغاً.
        return [f.name for f in self.model._meta.fields]


class SingletonAdmin(admin.ModelAdmin):
    """للسجلات الوحيدة (إعدادات المكتب، ملف المحامي): كائن واحد فقط ولا يُحذف."""

    def has_add_permission(self, request):
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class PrivateStorageFilesMixin:
    """يستبدل widget حقول الملفات الخاصة بـ PrivateFileWidget الآمن.

    الـ widget الافتراضي (ClearableFileInput) يقرأ value.url عند وجود ملف،
    وPrivateStorage.url() يرمي ValueError عمداً فينهار نموذج التغيير؛
    الـ widget الخاص يعرض اسم الملف دون استدعاء الرابط.
    """

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        if isinstance(db_field, models.FileField) and db_field.storage is private_storage:
            widget = PrivateFileWidget()
            widget.is_required = formfield.required
            formfield.widget = widget
        return formfield
