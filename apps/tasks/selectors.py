from django.db.models import Q
from django.utils import timezone

from apps.cases.selectors import visible_case_files

from .models import OPEN_STATUSES, Task


def visible_tasks(user, include_archived=False):
    """مهام المستخدم نفسه دائماً، إضافة إلى مهام الملفات التي يراها (والمكتب العامة لغير المقيّد بالمسند إليه)."""
    if not user.has_app_perm("tasks.view"):
        return Task.objects.none()
    cond = Q(assignee=user) | Q(created_by=user) | Q(case_file__in=visible_case_files(user, include_archived=True))
    if not user.scope_assigned_only:
        cond |= Q(case_file__isnull=True)
    qs = Task.objects.filter(cond).distinct()
    return qs if include_archived else qs.filter(is_archived=False)


def my_open_tasks(user):
    return visible_tasks(user).filter(assignee=user, status__in=OPEN_STATUSES)


def overdue_tasks(user, only_mine=False):
    qs = visible_tasks(user).filter(status__in=OPEN_STATUSES, due_date__lt=timezone.localdate())
    return qs.filter(assignee=user) if only_mine else qs
