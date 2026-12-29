from django.db import transaction
from django.db.models import Q

from apps.core.rbac import all_codenames

from .models import Role, User, UserPermissionOverride


def active_full_access_users():
    return User.objects.filter(is_active=True).filter(Q(is_superuser=True) | Q(role__is_full_access=True))


def would_remove_last_admin(user, *, deactivate=False, new_role=None):
    """هل تؤدي العملية إلى عدم بقاء أي مستخدم فعال بكل الصلاحيات؟"""
    if not user.is_full_access:
        return False
    if not deactivate and (new_role is None or new_role.is_full_access or user.is_superuser):
        return False
    return not active_full_access_users().exclude(pk=user.pk).exists()


def clean_codenames(values):
    return set(values) & all_codenames()


@transaction.atomic
def set_role_permissions(role, codenames):
    codenames = clean_codenames(codenames)
    current = set(role.permissions.values_list("codename", flat=True))
    role.permissions.filter(codename__in=current - codenames).delete()
    for code in codenames - current:
        role.permissions.create(codename=code)
    return codenames


@transaction.atomic
def set_user_permissions(user, wanted):
    """يحفظ الاستثناءات الفردية كفرق بين المطلوب وصلاحيات الدور."""
    wanted = clean_codenames(wanted)
    base = user.role_codenames()
    user.permission_overrides.all().delete()
    for code in wanted - base:
        UserPermissionOverride.objects.create(user=user, codename=code, granted=True)
    for code in base - wanted:
        UserPermissionOverride.objects.create(user=user, codename=code, granted=False)
    return wanted
