from django.contrib import messages
from django.db.models import Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from apps.audit.models import Action
from apps.audit.services import form_changes, record
from apps.core.mixins import AppPermissionRequiredMixin

from .forms import TaskForm
from .models import OPEN_STATUSES, Task, TaskPriority, TaskStatus
from .selectors import visible_tasks

# الإجراء -> (الحالات المسموح بها قبله، الحالة الجديدة)
ACTIONS = {
    "start": ({TaskStatus.NEW}, TaskStatus.IN_PROGRESS),
    "done": ({TaskStatus.NEW, TaskStatus.IN_PROGRESS}, TaskStatus.DONE),
    "cancel": ({TaskStatus.NEW, TaskStatus.IN_PROGRESS}, TaskStatus.CANCELLED),
    "reopen": ({TaskStatus.DONE, TaskStatus.CANCELLED}, TaskStatus.NEW),
}


class TaskListView(AppPermissionRequiredMixin, ListView):
    required_perm = "tasks.view"
    template_name = "tasks/list.html"
    paginate_by = 30

    def get_queryset(self):
        g = self.request.GET
        show_archived = g.get("archived") == "1"
        qs = visible_tasks(self.request.user, include_archived=show_archived)
        if show_archived:
            qs = qs.filter(is_archived=True)
        if g.get("mine") == "1":
            qs = qs.filter(assignee=self.request.user)
        if g.get("assignee"):
            qs = qs.filter(assignee_id=g["assignee"])
        status = g.get("status", "open")
        if status == "open":
            qs = qs.filter(status__in=OPEN_STATUSES)
        elif status == "overdue":
            qs = qs.filter(status__in=OPEN_STATUSES, due_date__lt=timezone.localdate())
        elif status in TaskStatus.values:
            qs = qs.filter(status=status)
        if g.get("priority") in TaskPriority.values:
            qs = qs.filter(priority=g["priority"])
        if g.get("from"):
            qs = qs.filter(due_date__gte=g["from"])
        if g.get("to"):
            qs = qs.filter(due_date__lte=g["to"])
        q = g.get("q", "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(case_file__number__icontains=q))
        return qs.select_related("assignee", "case_file", "client").order_by("due_date", "-created_at")

    def get_context_data(self, **kwargs):
        from django.contrib.auth import get_user_model

        ctx = super().get_context_data(**kwargs)
        ctx.update(users=get_user_model().objects.filter(is_active=True), priorities=TaskPriority.choices,
                   statuses=TaskStatus.choices, status=self.request.GET.get("status", "open"))
        return ctx


class TaskCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "tasks.add"
    form_class = TaskForm
    template_name = "crud/form.html"

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["user"] = self.request.user
        return kw

    def get_initial(self):
        initial = super().get_initial()
        if self.request.GET.get("file"):
            initial["case_file"] = self.request.GET["file"]
        return initial

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="مهمة جديدة", cancel_url=reverse("tasks:list"))
        return ctx

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record(self.request, Action.CREATE, self.object)
        messages.success(self.request, "تم إنشاء المهمة.")
        return response

    def get_success_url(self):
        return reverse("tasks:list")


class TaskUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "tasks.change"
    form_class = TaskForm
    template_name = "crud/form.html"

    def get_queryset(self):
        return visible_tasks(self.request.user)

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["user"] = self.request.user
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="تعديل المهمة", cancel_url=reverse("tasks:list"))
        return ctx

    def form_valid(self, form):
        changes = form_changes(form)
        response = super().form_valid(form)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        return response

    def get_success_url(self):
        return reverse("tasks:list")


class TaskStatusView(AppPermissionRequiredMixin, View):
    required_perm = "tasks.change"

    def post(self, request, pk, action):
        if action not in ACTIONS:
            return HttpResponseBadRequest()
        task = get_object_or_404(visible_tasks(request.user), pk=pk)
        allowed_from, new_status = ACTIONS[action]
        if task.status not in allowed_from:
            messages.error(request, "هذا الإجراء غير متاح في الحالة الحالية للمهمة.")
            return redirect(request.POST.get("next") or "tasks:list")
        old = task.status
        task.status = new_status
        task.completed_at = timezone.now() if new_status == TaskStatus.DONE else None
        task.save(update_fields=["status", "completed_at", "updated_at"])
        record(request, Action.UPDATE, task, {"status": [old, new_status]})
        return redirect(request.POST.get("next") if (request.POST.get("next") or "").startswith("/") else "tasks:list")


class TaskArchiveView(AppPermissionRequiredMixin, View):
    required_perm = "tasks.delete"

    def post(self, request, pk):
        task = get_object_or_404(visible_tasks(request.user, include_archived=True), pk=pk)
        task.is_archived = not task.is_archived
        task.save(update_fields=["is_archived", "updated_at"])
        record(request, Action.ARCHIVE if task.is_archived else Action.RESTORE, task)
        return redirect("tasks:list")
