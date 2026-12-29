from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.cases.selectors import visible_case_files

from .models import CaseDocument, DocStatus


def visible_documents(user, include_archived=False):
    if not user.has_app_perm("documents.view"):
        return CaseDocument.objects.none()
    qs = CaseDocument.objects.filter(case_file__in=visible_case_files(user, include_archived=True))
    return qs if include_archived else qs.filter(is_archived=False)


def overdue_documents(user, today=None):
    """وثائق لم تُعَد للموكل وتجاوزت تاريخ الإرجاع المتوقع، أو بلا تاريخ وتجاوزت مدة الاحتفاظ العامة."""
    from apps.lawyers.models import OfficeSettings

    today = today or timezone.localdate()
    limit = today - timedelta(days=OfficeSettings.load().document_hold_days)
    qs = visible_documents(user).exclude(status=DocStatus.RETURNED)
    return qs.filter(
        Q(expected_return_on__lt=today) | Q(expected_return_on__isnull=True, received_on__lte=limit)
    ).select_related("case_file", "client").order_by("received_on")


def unreturned_documents(user):
    return visible_documents(user).exclude(status=DocStatus.RETURNED)
