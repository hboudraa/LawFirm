import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum

from apps.audit.models import AppendOnlyQuerySet
from apps.core.models import BaseModel, LookupBase

MONEY = {"max_digits": 14, "decimal_places": 2}
ZERO = Decimal("0.00")


class PaymentMethod(LookupBase):
    class Meta(LookupBase.Meta):
        verbose_name = "طريقة دفع"
        verbose_name_plural = "طرق الدفع"


class ExpenseCategory(LookupBase):
    class Meta(LookupBase.Meta):
        verbose_name = "نوع مصروف"
        verbose_name_plural = "أنواع المصاريف"


class FinanceImmutableError(Exception):
    pass


class AgreementQuerySet(models.QuerySet):
    def with_totals(self):
        paid = Sum("payments__amount", filter=Q(payments__reversal__isnull=True), default=ZERO)
        return self.annotate(paid_total=paid).annotate(
            remaining_total=models.F("agreed_amount") - models.F("paid_total")
        )


class FeeAgreement(BaseModel):
    """اتفاق أتعاب لكل ملف (وموكل). لا يُخزَّن فيه المدفوع ولا المتبقي: يُحسبان من الدفعات."""

    case_file = models.ForeignKey("cases.CaseFile", verbose_name="الملف", on_delete=models.PROTECT, related_name="fee_agreements")
    client = models.ForeignKey("clients.Client", verbose_name="الموكل", on_delete=models.PROTECT, related_name="fee_agreements")
    agreed_amount = models.DecimalField("المبلغ المتفق عليه", validators=[MinValueValidator(ZERO)], **MONEY)
    agreed_on = models.DateField("تاريخ الاتفاق")
    mandate_date = models.DateField("تاريخ التوكيل", null=True, blank=True)
    due_on = models.DateField("تاريخ الاستحقاق", null=True, blank=True)
    payment_method = models.ForeignKey(PaymentMethod, verbose_name="طريقة الدفع المتفق عليها", null=True, blank=True,
                                       on_delete=models.PROTECT, related_name="+")
    notes = models.TextField("ملاحظات", blank=True)

    objects = AgreementQuerySet.as_manager()

    class Meta:
        verbose_name = "اتفاق أتعاب"
        verbose_name_plural = "اتفاقات الأتعاب"
        ordering = ["-agreed_on", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["case_file", "client"], name="uniq_fee_agreement_file_client"),
            models.CheckConstraint(condition=models.Q(agreed_amount__gte=0), name="fee_agreed_amount_gte_0"),
        ]

    def __str__(self):
        return f"{self.case_file.number} — {self.client.display_name}"

    def paid_total(self):
        return self.payments.filter(reversal__isnull=True).aggregate(s=Sum("amount", default=ZERO))["s"]

    def remaining(self):
        return self.agreed_amount - self.paid_total()


class Payment(models.Model):
    """دفعة: لا تُعدَّل ولا تُحذف. الإلغاء يتم بسجل عكس موثق (PaymentReversal)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agreement = models.ForeignKey(FeeAgreement, verbose_name="اتفاق الأتعاب", on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField("المبلغ", validators=[MinValueValidator(Decimal("0.01"))], **MONEY)
    paid_on = models.DateField("تاريخ الدفع", db_index=True)
    method = models.ForeignKey(PaymentMethod, verbose_name="طريقة الدفع", on_delete=models.PROTECT, related_name="payments")
    reference = models.CharField("مرجع العملية", max_length=100, blank=True)
    notes = models.CharField("ملاحظات", max_length=255, blank=True)
    is_overpayment = models.BooleanField("تجاوز المتبقي بإذن", default=False)
    overpayment_reason = models.CharField("سبب التجاوز", max_length=255, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="سجّلها", null=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField("تاريخ التسجيل", auto_now_add=True)

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        verbose_name = "دفعة"
        verbose_name_plural = "الدفعات"
        ordering = ["-paid_on", "-created_at"]
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="payment_amount_gt_0")]

    def __str__(self):
        return f"{self.amount} — {self.paid_on}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise FinanceImmutableError("الدفعات لا تُعدَّل: استعمل العكس الموثق.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise FinanceImmutableError("الدفعات لا تُحذف: استعمل العكس الموثق.")

    @property
    def is_reversed(self):
        return hasattr(self, "reversal")


class PaymentReversal(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payment = models.OneToOneField(Payment, verbose_name="الدفعة", on_delete=models.PROTECT, related_name="reversal")
    reason = models.CharField("سبب الإلغاء", max_length=255)
    reversed_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="ألغاها", null=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField("تاريخ الإلغاء", auto_now_add=True)

    objects = AppendOnlyQuerySet.as_manager()

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise FinanceImmutableError("سجل العكس لا يُعدَّل.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise FinanceImmutableError("سجل العكس لا يُحذف.")


class Receipt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField("رقم الوصل", max_length=30, unique=True, editable=False)
    payment = models.OneToOneField(Payment, on_delete=models.PROTECT, related_name="receipt")
    issued_on = models.DateField("تاريخ الإصدار")
    printed_count = models.PositiveIntegerField("عدد مرات الطباعة", default=0)

    class Meta:
        verbose_name = "وصل"
        verbose_name_plural = "الوصولات"
        ordering = ["-number"]

    def __str__(self):
        return self.number


class Expense(BaseModel):
    category = models.ForeignKey(ExpenseCategory, verbose_name="النوع", on_delete=models.PROTECT, related_name="expenses")
    amount = models.DecimalField("المبلغ", validators=[MinValueValidator(Decimal("0.01"))], **MONEY)
    expense_date = models.DateField("التاريخ", db_index=True)
    description = models.CharField("البيان", max_length=255)
    case_file = models.ForeignKey("cases.CaseFile", verbose_name="الملف (اختياري)", null=True, blank=True,
                                  on_delete=models.PROTECT, related_name="expenses")
    method = models.ForeignKey(PaymentMethod, verbose_name="طريقة الدفع", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    reference = models.CharField("المرجع", max_length=100, blank=True)
    notes = models.TextField("ملاحظات", blank=True)
    voided_at = models.DateTimeField("أُلغي في", null=True, blank=True, editable=False)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, editable=False, on_delete=models.PROTECT, related_name="+")
    void_reason = models.CharField("سبب الإلغاء", max_length=255, blank=True, editable=False)

    class Meta:
        verbose_name = "مصروف"
        verbose_name_plural = "المصاريف"
        ordering = ["-expense_date", "-created_at"]
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="expense_amount_gt_0")]

    def __str__(self):
        return f"{self.description} — {self.amount}"

    @property
    def is_voided(self):
        return self.voided_at is not None
