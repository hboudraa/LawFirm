from decimal import Decimal

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from apps.cases.selectors import visible_case_files

from .models import Expense, FeeAgreement, Payment

ZERO = Decimal("0.00")


def visible_agreements(user, include_archived=False, totals=True):
    if not user.has_app_perm("finance.view"):
        return FeeAgreement.objects.none()
    qs = FeeAgreement.objects.filter(case_file__in=visible_case_files(user, include_archived=True))
    if not include_archived:
        qs = qs.filter(is_archived=False)
    qs = qs.select_related("case_file", "client")
    return qs.with_totals() if totals else qs


def visible_payments(user):
    return Payment.objects.filter(agreement__in=visible_agreements(user, include_archived=True, totals=False).values("pk"))


def visible_expenses(user):
    if not user.has_app_perm("expenses.view"):
        return Expense.objects.none()
    files = visible_case_files(user, include_archived=True)
    cond = Q(case_file__in=files)
    if not user.scope_assigned_only:
        cond |= Q(case_file__isnull=True)
    return Expense.objects.filter(cond)


def summary(user, date_from=None, date_to=None, today=None):
    """أرقام التقرير المالي. «المحصّل» دفعات فعلية غير ملغاة فقط؛ الأتعاب المتفق عليها ليست إيراداً."""
    today = today or timezone.localdate()
    agreements = visible_agreements(user)
    payments = visible_payments(user).filter(reversal__isnull=True)
    expenses = visible_expenses(user).filter(voided_at__isnull=True)
    ag_period = visible_agreements(user, totals=False)
    if date_from:
        ag_period, payments, expenses = (ag_period.filter(agreed_on__gte=date_from),
                                         payments.filter(paid_on__gte=date_from), expenses.filter(expense_date__gte=date_from))
    if date_to:
        ag_period, payments, expenses = (ag_period.filter(agreed_on__lte=date_to),
                                         payments.filter(paid_on__lte=date_to), expenses.filter(expense_date__lte=date_to))
    agreed = ag_period.aggregate(s=Sum("agreed_amount", default=ZERO))["s"]
    collected = payments.aggregate(s=Sum("amount", default=ZERO))["s"]
    spent = expenses.aggregate(s=Sum("amount", default=ZERO))["s"]
    debts = list(agreements.filter(remaining_total__gt=0).order_by("-remaining_total"))
    return {
        "agreed": agreed,
        "collected": collected,
        "expenses": spent,
        "net": collected - spent,
        "remaining_all": sum((d.remaining_total for d in debts), ZERO),
        "debts": debts[:20],
        "late": sorted((d for d in debts if d.due_on and d.due_on < today), key=lambda d: d.due_on)[:20],
        "by_month": _by_month(payments, expenses),
        "by_client": list(payments.values("agreement__client__id", "agreement__client__first_name",
                                          "agreement__client__last_name", "agreement__client__org_name")
                          .annotate(total=Sum("amount")).order_by("-total")[:20]),
        "by_file": list(payments.values("agreement__case_file__number").annotate(total=Sum("amount")).order_by("-total")[:20]),
    }


def _by_month(payments, expenses):
    rows = {}
    for r in payments.annotate(m=TruncMonth("paid_on")).values("m").annotate(t=Sum("amount")):
        rows.setdefault(r["m"], {"collected": ZERO, "expenses": ZERO})["collected"] = r["t"]
    for r in expenses.annotate(m=TruncMonth("expense_date")).values("m").annotate(t=Sum("amount")):
        rows.setdefault(r["m"], {"collected": ZERO, "expenses": ZERO})["expenses"] = r["t"]
    return [{"month": m, **v, "net": v["collected"] - v["expenses"]} for m, v in sorted(rows.items())]
