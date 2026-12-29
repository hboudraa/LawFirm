"""بيانات الرسوم البيانية للوحة التحكم: حقيقية من قاعدة البيانات ومحصورة بصلاحيات المستخدم."""
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

ZERO = Decimal("0")


def _months(n=12):
    today = timezone.localdate()
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return list(reversed(out))


def _series(rows, months, key="m", value="n"):
    got = {(r[key].year, r[key].month): float(r[value] or 0) for r in rows if r[key]}
    return [got.get(ym, 0) for ym in months]


def dashboard_charts(user, months=12):
    months_list = _months(months)
    first = months_list[0]
    from datetime import date

    since = date(first[0], first[1], 1)
    labels = [f"{y}/{m:02d}" for y, m in months_list]
    data = {"labels": labels}

    if user.has_app_perm("cases.view"):
        from apps.cases.selectors import visible_legal_cases

        cases = visible_legal_cases(user)
        rows = cases.filter(created_at__date__gte=since).annotate(m=TruncMonth("created_at")).values("m").annotate(n=Count("id"))
        data["cases_monthly"] = _series(rows, months_list)
        by_type = cases.values("case_type__name").annotate(n=Count("id")).order_by("-n")
        data["cases_by_type"] = {"labels": [r["case_type__name"] for r in by_type], "values": [r["n"] for r in by_type]}
        by_stage = cases.values("stage__name").annotate(n=Count("id")).order_by("-n")
        data["cases_by_stage"] = {"labels": [r["stage__name"] for r in by_stage], "values": [r["n"] for r in by_stage]}

    if user.has_app_perm("finance.view"):
        from apps.finance.selectors import visible_agreements, visible_payments

        pays = visible_payments(user).filter(reversal__isnull=True)
        rows = pays.filter(paid_on__gte=since).annotate(m=TruncMonth("paid_on")).values("m").annotate(n=Sum("amount"))
        data["income_monthly"] = _series(rows, months_list)
        ags = list(visible_agreements(user))
        paid = sum((a.paid_total for a in ags), ZERO)
        remaining = sum((a.remaining_total for a in ags if a.remaining_total > 0), ZERO)
        data["paid_vs_remaining"] = {"paid": float(paid), "remaining": float(remaining)}

    if user.has_app_perm("expenses.view"):
        from apps.finance.selectors import visible_expenses

        rows = (visible_expenses(user).filter(voided_at__isnull=True, expense_date__gte=since)
                .annotate(m=TruncMonth("expense_date")).values("m").annotate(n=Sum("amount")))
        data["expenses_monthly"] = _series(rows, months_list)
    return data
