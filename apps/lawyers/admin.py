from django.contrib import admin

from apps.core.admin import PrivateStorageFilesMixin, SingletonAdmin

from .models import LawyerProfile, OfficeSettings


@admin.register(OfficeSettings)
class OfficeSettingsAdmin(PrivateStorageFilesMixin, SingletonAdmin):
    readonly_fields = ("updated_at",)
    list_display = (
        "name", "subtitle", "phone_1", "email",
        "client_prefix", "file_prefix", "receipt_prefix", "updated_at",
    )
    fieldsets = (
        (None, {"fields": ("name", "subtitle", "address", "phone_1", "phone_2", "email")}),
        ("التقارير والطباعة", {"fields": ("tax_id", "logo", "footer_text")}),
        ("بادئات الترقيم", {"fields": ("client_prefix", "file_prefix", "receipt_prefix")}),
        ("عتبات التنبيه", {"fields": ("hearing_alert_days", "document_hold_days", "stale_case_days")}),
        ("النظام", {"fields": ("updated_at",)}),
    )


@admin.register(LawyerProfile)
class LawyerProfileAdmin(PrivateStorageFilesMixin, SingletonAdmin):
    readonly_fields = ("updated_at",)
    list_display = ("full_name", "national_number", "jurisdiction", "bar_council", "updated_at")
    fieldsets = (
        (None, {"fields": ("full_name", "national_number", "jurisdiction", "bar_council")}),
        ("الاتصال", {"fields": ("address", "phone_1", "extra_phones", "email")}),
        ("الصورة والمعلومات", {"fields": ("photo", "extra_info")}),
        ("النظام", {"fields": ("updated_at",)}),
    )
