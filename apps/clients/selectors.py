from django.db.models import Q

from .models import Client, normalize_phone


def visible_clients(user, include_archived=False):
    """الموكلون الذين يحق للمستخدم رؤيتهم. المقيّد بالمسند إليه يرى موكلي ملفاته فقط."""
    qs = Client.objects.all()
    if not include_archived:
        qs = qs.filter(is_archived=False)
    if not user.has_app_perm("clients.view"):
        return qs.none()
    if user.scope_assigned_only:
        qs = qs.filter(Q(case_files__lead_lawyer=user) | Q(case_files__assistant=user)).distinct()
    return qs


def search_clients(qs, term):
    term = (term or "").strip()
    if not term:
        return qs
    phone = normalize_phone(term)
    return qs.filter(
        Q(number__icontains=term) | Q(first_name__icontains=term) | Q(last_name__icontains=term)
        | Q(org_name__icontains=term) | Q(mobile_1__icontains=phone) | Q(mobile_2__icontains=phone)
        | Q(mobile_3__icontains=phone) | Q(phone_landline__icontains=phone)
    )
