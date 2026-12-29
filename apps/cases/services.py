import re

from apps.clients.models import Client


def _norm(text):
    return re.sub(r"\s+", " ", (text or "").strip()).lower()


def opponent_matches_client(name):
    """تنبيه تضارب مصالح: هل اسم الخصم يطابق موكلاً مسجلاً (أياً كان نطاق رؤية المستخدم)؟"""
    target = _norm(name)
    if not target:
        return False
    parts = target.split(" ")
    qs = Client.objects.filter(is_archived=False)
    for part in parts[:1]:
        qs = qs.filter(first_name__icontains=part) | qs.filter(last_name__icontains=part) | qs.filter(org_name__icontains=part)
    for c in qs[:200]:
        full = _norm(c.display_name)
        reverse = _norm(f"{c.last_name} {c.first_name}")
        if target in (full, reverse):
            return True
    return False


from django.db import transaction  # noqa: E402

from .models import CaseEvent, EventKind  # noqa: E402


def add_event(legal_case, kind, event_date, user, reason="", details=""):
    return CaseEvent.objects.create(
        legal_case=legal_case, kind=kind, event_date=event_date, reason=reason, details=details, recorded_by=user,
    )


@transaction.atomic
def register_judgment(judgment, user):
    """يحفظ الحكم ويضيف حدث «صدور حكم» إلى السجل الزمني."""
    judgment.created_by = judgment.created_by or user
    judgment.save()
    add_event(judgment.legal_case, EventKind.JUDGMENT, judgment.judgment_date, user,
              reason=f"رقم الفهرس: {judgment.index_number}" if judgment.index_number else "")
    return judgment
