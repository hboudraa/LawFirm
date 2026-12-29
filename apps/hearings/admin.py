from django.contrib import admin

from .models import Hearing, HearingType


@admin.register(HearingType)
class HearingTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(Hearing)
class HearingAdmin(admin.ModelAdmin):
    list_display = (
        "hearing_date", "hearing_time", "legal_case", "court",
        "lawyer", "is_postponed", "is_archived",
    )
    list_filter = ("hearing_date", "is_postponed", "court", "hearing_type", "is_archived")
    search_fields = ("room", "outcome", "postponement_reason", "notes")
    date_hierarchy = "hearing_date"
