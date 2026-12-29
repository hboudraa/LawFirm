from django.db import transaction

from apps.cases.models import EventKind
from apps.cases.services import add_event

from .models import Hearing


@transaction.atomic
def save_hearing(hearing, user, creating):
    """يحفظ الجلسة، وعند التأجيل ينشئ الجلسة القادمة ويضيف حدث «تأجيل» مرة واحدة فقط."""
    if creating:
        hearing.created_by = user
    hearing.save()
    if hearing.is_postponed and hearing.next_hearing_date:
        exists = Hearing.objects.filter(
            legal_case=hearing.legal_case, hearing_date=hearing.next_hearing_date, is_archived=False).exists()
        if not exists:
            Hearing.objects.create(
                legal_case=hearing.legal_case, court=hearing.court, hearing_date=hearing.next_hearing_date,
                hearing_time=hearing.hearing_time, room=hearing.room, hearing_type=hearing.hearing_type,
                lawyer=hearing.lawyer, created_by=user,
            )
            add_event(hearing.legal_case, EventKind.POSTPONEMENT, hearing.hearing_date, user,
                      reason=hearing.postponement_reason or "تأجيل",
                      details=f"من {hearing.hearing_date} إلى {hearing.next_hearing_date}")
    return hearing
