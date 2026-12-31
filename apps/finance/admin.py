from django.contrib import admin

from apps.core.admin import ViewOnlyAdmin

from .models import (
    Expense, ExpenseCategory, FeeAgreement, Payment, PaymentMethod, PaymentReversal, Receipt,
)


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(FeeAgreement)
class FeeAgreementAdmin(admin.ModelAdmin):
    list_display = (
        "case_file", "client", "agreed_amount", "paid_total", "remaining",
        "agreed_on", "due_on", "payment_method", "is_archived",
    )
    list_filter = ("agreed_on", "payment_method", "is_archived")
    search_fields = ("notes",)
    readonly_fields = ("created_at", "updated_at", "created_by")
    fieldsets = (
        (None, {"fields": ("case_file", "client", "agreed_amount", "agreed_on")}),
        ("السداد", {"fields": ("mandate_date", "due_on", "payment_method")}),
        ("ملاحظات", {"fields": ("notes",)}),
        ("حالة السجل", {"fields": ("is_archived", "created_at", "updated_at", "created_by")}),
    )


@admin.register(Payment)
class PaymentAdmin(ViewOnlyAdmin):
    """الدفعات لا تُعدَّل ولا تُحذف (الإلغاء عبر سجل عكس موثق من التطبيق): اللوحة للقراءة فقط."""

    list_display = (
        "agreement", "amount", "paid_on", "method",
        "reference", "is_overpayment", "recorded_by", "created_at",
    )
    list_filter = ("paid_on", "method", "is_overpayment")
    search_fields = ("reference", "notes")


@admin.register(PaymentReversal)
class PaymentReversalAdmin(ViewOnlyAdmin):
    """سجلات العكس لا تُعدَّل ولا تُحذف: اللوحة للقراءة فقط."""

    list_display = ("payment", "reason", "reversed_by", "created_at")
    list_filter = ("created_at",)
    search_fields = ("reason",)


@admin.register(Receipt)
class ReceiptAdmin(ViewOnlyAdmin):
    """الوصلات لا تُعدَّل ولا تُحذف من اللوحة (تُصدر من التطبيق فقط) حفاظاً على سلامة الطباعة والتدقيق."""

    list_display = ("number", "payment", "issued_on", "printed_count")
    list_filter = ("issued_on",)
    search_fields = ("number",)


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = (
        "description", "amount", "expense_date", "category",
        "case_file", "method", "is_voided", "is_archived",
    )
    list_filter = ("expense_date", "category", "method", "is_archived")
    search_fields = ("description", "reference", "notes")

    def has_delete_permission(self, request, obj=None):
        # المصاريف تُصحَّح بالإلغاء الموثق من التطبيق، ولا تُحذف من اللوحة.
        return False
