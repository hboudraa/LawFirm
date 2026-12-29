from django.db.models import Q

from apps.core.rbac import CONFIDENTIAL

from .models import CaseFile, LegalCase


def visible_case_files(user, include_archived=False):
    """يطبّق صلاحية العرض ونطاق «المسند إليه فقط» وسرية الملفات."""
    qs = CaseFile.objects.all()
    if not include_archived:
        qs = qs.filter(is_archived=False)
    if not user.has_app_perm("cases.view"):
        return qs.none()
    assigned = Q(lead_lawyer=user) | Q(assistant=user)
    if user.scope_assigned_only:
        return qs.filter(assigned)
    if not user.has_app_perm(CONFIDENTIAL):
        qs = qs.filter(Q(is_confidential=False) | assigned)
    return qs


def visible_legal_cases(user, include_archived=False):
    files = visible_case_files(user, include_archived=True)
    qs = LegalCase.objects.filter(case_file__in=files)
    return qs if include_archived else qs.filter(is_archived=False)
