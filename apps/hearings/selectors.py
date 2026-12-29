from datetime import timedelta

from django.db.models import Max
from django.utils import timezone

from apps.cases.models import FileStatus, LegalCase
from apps.cases.selectors import visible_legal_cases

from .models import Hearing


def visible_hearings(user, include_archived=False):
    if not user.has_app_perm("hearings.view"):
        return Hearing.objects.none()
    qs = Hearing.objects.filter(legal_case__in=visible_legal_cases(user))
    return qs if include_archived else qs.filter(is_archived=False)


def hearing_summary(legal_case):
    """الجلسة المقبلة والأيام المتبقية وقائمة الجلسات لقضية واحدة."""
    today = timezone.localdate()
    hearings = list(legal_case.hearings.filter(is_archived=False).select_related("court", "hearing_type", "lawyer"))
    upcoming = [h for h in hearings if h.hearing_date >= today and not h.outcome.strip() and not h.is_postponed]
    nxt = min(upcoming, key=lambda h: (h.hearing_date, h.hearing_time is None, h.hearing_time or 0), default=None)
    return {"hearings": sorted(hearings, key=lambda h: h.hearing_date, reverse=True), "next_hearing": nxt}


def alerts(user, today=None):
    """تنبيهات تُحسب مباشرة من قاعدة البيانات (لا قيم مخزنة قد تصبح قديمة)."""
    from apps.lawyers.models import OfficeSettings

    today = today or timezone.localdate()
    cfg = OfficeSettings.load()
    pending = visible_hearings(user).filter(is_postponed=False, outcome="").select_related("legal_case__case_file", "court")
    result = {
        "today": pending.filter(hearing_date=today),
        "tomorrow": pending.filter(hearing_date=today + timedelta(days=1)),
        "week": pending.filter(hearing_date__gt=today + timedelta(days=1),
                               hearing_date__lte=today + timedelta(days=cfg.hearing_alert_days)),
        "late": pending.filter(hearing_date__lt=today).order_by("hearing_date"),
        "stale": [],
    }
    if user.has_app_perm("cases.view"):
        threshold = today - timedelta(days=cfg.stale_case_days)
        cases = (visible_legal_cases(user).filter(case_file__status=FileStatus.OPEN)
                 .annotate(last_event=Max("events__created_at"), last_hearing=Max("hearings__updated_at"))
                 .select_related("case_file"))
        stale = []
        for c in cases:
            last = max(filter(None, [c.updated_at, c.last_event, c.last_hearing]))
            if timezone.localtime(last).date() < threshold:
                c.days_idle = (today - timezone.localtime(last).date()).days
                stale.append(c)
        result["stale"] = sorted(stale, key=lambda c: -c.days_idle)
    return result
