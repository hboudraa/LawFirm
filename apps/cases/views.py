from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.audit.models import Action
from apps.audit.services import form_changes, record
from apps.core.mixins import AppPermissionRequiredMixin

from .forms import CaseFileForm, CasePartyForm, LegalCaseForm
from .models import CaseFile, CaseParty, CaseStage, CaseType, FileStatus, LegalCase, PartySide
from .selectors import visible_case_files, visible_legal_cases
from .services import opponent_matches_client


class CaseFileListView(AppPermissionRequiredMixin, ListView):
    required_perm = "cases.view"
    template_name = "cases/list.html"
    paginate_by = 25

    def get_queryset(self):
        g = self.request.GET
        show_archived = g.get("archived") == "1"
        qs = visible_case_files(self.request.user, include_archived=show_archived)
        if show_archived:
            qs = qs.filter(is_archived=True)
        q = g.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(number__icontains=q) | Q(legal_cases__case_number__icontains=q)
                | Q(legal_cases__subject__icontains=q) | Q(legal_cases__parties__name__icontains=q)
                | Q(legal_cases__court__name__icontains=q) | Q(clients__first_name__icontains=q)
                | Q(clients__last_name__icontains=q) | Q(clients__org_name__icontains=q)
            )
        if g.get("status") in FileStatus.values:
            qs = qs.filter(status=g["status"])
        if g.get("type"):
            qs = qs.filter(legal_cases__case_type_id=g["type"])
        if g.get("stage"):
            qs = qs.filter(legal_cases__stage_id=g["stage"])
        return qs.select_related("lead_lawyer").prefetch_related("clients").distinct()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(statuses=FileStatus.choices, case_types=CaseType.objects.filter(is_active=True),
                   stages=CaseStage.objects.filter(is_active=True))
        return ctx


class CaseFileDetailView(AppPermissionRequiredMixin, DetailView):
    required_perm = "cases.view"
    template_name = "cases/detail.html"

    def get_queryset(self):
        return visible_case_files(self.request.user, include_archived=True)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cases = (self.object.legal_cases.filter(is_archived=False)
                 .select_related("court", "case_type", "stage").prefetch_related("parties__linked_client"))
        for c in cases:
            sides = {p.side for p in c.parties.all() if not p.is_archived}
            c.missing_side = not {PartySide.CLIENT, PartySide.OPPONENT} <= sides
        ctx["legal_cases"] = cases
        if self.request.user.has_app_perm("finance.view"):
            from apps.finance.selectors import visible_agreements
            ctx["fee_agreements"] = visible_agreements(self.request.user).filter(case_file=self.object)
        if self.request.user.has_app_perm("documents.view"):
            ctx["documents"] = self.object.documents.filter(is_archived=False).select_related("client")
        return ctx


class CaseFileCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "cases.add"
    form_class = CaseFileForm
    template_name = "crud/form.html"

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["user"] = self.request.user
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="ملف جديد", cancel_url=reverse("cases:list"))
        return ctx

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record(self.request, Action.CREATE, self.object)
        messages.success(self.request, f"تم فتح الملف {self.object.number}.")
        return response

    def get_success_url(self):
        return reverse("cases:detail", args=[self.object.pk])


class CaseFileUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "cases.change"
    form_class = CaseFileForm
    template_name = "crud/form.html"

    def get_queryset(self):
        return visible_case_files(self.request.user)

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["user"] = self.request.user
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=f"تعديل الملف {self.object.number}", cancel_url=reverse("cases:detail", args=[self.object.pk]))
        return ctx

    def form_valid(self, form):
        changes = form_changes(form)
        response = super().form_valid(form)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        messages.success(self.request, "تم حفظ التعديلات.")
        return response

    def get_success_url(self):
        return reverse("cases:detail", args=[self.object.pk])


class CaseFileArchiveView(AppPermissionRequiredMixin, View):
    required_perm = "cases.delete"

    def post(self, request, pk):
        obj = get_object_or_404(visible_case_files(request.user, include_archived=True), pk=pk)
        obj.is_archived = not obj.is_archived
        obj.save(update_fields=["is_archived", "updated_at"])
        record(request, Action.ARCHIVE if obj.is_archived else Action.RESTORE, obj)
        messages.success(request, "تمت أرشفة الملف." if obj.is_archived else "تمت استعادة الملف.")
        return redirect("cases:detail", pk=obj.pk)


# ---------------- القضايا ----------------
class LegalCaseCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "cases.add"
    form_class = LegalCaseForm
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.case_file = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            self.case_file = get_object_or_404(visible_case_files(request.user), pk=kwargs["file_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=f"قضية جديدة في الملف {self.case_file.number}", cancel_url=reverse("cases:detail", args=[self.case_file.pk]))
        return ctx

    def form_valid(self, form):
        form.instance.case_file = self.case_file
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record(self.request, Action.CREATE, self.object)
        messages.success(self.request, "تمت إضافة القضية.")
        return response

    def get_success_url(self):
        return reverse("cases:detail", args=[self.case_file.pk])


class LegalCaseUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "cases.change"
    form_class = LegalCaseForm
    template_name = "crud/form.html"

    def get_queryset(self):
        return visible_legal_cases(self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="تعديل القضية", cancel_url=reverse("cases:detail", args=[self.object.case_file_id]))
        return ctx

    def form_valid(self, form):
        changes = form_changes(form)
        response = super().form_valid(form)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        return response

    def get_success_url(self):
        return reverse("cases:detail", args=[self.object.case_file_id])


class LegalCaseArchiveView(AppPermissionRequiredMixin, View):
    required_perm = "cases.delete"

    def post(self, request, pk):
        obj = get_object_or_404(visible_legal_cases(request.user, include_archived=True), pk=pk)
        obj.is_archived = not obj.is_archived
        obj.save(update_fields=["is_archived", "updated_at"])
        record(request, Action.ARCHIVE if obj.is_archived else Action.RESTORE, obj)
        return redirect("cases:detail", pk=obj.case_file_id)


# ---------------- الأطراف ----------------
class CasePartyCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "cases.add"
    form_class = CasePartyForm
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.legal_case = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            self.legal_case = get_object_or_404(visible_legal_cases(request.user), pk=kwargs["case_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw.update(case_file=self.legal_case.case_file, user=self.request.user)
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="إضافة طرف", cancel_url=reverse("cases:detail", args=[self.legal_case.case_file_id]))
        return ctx

    def form_valid(self, form):
        form.instance.legal_case = self.legal_case
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record(self.request, Action.CREATE, self.object)
        if self.object.side == PartySide.OPPONENT and opponent_matches_client(self.object.name):
            messages.warning(self.request, "تنبيه تضارب مصالح محتمل: اسم الخصم يطابق اسم موكل مسجل في المكتب. راجع الأمر قبل المتابعة.")
        return response

    def get_success_url(self):
        return reverse("cases:detail", args=[self.legal_case.case_file_id])


class CasePartyUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "cases.change"
    form_class = CasePartyForm
    template_name = "crud/form.html"

    def get_queryset(self):
        files = visible_case_files(self.request.user, include_archived=True)
        return CaseParty.objects.filter(legal_case__case_file__in=files)

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw.update(case_file=self.object.legal_case.case_file, user=self.request.user)
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="تعديل طرف", cancel_url=reverse("cases:detail", args=[self.object.legal_case.case_file_id]))
        return ctx

    def form_valid(self, form):
        changes = form_changes(form)
        response = super().form_valid(form)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        return response

    def get_success_url(self):
        return reverse("cases:detail", args=[self.object.legal_case.case_file_id])


class CasePartyArchiveView(AppPermissionRequiredMixin, View):
    required_perm = "cases.delete"

    def post(self, request, pk):
        files = visible_case_files(request.user, include_archived=True)
        obj = get_object_or_404(CaseParty.objects.filter(legal_case__case_file__in=files), pk=pk)
        obj.is_archived = not obj.is_archived
        obj.save(update_fields=["is_archived", "updated_at"])
        record(request, Action.ARCHIVE if obj.is_archived else Action.RESTORE, obj)
        return redirect("cases:detail", pk=obj.legal_case.case_file_id)


# ---------------- صفحة القضية: الأطراف، الجلسات، الأحكام، التتبع ----------------
from django.http import FileResponse, Http404  # noqa: E402

from . import services  # noqa: E402
from .forms import CaseEventForm, JudgmentForm  # noqa: E402
from .models import CaseEvent, Judgment  # noqa: E402


class LegalCaseDetailView(AppPermissionRequiredMixin, DetailView):
    required_perm = "cases.view"
    template_name = "cases/legalcase_detail.html"

    def get_queryset(self):
        return visible_legal_cases(self.request.user, include_archived=True).select_related(
            "case_file", "court", "case_type", "stage")

    def get_context_data(self, **kwargs):
        from apps.hearings.selectors import hearing_summary

        ctx = super().get_context_data(**kwargs)
        lc = self.object
        ctx["parties"] = lc.parties.filter(is_archived=False)
        ctx["events"] = lc.events.select_related("recorded_by")
        ctx["judgments"] = lc.judgments.filter(is_archived=False)
        ctx["can_view_hearings"] = self.request.user.has_app_perm("hearings.view")
        if ctx["can_view_hearings"]:
            ctx.update(hearing_summary(lc))
        return ctx


class CaseEventCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "cases.change"
    form_class = CaseEventForm
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.legal_case = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            self.legal_case = get_object_or_404(visible_legal_cases(request.user), pk=kwargs["case_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="إضافة إجراء إلى السجل الزمني",
                   cancel_url=reverse("cases:legalcase_detail", args=[self.legal_case.pk]),
                   note="الأحداث لا تُعدَّل ولا تُحذف بعد تسجيلها. لتصحيح خطأ أضف إجراءً جديداً يوضحه.")
        return ctx

    def form_valid(self, form):
        d = form.cleaned_data
        self.object = services.add_event(self.legal_case, d["kind"], d["event_date"], self.request.user,
                                         d["reason"], d["details"])
        record(self.request, Action.CREATE, self.object)
        messages.success(self.request, "تم تسجيل الإجراء.")
        return redirect("cases:legalcase_detail", pk=self.legal_case.pk)


class JudgmentCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "cases.change"
    form_class = JudgmentForm
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.legal_case = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            self.legal_case = get_object_or_404(visible_legal_cases(request.user), pk=kwargs["case_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="تسجيل حكم أو قرار", cancel_url=reverse("cases:legalcase_detail", args=[self.legal_case.pk]))
        return ctx

    def form_valid(self, form):
        form.instance.legal_case = self.legal_case
        self.object = services.register_judgment(form.save(commit=False), self.request.user)
        record(self.request, Action.CREATE, self.object)
        messages.success(self.request, "تم تسجيل الحكم وإضافته إلى السجل الزمني.")
        return redirect("cases:legalcase_detail", pk=self.legal_case.pk)


class JudgmentUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "cases.change"
    form_class = JudgmentForm
    template_name = "crud/form.html"

    def get_queryset(self):
        return Judgment.objects.filter(legal_case__in=visible_legal_cases(self.request.user, include_archived=True))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="تعديل حكم أو قرار", cancel_url=reverse("cases:legalcase_detail", args=[self.object.legal_case_id]))
        return ctx

    def form_valid(self, form):
        changes = form_changes(form)
        response = super().form_valid(form)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        return response

    def get_success_url(self):
        return reverse("cases:legalcase_detail", args=[self.object.legal_case_id])


class JudgmentFileView(AppPermissionRequiredMixin, View):
    """تنزيل نسخة الحكم: محمي بالصلاحية والنطاق، ويُقدَّم كمرفق."""

    required_perm = "cases.view"

    def get(self, request, pk):
        judgment = get_object_or_404(
            Judgment.objects.filter(legal_case__in=visible_legal_cases(request.user, include_archived=True)), pk=pk)
        if not judgment.file:
            raise Http404
        record(request, Action.EXPORT, judgment, {"file": [judgment.file.name, ""]})
        return FileResponse(judgment.file.open("rb"), as_attachment=True,
                            filename=f"judgment-{judgment.pk}{judgment.file.name[judgment.file.name.rfind('.'):]}",
                            headers={"X-Content-Type-Options": "nosniff"})
