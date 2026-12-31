from django.contrib import admin

from apps.core.admin import ViewOnlyAdmin

from .models import BackupRecord


@admin.register(BackupRecord)
class BackupRecordAdmin(ViewOnlyAdmin):
    """سجل النسخ الاحتياطية ينشئه النظام أو الأوامر: اللوحة للقراءة فقط."""

    list_display = (
        "created_at", "kind", "filename", "size_bytes",
        "status", "copy_status", "verified_at", "created_by",
    )
    list_filter = ("kind", "status", "copy_status", "created_at")
    search_fields = ("filename", "note", "error")
    date_hierarchy = "created_at"
