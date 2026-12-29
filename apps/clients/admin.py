from django.contrib import admin

from .models import Client


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = (
        "number", "display_name", "client_type", "wilaya_name",
        "mobile_1", "is_archived", "created_at",
    )
    list_filter = ("client_type", "wilaya", "is_archived")
    search_fields = (
        "number", "first_name", "last_name", "org_name",
        "mobile_1", "mobile_2", "mobile_3", "phone_landline",
        "email", "id_doc_number", "commercial_register", "tax_id",
    )
    ordering = ("-created_at",)
    readonly_fields = ("number", "created_at", "updated_at", "created_by")
    fieldsets = (
        (None, {"fields": ("number", "client_type", "first_name", "last_name", "org_name")}),
        ("بيانات الشخصية", {"fields": ("birth_date", "birth_place", "father_name", "mother_name")}),
        ("وثيقة الهوية", {"fields": ("id_doc_type", "id_doc_number", "id_doc_issued_on")}),
        ("العنوان", {"fields": ("wilaya", "daira", "commune", "address")}),
        ("الاتصال", {"fields": ("phone_landline", "mobile_1", "mobile_2", "mobile_3", "email")}),
        ("بيانات المؤسسة", {"fields": ("legal_form", "commercial_register", "tax_id", "head_office", "legal_representative")}),
        ("ملاحظات", {"fields": ("notes",)}),
        ("حالة السجل", {"fields": ("is_archived", "created_at", "updated_at", "created_by")}),
    )
