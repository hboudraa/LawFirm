"""بناة المستندات. كل builder يرجع Report ويحصر البيانات بما يراه المستخدم (404 لما لا يراه)."""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .data import Report, Section, fmt

ZERO = Decimal("0.00")


def _date(params, key):
    from datetime import datetime

    raw = (params.get(key) or "").strip()
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date() if raw else None
    except ValueError:
        return None


def _period(params, default_days=30, forward_days=0):
    today = timezone.localdate()
    start = _date(params, "date_from") or (today - timedelta(days=default_days))
    end = _date(params, "date_to") or (today + timedelta(days=forward_days))
    if end < start:
        start, end = end, start
    return start, end


def _period_meta(start, end):
    return ("الفترة", f"من {start:%d/%m/%Y} إلى {end:%d/%m/%Y}")


# ---------------- بطاقة الموكل ----------------
def client_card(user, params, obj):
    from apps.clients.selectors import visible_clients

    c = get_object_or_404(visible_clients(user, include_archived=True), pk=obj)
    kv = [("رقم الموكل", c.number), ("النوع", c.get_client_type_display())]
    if c.is_organization:
        kv += [("اسم المؤسسة", c.org_name), ("الشكل القانوني", c.legal_form), ("السجل التجاري", c.commercial_register),
               ("الرقم الجبائي", c.tax_id), ("المقر الاجتماعي", c.head_office), ("الممثل القانوني", c.legal_representative)]
    else:
        kv += [("الاسم واللقب", c.display_name), ("تاريخ الميلاد", c.birth_date), ("مكان الميلاد", c.birth_place),
               ("اسم الأب ولقبه", c.father_name), ("اسم الأم", c.mother_name),
               ("وثيقة الهوية", f"{c.get_id_doc_type_display()} {c.id_doc_number}".strip()),
               ("تاريخ الإصدار", c.id_doc_issued_on)]
    kv += [("الدائرة", c.daira), ("البلدية", c.commune), ("الولاية", c.wilaya), ("العنوان", c.address),
           ("الهاتف الثابت", c.phone_landline), ("الهاتف المحمول", " — ".join(p for p in (c.mobile_1, c.mobile_2, c.mobile_3) if p)),
           ("البريد الإلكتروني", c.email), ("ملاحظات", c.notes)]
    rep = Report("client-card", "بطاقة معلومات الموكل", c.display_name, [("رقم الموكل", c.number)])
    rep.sections.append(Section("بيانات الموكل", kv=kv))
    from apps.cases.selectors import visible_case_files

    files = visible_case_files(user, include_archived=True).filter(clients=c)
    if user.has_app_perm("cases.view"):
        rep.sections.append(Section("الملفات", headers=["رقم الملف", "تاريخ الفتح", "الحالة", "المحامي المسؤول"],
                                    rows=[[f.number, f.opened_on, f.get_status_display(), f.lead_lawyer or "—"] for f in files],
                                    empty_text="لا ملفات."))
    if user.has_app_perm("finance.view"):
        from apps.finance.selectors import visible_agreements

        ags = list(visible_agreements(user).filter(client=c))
        rep.sections.append(Section(
            "الأتعاب", headers=["الملف", "المتفق عليه", "المحصّل", "المتبقي"],
            rows=[[a.case_file.number, a.agreed_amount, a.paid_total, a.remaining_total] for a in ags],
            totals=[("المتبقي الإجمالي", sum((a.remaining_total for a in ags), ZERO))] if ags else [], empty_text="لا اتفاقات أتعاب."))
    if user.has_app_perm("documents.view"):
        from apps.documents.selectors import visible_documents

        rep.sections.append(Section("الوثائق", headers=["الوثيقة", "الملف", "الطبيعة", "الحالة"],
                                    rows=[[d.name, d.case_file.number, d.get_nature_display(), d.get_status_display()]
                                          for d in visible_documents(user).filter(client=c).select_related("case_file")],
                                    empty_text="لا وثائق."))
    return rep


# ---------------- بطاقة الملف القضائي ----------------
def case_file_card(user, params, obj):
    from apps.cases.selectors import visible_case_files

    f = get_object_or_404(visible_case_files(user, include_archived=True).prefetch_related("clients"), pk=obj)
    rep = Report("case-file-card", "بطاقة الملف القضائي", f.number, [("رقم الملف", f.number)])
    rep.sections.append(Section("معلومات الملف", kv=[
        ("رقم الملف", f.number), ("تاريخ الفتح", f.opened_on), ("الحالة", f.get_status_display()),
        ("الموكلون", "، ".join(c.display_name for c in f.clients.all())), ("المحامي المسؤول", f.lead_lawyer or "—"),
        ("المساعد المسؤول", f.assistant or "—"), ("سري", f.is_confidential), ("ملاحظات", f.notes)]))
    cases = f.legal_cases.filter(is_archived=False).select_related("court", "case_type", "stage").prefetch_related("parties__linked_client")
    can_h = user.has_app_perm("hearings.view")
    headers = ["رقم القضية", "الجهة القضائية", "النوع", "المرحلة", "الموضوع", "أول جلسة"] + (["الجلسة المقبلة"] if can_h else [])
    rows = []
    for c in cases:
        row = [c.case_number or "—", c.court, c.case_type, c.stage, c.subject, c.first_hearing_date]
        if can_h:
            from apps.hearings.selectors import hearing_summary

            nxt = hearing_summary(c)["next_hearing"]
            row.append(f"{nxt.hearing_date:%d/%m/%Y} ({nxt.days_remaining} يوم)" if nxt else "—")
        rows.append(row)
    rep.sections.append(Section("القضايا", headers=headers, rows=rows, empty_text="لا قضايا."))
    prow = [[c.case_number or "—", p.name, p.get_side_display(), p.get_capacity_display(), p.is_detained, p.mandate_date]
            for c in cases for p in c.parties.all() if not p.is_archived]
    rep.sections.append(Section("الأطراف", headers=["القضية", "الاسم", "الطبيعة", "الصفة", "موقوف", "تاريخ التوكيل"],
                                rows=prow, empty_text="لا أطراف."))
    if user.has_app_perm("documents.view"):
        rep.sections.append(Section("الوثائق", headers=["الوثيقة", "الموكل", "الطبيعة", "الحالة"],
                                    rows=[[d.name, d.client.display_name, d.get_nature_display(), d.get_status_display()]
                                          for d in f.documents.filter(is_archived=False).select_related("client")],
                                    empty_text="لا وثائق."))
    if user.has_app_perm("finance.view"):
        from apps.finance.selectors import visible_agreements

        rep.sections.append(Section("الأتعاب", headers=["الموكل", "المتفق عليه", "المحصّل", "المتبقي"],
                                    rows=[[a.client.display_name, a.agreed_amount, a.paid_total, a.remaining_total]
                                          for a in visible_agreements(user).filter(case_file=f)], empty_text="لا اتفاقات."))
    return rep


# ---------------- كشف القضايا ----------------
def cases_list(user, params, obj=None):
    from apps.cases.models import LegalCase
    from apps.cases.selectors import visible_legal_cases

    qs = visible_legal_cases(user).select_related("case_file__lead_lawyer", "court", "case_type", "stage").prefetch_related("case_file__clients")
    start, end = _date(params, "date_from"), _date(params, "date_to")
    if start:
        qs = qs.filter(case_file__opened_on__gte=start)
    if end:
        qs = qs.filter(case_file__opened_on__lte=end)
    for key, field_name in (("status", "case_file__status"), ("case_type", "case_type_id"), ("stage", "stage_id"), ("court", "court_id")):
        if params.get(key):
            qs = qs.filter(**{field_name: params[key]})
    meta = [("عدد القضايا", qs.count())]
    if start or end:
        meta.append(("تاريخ فتح الملف", (f"من {start:%d/%m/%Y} " if start else "") + (f"إلى {end:%d/%m/%Y}" if end else "")))
    rep = Report("cases-list", "كشف القضايا", "", meta, landscape=True)
    rep.sections.append(Section("القضايا", headers=["الملف", "الموكلون", "رقم القضية", "الجهة", "النوع", "المرحلة", "الموضوع", "المحامي"],
                                rows=[[c.case_file.number, "، ".join(x.display_name for x in c.case_file.clients.all()),
                                       c.case_number or "—", c.court, c.case_type, c.stage, c.subject,
                                       c.case_file.lead_lawyer or "—"] for c in qs.order_by("case_file__number")[:5000]]))
    return rep


# ---------------- تقرير الجلسات ----------------
def hearings_report(user, params, obj=None):
    from apps.hearings.selectors import visible_hearings

    start, end = _period(params, 30, forward_days=30)  # الجلسات: الشهر الماضي والشهر القادم
    qs = visible_hearings(user).filter(hearing_date__gte=start, hearing_date__lte=end).select_related(
        "legal_case__case_file", "court", "lawyer", "hearing_type")
    if params.get("lawyer"):
        qs = qs.filter(lawyer_id=params["lawyer"])
    rep = Report("hearings-report", "تقرير الجلسات", "", [_period_meta(start, end), ("عدد الجلسات", qs.count())], landscape=True)
    rep.sections.append(Section("الجلسات", headers=["التاريخ", "الساعة", "الملف", "رقم القضية", "الجهة", "النوع", "المحامي", "النتيجة", "تأجيل إلى"],
                                rows=[[h.hearing_date, h.hearing_time.strftime("%H:%M") if h.hearing_time else "—", h.legal_case.case_file.number,
                                       h.legal_case.case_number or "—", h.court, h.hearing_type or "—", h.lawyer or "—",
                                       (h.outcome or ("مؤجلة" if h.is_postponed else "بلا نتيجة"))[:80],
                                       h.next_hearing_date if h.is_postponed else "—"] for h in qs.order_by("hearing_date", "hearing_time")[:5000]]))
    return rep


# ---------------- تقرير تتبع القضية ----------------
def case_tracking(user, params, obj):
    from apps.cases.selectors import visible_legal_cases

    c = get_object_or_404(visible_legal_cases(user, include_archived=True).select_related("case_file", "court", "case_type", "stage"), pk=obj)
    rep = Report("case-tracking", "تقرير تتبع القضية", f"{c.case_number or 'بدون رقم'} — {c.subject}", [("الملف", c.case_file.number)])
    rep.sections.append(Section("معلومات القضية", kv=[("رقم الملف", c.case_file.number), ("رقم القضية", c.case_number),
                                                     ("الجهة القضائية", c.court), ("النوع", c.case_type), ("المرحلة", c.stage),
                                                     ("الموضوع", c.subject), ("تاريخ أول جلسة", c.first_hearing_date)]))
    rep.sections.append(Section("الأطراف", headers=["الاسم", "الطبيعة", "الصفة", "موقوف"],
                                rows=[[p.name, p.get_side_display(), p.get_capacity_display(), p.is_detained]
                                      for p in c.parties.filter(is_archived=False)]))
    if user.has_app_perm("hearings.view"):
        rep.sections.append(Section("الجلسات", headers=["التاريخ", "النوع", "النتيجة", "تأجيل إلى"],
                                    rows=[[h.hearing_date, h.hearing_type or "—", h.outcome or ("مؤجلة" if h.is_postponed else "—"),
                                           h.next_hearing_date if h.is_postponed else "—"]
                                          for h in c.hearings.filter(is_archived=False).order_by("hearing_date")]))
    rep.sections.append(Section("الأحكام والقرارات", headers=["التاريخ", "رقم الفهرس", "تسليم الحكم", "النسخة التنفيذية", "المنطوق"],
                                rows=[[j.judgment_date, j.index_number or "—", j.is_delivered, j.executory_copy_delivered, j.ruling_text[:200] or "—"]
                                      for j in c.judgments.filter(is_archived=False)]))
    rep.sections.append(Section("السجل الزمني", headers=["التاريخ", "الإجراء", "السبب", "التفاصيل", "سجّله"],
                                rows=[[e.event_date, e.get_kind_display(), e.reason or "—", e.details or "—", e.recorded_by or "—"]
                                      for e in c.events.select_related("recorded_by").order_by("event_date", "created_at")]))
    return rep


# ---------------- كشف حساب الموكل ----------------
def client_statement(user, params, obj):
    from apps.clients.selectors import visible_clients
    from apps.finance.selectors import visible_agreements

    c = get_object_or_404(visible_clients(user, include_archived=True), pk=obj)
    ags = list(visible_agreements(user, include_archived=True).filter(client=c).order_by("agreed_on"))
    rep = Report("client-statement", "كشف حساب الموكل", c.display_name,
                 [("رقم الموكل", c.number), ("تاريخ الكشف", timezone.localdate())])
    t_agreed = sum((a.agreed_amount for a in ags), ZERO)
    t_paid = sum((a.paid_total for a in ags), ZERO)
    rep.sections.append(Section("الملخص", kv=[("المتفق عليه (د.ج)", t_agreed), ("المحصّل فعلاً (د.ج)", t_paid),
                                              ("المتبقي (د.ج)", t_agreed - t_paid)]))
    for a in ags:
        pays = a.payments.select_related("method", "receipt", "reversal").order_by("paid_on", "created_at")
        rep.sections.append(Section(
            f"الملف {a.case_file.number} — المتفق عليه {fmt(a.agreed_amount)} د.ج",
            headers=["الوصل", "التاريخ", "المبلغ (د.ج)", "الطريقة", "الحالة"],
            rows=[[p.receipt.number, p.paid_on, p.amount, p.method, f"ملغاة: {p.reversal.reason}" if hasattr(p, "reversal") else "صحيحة"] for p in pays],
            totals=[("المحصّل", a.paid_total), ("المتبقي", a.remaining_total)], empty_text="لا دفعات."))
    return rep


# ---------------- تقرير المداخيل والمصاريف ----------------
def income_expense(user, params, obj=None):
    from apps.finance.selectors import summary, visible_expenses, visible_payments

    start, end = _period(params, 30)
    s = summary(user, start, end)
    rep = Report("income-expense", "تقرير المداخيل والمصاريف", "", [_period_meta(start, end)], landscape=True)
    rep.sections.append(Section("الملخص (د.ج)", kv=[("الأتعاب المتفق عليها (اتفاقات الفترة)", s["agreed"]), ("المحصّل في الفترة", s["collected"]),
                                                    ("المصاريف في الفترة", s["expenses"]), ("صافي الفترة", s["net"]),
                                                    ("إجمالي المتبقي حالياً", s["remaining_all"])]))
    rep.sections.append(Section("حسب الشهر", headers=["الشهر", "المحصّل", "المصاريف", "الصافي"],
                                rows=[[f"{r['month']:%Y/%m}", r["collected"], r["expenses"], r["net"]] for r in s["by_month"]]))
    pays = (visible_payments(user).filter(reversal__isnull=True, paid_on__gte=start, paid_on__lte=end)
            .select_related("agreement__client", "agreement__case_file", "method", "receipt").order_by("paid_on"))
    rep.sections.append(Section("المداخيل (دفعات الأتعاب)", headers=["التاريخ", "الوصل", "الموكل", "الملف", "الطريقة", "المبلغ"],
                                rows=[[p.paid_on, p.receipt.number, p.agreement.client.display_name, p.agreement.case_file.number, p.method, p.amount] for p in pays],
                                totals=[("المجموع", s["collected"])]))
    exps = (visible_expenses(user).filter(voided_at__isnull=True, expense_date__gte=start, expense_date__lte=end)
            .select_related("category", "case_file").order_by("expense_date"))
    rep.sections.append(Section("المصاريف", headers=["التاريخ", "النوع", "البيان", "الملف", "المبلغ"],
                                rows=[[e.expense_date, e.category, e.description, e.case_file.number if e.case_file else "المكتب", e.amount] for e in exps],
                                totals=[("المجموع", s["expenses"])]))
    return rep


# ---------------- تقرير نشاط المكتب ----------------
def activity_report(user, params, obj=None):
    start, end = _period(params, 30)
    rep = Report("activity-report", "تقرير نشاط المكتب", "", [_period_meta(start, end)])
    kv = []
    if user.has_app_perm("clients.view"):
        from apps.clients.selectors import visible_clients

        kv.append(("موكلون جدد", visible_clients(user).filter(created_at__date__gte=start, created_at__date__lte=end).count()))
    if user.has_app_perm("cases.view"):
        from apps.cases.models import CaseEvent, Judgment
        from apps.cases.selectors import visible_case_files, visible_legal_cases

        kv.append(("ملفات مفتوحة حديثاً", visible_case_files(user).filter(opened_on__gte=start, opened_on__lte=end).count()))
        kv.append(("قضايا جديدة", visible_legal_cases(user).filter(created_at__date__gte=start, created_at__date__lte=end).count()))
        kv.append(("أحكام مسجلة", Judgment.objects.filter(legal_case__in=visible_legal_cases(user), judgment_date__gte=start, judgment_date__lte=end).count()))
    if user.has_app_perm("hearings.view"):
        from apps.hearings.selectors import visible_hearings

        h = visible_hearings(user).filter(hearing_date__gte=start, hearing_date__lte=end)
        kv += [("جلسات الفترة", h.count()), ("جلسات مؤجلة", h.filter(is_postponed=True).count())]
    if user.has_app_perm("documents.view"):
        from apps.documents.models import DocumentMovement, MovementKind
        from apps.documents.selectors import visible_documents

        m = DocumentMovement.objects.filter(document__in=visible_documents(user, include_archived=True), movement_date__gte=start, movement_date__lte=end)
        kv += [("وثائق مستلمة", m.filter(kind=MovementKind.RECEIVED).count()), ("وثائق أُعيدت للموكلين", m.filter(kind=MovementKind.RETURNED_CLIENT).count())]
    if user.has_app_perm("finance.view"):
        from apps.finance.selectors import visible_payments

        p = visible_payments(user).filter(reversal__isnull=True, paid_on__gte=start, paid_on__lte=end)
        kv += [("عدد الدفعات", p.count()), ("المحصّل (د.ج)", p.aggregate(s=Sum("amount", default=ZERO))["s"])]
    if user.has_app_perm("tasks.view"):
        from apps.tasks.models import TaskStatus
        from apps.tasks.selectors import visible_tasks

        kv.append(("مهام مكتملة", visible_tasks(user).filter(status=TaskStatus.DONE, completed_at__date__gte=start, completed_at__date__lte=end).count()))
    rep.sections.append(Section("ملخص النشاط", kv=kv))
    if user.has_app_perm("hearings.view"):
        from apps.hearings.selectors import visible_hearings

        today = timezone.localdate()
        up = visible_hearings(user).filter(hearing_date__gte=today, hearing_date__lte=today + timedelta(days=30), is_postponed=False, outcome="").select_related("legal_case__case_file", "court")
        rep.sections.append(Section("الجلسات القادمة (30 يوماً)", headers=["التاريخ", "الملف", "رقم القضية", "الجهة"],
                                    rows=[[x.hearing_date, x.legal_case.case_file.number, x.legal_case.case_number or "—", x.court] for x in up.order_by("hearing_date")[:100]]))
    if user.has_app_perm("documents.view"):
        from apps.documents.selectors import overdue_documents

        rep.sections.append(Section("وثائق متأخرة الإرجاع", headers=["الوثيقة", "الموكل", "الملف", "استُلمت"],
                                    rows=[[d.name, d.client.display_name, d.case_file.number, d.received_on] for d in overdue_documents(user)[:100]]))
    return rep


