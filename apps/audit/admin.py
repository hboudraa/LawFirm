from django.contrib import admin

from apps.core.admin import ViewOnlyAdmin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(ViewOnlyAdmin):
    """سجل النشاطات لا يُعدَّل ولا يُحذف: اللوحة تعرضه للقراءة فقط مع تصفية وتاريخ."""

    list_display = ("created_at", "user", "username", "action", "model_label", "object_repr", "ip_address")
    list_filter = ("action", "user", "created_at")
    search_fields = ("username", "object_repr", "object_id", "ip_address")
    date_hierarchy = "created_at"
