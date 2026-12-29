from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.models import SequenceCounter

from .models import Expense, FeeAgreement, Payment, PaymentReversal, Receipt

CENT = Decimal("0.01")


def money(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def _receipt_number(today):
    from apps.lawyers.models import OfficeSettings

    prefix = OfficeSettings.load().receipt_prefix
    return f"{prefix}-{today.year}-{SequenceCounter.next_value('receipt', today.year):04d}"


@transaction.atomic
def register_payment(agreement, amount, paid_on, method, user, reference="", notes="",
                     allow_overpay=False, overpay_reason=""):
    """يسجل دفعة ووصلها المتسلسل في معاملة واحدة، مع قفل اتفاق الأتعاب لمنع سباق الدفعات."""
    agreement = FeeAgreement.objects.select_for_update().get(pk=agreement.pk)
    amount = money(amount)
    today = timezone.localdate()
    if amount <= 0:
        raise ValidationError("مبلغ الدفعة يجب أن يكون أكبر من صفر.")
    if paid_on > today:
        raise ValidationError("لا يمكن تسجيل دفعة بتاريخ مستقبلي.")
    remaining = agreement.remaining()
    over = amount > remaining
    if over:
        if not allow_overpay:
            raise ValidationError(f"المبلغ يتجاوز المتبقي ({remaining}). يلزم إذن المدير مع ذكر السبب.")
        if not overpay_reason.strip():
            raise ValidationError("سبب تجاوز المتبقي مطلوب.")
    payment = Payment.objects.create(
        agreement=agreement, amount=amount, paid_on=paid_on, method=method, reference=reference, notes=notes,
        is_overpayment=over, overpayment_reason=overpay_reason.strip() if over else "", recorded_by=user,
    )
    Receipt.objects.create(payment=payment, number=_receipt_number(today), issued_on=today)
    return payment


@transaction.atomic
def reverse_payment(payment, reason, user):
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if hasattr(payment, "reversal"):
        raise ValidationError("هذه الدفعة ملغاة من قبل.")
    if not reason.strip():
        raise ValidationError("سبب الإلغاء مطلوب.")
    return PaymentReversal.objects.create(payment=payment, reason=reason.strip(), reversed_by=user)


@transaction.atomic
def update_agreement_amount_check(agreement, new_amount):
    """لا يُخفَّض المبلغ المتفق عليه تحت ما حُصِّل فعلاً."""
    agreement = FeeAgreement.objects.select_for_update().get(pk=agreement.pk)
    paid = agreement.paid_total()
    if money(new_amount) < paid:
        raise ValidationError(f"لا يمكن تخفيض المبلغ المتفق عليه إلى أقل من المحصّل ({paid}).")


@transaction.atomic
def void_expense(expense, reason, user):
    expense = Expense.objects.select_for_update().get(pk=expense.pk)
    if expense.is_voided:
        raise ValidationError("هذا المصروف ملغى من قبل.")
    if not reason.strip():
        raise ValidationError("سبب الإلغاء مطلوب.")
    expense.voided_at, expense.voided_by, expense.void_reason = timezone.now(), user, reason.strip()
    expense.save(update_fields=["voided_at", "voided_by", "void_reason", "updated_at"])
    return expense
