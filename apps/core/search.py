"""البحث الشامل: يطبّع الحروف العربية والفرنسية ويحترم الصلاحيات ونطاق الرؤية."""
import re
import unicodedata
from urllib.parse import quote

from django.db.models import Q

LIMIT = 10

_AR_MAP = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ئ": "ي", "ة": "ه", "ؤ": "و"}
_AR_CLASS = {"ا": "اأإآٱ", "ي": "يىئ", "ه": "هة", "و": "وؤ"}
_LATIN_CLASS = {"a": "aàâäáãå", "e": "eéèêë", "i": "iîïíì", "o": "oôöóò", "u": "uùûüú", "c": "cç", "n": "nñ", "y": "yÿ"}
_TASHKEEL = re.compile("[\u064b-\u0652\u0670\u0640]")


def normalize(text):
    """يزيل التشكيل والتطويل ويوحّد صور الألف والياء والهاء، ويجرّد اللاتينية من اللكنات."""
    text = _TASHKEEL.sub("", text or "")
    out = []
    for ch in text:
        if "\u0600" <= ch <= "\u06ff":
            out.append(_AR_MAP.get(ch, ch))
        else:
            base = unicodedata.normalize("NFKD", ch)
            out.append("".join(c for c in base if not unicodedata.combining(c)))
    return re.sub(r"\s+", " ", "".join(out)).strip().lower()


def token_pattern(token):
    """تعبير نمطي يطابق كل صور الحرف نفسه (أ/إ/ا، ة/ه، é/e ...)."""
    parts = []
    for ch in token:
        if ch in _AR_CLASS:
            parts.append(f"[{_AR_CLASS[ch]}]")
        elif ch in _LATIN_CLASS:
            parts.append(f"[{_LATIN_CLASS[ch]}]")
        else:
            parts.append(re.escape(ch))
    return "".join(parts)


def tokens_q(fields, term):
    """كل كلمة من البحث يجب أن توجد في أحد الحقول (و بين الكلمات، أو بين الحقول)."""
    q = Q()
    for token in normalize(term).split(" "):
        if not token:
            continue
        pattern = token_pattern(token)
        any_field = Q()
        for f in fields:
            any_field |= Q(**{f"{f}__iregex": pattern})
        q &= any_field
    return q


def _fmt(queryset, title, subtitle, url):
    return [{"title": title(o), "subtitle": subtitle(o), "url": url(o)} for o in queryset[:LIMIT]]


def search(user, term):
    from django.urls import reverse

    from apps.cases.models import CaseParty
    from apps.cases.selectors import visible_case_files, visible_legal_cases
    from apps.clients.selectors import visible_clients
    from apps.documents.models import DocumentMovement
    from apps.documents.selectors import visible_documents
    from apps.finance.models import Receipt
    from apps.finance.selectors import visible_agreements, visible_expenses, visible_payments

    term = (term or "").strip()
    sections = []
    if len(term) < 2:
        return sections
    digits = re.sub(r"[\s.\-()]", "", term)
    numeric = digits.lstrip("+").isdigit()

    def add(label, items):
        if items:
            sections.append({"label": label, "items": items})

    # الموكلون
    if user.has_app_perm("clients.view"):
        q = tokens_q(["first_name", "last_name", "org_name"], term) | Q(number__icontains=term)
        if numeric:
            q |= (Q(mobile_1__icontains=digits) | Q(mobile_2__icontains=digits) | Q(mobile_3__icontains=digits)
                  | Q(phone_landline__icontains=digits))
        add("الموكلون", _fmt(visible_clients(user).filter(q), lambda c: c.display_name,
                             lambda c: f"{c.number} — {c.get_client_type_display()}",
                             lambda c: reverse("clients:detail", args=[c.pk])))

    # الملفات والقضايا وأسماء الخصوم والجهات القضائية
    if user.has_app_perm("cases.view"):
        files = visible_case_files(user)
        add("الملفات", _fmt(files.filter(Q(number__icontains=term)).distinct(), lambda f: f.number,
                            lambda f: f.get_status_display(), lambda f: reverse("cases:detail", args=[f.pk])))
        cases = visible_legal_cases(user).select_related("court", "case_file")
        q = Q(case_number__icontains=term) | tokens_q(["subject", "court__name"], term)
        add("القضايا والجهات القضائية", _fmt(cases.filter(q), lambda c: f"{c.case_number or 'بدون رقم'} — {c.subject}",
                                           lambda c: f"{c.court} — {c.case_file.number}",
                                           lambda c: reverse("cases:legalcase_detail", args=[c.pk])))
        parties = (CaseParty.objects.filter(is_archived=False, legal_case__in=visible_legal_cases(user))
                   .filter(tokens_q(["name"], term)).select_related("legal_case__case_file"))
        add("الأطراف والخصوم", _fmt(parties, lambda p: p.name,
                                    lambda p: f"{p.get_side_display()} — {p.legal_case.case_file.number}",
                                    lambda p: reverse("cases:legalcase_detail", args=[p.legal_case_id])))

    # الوثائق ووصلاتها
    if user.has_app_perm("documents.view"):
        docs = visible_documents(user).select_related("case_file")
        add("الوثائق", _fmt(docs.filter(tokens_q(["name"], term)), lambda d: d.name,
                            lambda d: f"{d.case_file.number} — {d.get_status_display()}",
                            lambda d: reverse("documents:detail", args=[d.pk])))
        moves = (DocumentMovement.objects.filter(document__in=visible_documents(user, include_archived=True))
                 .exclude(receipt_number="").filter(receipt_number__icontains=term).select_related("document"))
        add("وصلات الوثائق", _fmt(moves, lambda m: m.receipt_number, lambda m: f"{m.get_kind_display()} — {m.document.name}",
                                  lambda m: reverse("documents:detail", args=[m.document_id])))

    # الإيصالات والعمليات المالية
    if user.has_app_perm("finance.view"):
        pay_ids = visible_payments(user).values("pk")
        receipts = Receipt.objects.filter(payment__in=pay_ids, number__icontains=term).select_related("payment__agreement__client")
        add("إيصالات الأتعاب", _fmt(receipts, lambda r: r.number,
                                    lambda r: f"{r.payment.amount} — {r.payment.agreement.client.display_name}",
                                    lambda r: reverse("finance:agreement", args=[r.payment.agreement_id])))
        pq = Q(reference__icontains=term) | Q(notes__icontains=term)
        if numeric:
            pq |= Q(amount=digits)
        payments = visible_payments(user).filter(pq).select_related("agreement__client", "receipt")
        add("العمليات المالية", _fmt(payments, lambda p: f"{p.amount} — {p.paid_on:%d/%m/%Y}",
                                     lambda p: f"{p.receipt.number} — {p.agreement.client.display_name}",
                                     lambda p: reverse("finance:agreement", args=[p.agreement_id])))
    if user.has_app_perm("expenses.view"):
        exp = visible_expenses(user).filter(tokens_q(["description"], term) | Q(reference__icontains=term))
        add("المصاريف", _fmt(exp, lambda e: e.description, lambda e: f"{e.amount} — {e.expense_date:%d/%m/%Y}",
                             lambda e: reverse("finance:expenses") + "?q=" + quote(e.description)))
    return sections
