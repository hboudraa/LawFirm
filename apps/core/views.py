from django.apps import apps
from django.contrib import messages
from django.forms import modelform_factory
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from apps.audit.models import Action
from apps.audit.services import form_changes, record

from .forms import BootstrapFormMixin
from .lookups import REGISTRY
from .mixins import AppPermissionRequiredMixin


class HomeView(AppPermissionRequiredMixin, TemplateView):
    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        from apps.cases.models import FileStatus
        from apps.cases.selectors import visible_case_files, visible_legal_cases
        from apps.clients.selectors import visible_clients
        from apps.hearings.selectors import alerts

        ctx = super().get_context_data(**kwargs)
        u = self.request.user
        stats = []
        if u.has_app_perm("clients.view"):
            stats.append(("الموكلون", visible_clients(u).count()))
        if u.has_app_perm("cases.view"):
            stats.append(("الملفات المفتوحة", visible_case_files(u).filter(status=FileStatus.OPEN).count()))
            stats.append(("القضايا الجارية", visible_legal_cases(u).filter(case_file__status=FileStatus.OPEN).count()))
        if u.has_app_perm("documents.view"):
            from apps.documents.selectors import overdue_documents, unreturned_documents

            stats.append(("وثائق غير مستردة", unreturned_documents(u).count()))
            ctx["overdue_documents"] = list(overdue_documents(u)[:10])
        if u.has_app_perm("tasks.view"):
            from apps.tasks.selectors import my_open_tasks, overdue_tasks

            ctx["my_tasks"] = list(my_open_tasks(u).order_by("due_date")[:8])
            ctx["overdue_tasks_count"] = overdue_tasks(u).count()
            stats.append(("مهامي المفتوحة", my_open_tasks(u).count()))
        if u.has_app_perm("finance.view"):
            from apps.finance.selectors import summary

            s = summary(u)
            stats += [("الأتعاب المتفق عليها", f"{s['agreed']:,.2f}".replace(",", "\u00a0")), ("إجمالي المحصّل", f"{s['collected']:,.2f}".replace(",", "\u00a0")),
                      ("المتبقي", f"{s['remaining_all']:,.2f}".replace(",", "\u00a0"))]
        if u.has_app_perm("expenses.view"):
            from apps.finance.selectors import visible_expenses
            from django.db.models import Sum

            total = visible_expenses(u).filter(voided_at__isnull=True).aggregate(s=Sum("amount"))["s"] or 0
            stats.append(("مصاريف المكتب", f"{total:,.2f}".replace(",", "\u00a0")))
        ctx["stats"] = stats
        from apps.reports.charts import dashboard_charts

        charts = dashboard_charts(u)
        ctx["charts"] = charts if len(charts) > 1 else None
        if u.has_app_perm("hearings.view") or u.has_app_perm("cases.view"):
            ctx["alerts"] = alerts(u)
        return ctx


class SettingsHubView(AppPermissionRequiredMixin, TemplateView):
    template_name = "settings/hub.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not (
            request.user.has_app_perm("settings.view") or request.user.has_app_perm("users.view")
        ):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        sections = []
        if user.has_app_perm("settings.view"):
            sections += [
                ("بيانات المكتب", "المعلومات والشعار والتذييل وبادئات الترقيم", reverse("lawyers:office")),
                ("بيانات المحامي", "الملف المهني للمحامي الرئيسي", reverse("lawyers:lawyer")),
            ]
            sections += [(cfg["title"], "جدول مرجعي قابل للتعديل", reverse("core:lookup_list", args=[key]))
                         for key, cfg in REGISTRY.items()]
        if user.has_app_perm("users.view"):
            sections += [
                ("المستخدمون", "الحسابات والتفعيل وكلمات المرور", reverse("accounts:user_list")),
                ("الأدوار والصلاحيات", "مصفوفة الصلاحيات لكل دور", reverse("accounts:role_list")),
            ]
        ctx["sections"] = sections
        return ctx


class LookupMixin(AppPermissionRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        self.cfg = REGISTRY.get(kwargs["key"])
        if not self.cfg:
            raise Http404
        self.model = apps.get_model(self.cfg["app"], self.cfg["model"])
        return super().dispatch(request, *args, **kwargs)

    def form_class(self):
        fields = [c for c in self.cfg["columns"]]
        return modelform_factory(self.model, fields=fields, form=_LookupBase)


from django import forms as _forms  # noqa: E402


class _LookupBase(BootstrapFormMixin, _forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()


class LookupListView(LookupMixin, TemplateView):
    required_perm = "settings.view"
    template_name = "settings/lookup_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cols = self.cfg["columns"]
        ctx.update(
            key=self.kwargs["key"], title=self.cfg["title"],
            headers=[self.model._meta.get_field(c).verbose_name for c in cols],
            rows=[{"obj": o, "cells": [_cell(o, c) for c in cols]} for o in self.model.objects.all()],
        )
        return ctx


def _cell(obj, name):
    field = obj._meta.get_field(name)
    if field.choices:
        return getattr(obj, f"get_{name}_display")()
    value = getattr(obj, name)
    if isinstance(value, bool):
        return "نعم" if value else "لا"
    return value or "—"


class LookupFormView(LookupMixin, TemplateView):
    template_name = "crud/form.html"

    @property
    def required_perm(self):
        return "settings.change" if self.kwargs.get("pk") else "settings.add"

    def get_instance(self):
        pk = self.kwargs.get("pk")
        return get_object_or_404(self.model, pk=pk) if pk else None

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            title=("تعديل: " if self.kwargs.get("pk") else "إضافة: ") + self.cfg["title"],
            form=kwargs.get("form") or self.form_class()(instance=self.get_instance()),
            cancel_url=reverse("core:lookup_list", args=[self.kwargs["key"]]),
        )
        return ctx

    def post(self, request, *args, **kwargs):
        instance = self.get_instance()
        form = self.form_class()(request.POST, instance=instance)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))
        changes = form_changes(form)
        obj = form.save(commit=False)
        if instance is None:
            obj.created_by = request.user
        obj.save()
        record(request, Action.UPDATE if instance else Action.CREATE, obj, changes)
        messages.success(request, "تم الحفظ.")
        return redirect("core:lookup_list", key=self.kwargs["key"])


class LookupToggleView(LookupMixin, View):
    required_perm = "settings.change"

    def post(self, request, key, pk):
        obj = get_object_or_404(self.model, pk=pk)
        obj.is_active = not obj.is_active
        obj.save(update_fields=["is_active", "updated_at"])
        record(request, Action.UPDATE, obj, {"is_active": ["", str(obj.is_active)]})
        return redirect("core:lookup_list", key=key)
