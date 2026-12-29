from django.contrib import admin

from apps.core.admin import PrivateStorageFilesMixin, ViewOnlyAdmin

from .models import CaseDocument, DocumentMovement, DocumentType


@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(CaseDocument)
class CaseDocumentAdmin(PrivateStorageFilesMixin, admin.ModelAdmin):
    list_display = (
        "name", "case_file", "client", "document_type",
        "nature", "status", "received_on", "is_archived",
    )
    list_filter = ("nature", "status", "document_type", "is_archived")
    search_fields = ("name", "notes")


@admin.register(DocumentMovement)
class DocumentMovementAdmin(ViewOnlyAdmin):
    """حركات الوثائق تُضاف ولا تُعدَّل ولا تُحذف: اللوحة تعرضها للقراءة فقط."""

    list_display = ("document", "kind", "movement_date", "court", "receipt_number", "recorded_by", "created_at")
    list_filter = ("kind", "movement_date")
    search_fields = ("receipt_number", "notes")
