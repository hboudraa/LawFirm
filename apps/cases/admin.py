from django.contrib import admin

from apps.core.admin import PrivateStorageFilesMixin, ViewOnlyAdmin

from .models import (
    CaseEvent, CaseFile, CaseParty, CaseStage, CaseType, Court, Judgment, LegalCase,
)


@admin.register(CaseType)
class CaseTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(CaseStage)
class CaseStageAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(Court)
class CourtAdmin(admin.ModelAdmin):
    list_display = ("name", "court_type", "wilaya", "is_active", "sort_order")
    list_filter = ("court_type", "is_active")
    search_fields = ("name", "wilaya")


@admin.register(CaseFile)
class CaseFileAdmin(admin.ModelAdmin):
    list_display = (
        "number", "opened_on", "status", "lead_lawyer", "assistant",
        "is_confidential", "is_archived",
    )
    list_filter = ("status", "is_confidential", "is_archived", "lead_lawyer")
    search_fields = ("number", "notes")
    ordering = ("-opened_on", "-created_at")
    readonly_fields = ("number", "created_at", "updated_at", "created_by")
    filter_horizontal = ("clients",)
    fieldsets = (
        (None, {"fields": ("number", "opened_on", "status", "is_confidential")}),
        ("الأطراف", {"fields": ("clients", "lead_lawyer", "assistant")}),
        ("ملاحظات", {"fields": ("notes",)}),
        ("حالة السجل", {"fields": ("is_archived", "created_at", "updated_at", "created_by")}),
    )


@admin.register(LegalCase)
class LegalCaseAdmin(admin.ModelAdmin):
    list_display = (
        "case_number", "subject", "case_file", "court",
        "case_type", "stage", "first_hearing_date",
    )
    list_filter = ("court", "case_type", "stage")
    search_fields = ("case_number", "subject", "notes")


@admin.register(CaseParty)
class CasePartyAdmin(admin.ModelAdmin):
    list_display = ("legal_case", "name", "side", "capacity", "is_detained", "linked_client")
    list_filter = ("side", "capacity", "is_detained")
    search_fields = ("name", "notes")


@admin.register(CaseEvent)
class CaseEventAdmin(ViewOnlyAdmin):
    """أحداث القضية تُضاف ولا تُعدَّل ولا تُحذف: اللوحة تعرضها للقراءة فقط."""

    list_display = ("legal_case", "kind", "event_date", "reason", "recorded_by", "created_at")
    list_filter = ("kind", "event_date")
    search_fields = ("reason", "details")


@admin.register(Judgment)
class JudgmentAdmin(PrivateStorageFilesMixin, admin.ModelAdmin):
    list_display = (
        "legal_case", "index_number", "judgment_date",
        "is_delivered", "executory_copy_delivered",
    )
    list_filter = ("judgment_date", "is_delivered", "executory_copy_delivered")
    search_fields = ("index_number", "ruling_text", "notes")
