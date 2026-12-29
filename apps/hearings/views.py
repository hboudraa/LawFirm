from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from apps.audit.models import Action
from apps.audit.services import form_changes, record
from apps.cases.selectors import visible_legal_cases
from apps.core.mixins import AppPermissionRequiredMixin

from . import services
from .forms import HearingForm
from .models import Hearing
from .selectors import visible_hearings

PERIODS = [("today", "اليوم"), ("week", "الأسبوع القادم"), ("upcoming", "القادمة"), ("late", "المتأخرة"), ("all", "الكل")]


class HearingListView(AppPermissionRequiredMixin, ListView):
    required_perm = "hearings.view"
    template_name = "hearings/list.html"
    paginate_by = 30

    def get_queryset(self):
        today = timezone.localdate()
        qs = visible_hearings(self.request.user).select_related("legal_case__case_file", "court", "lawyer", "hearing_type")
        period = self.request.GET.get("period", "upcoming")
        open_ = dict(is_postponed=False, outcome="")
        if period == "today":
            qs = qs.filter(hearing_date=today)
        elif period == "week":
            qs = qs.filter(hearing_date__gte=today, hearing_date__lte=today + timedelta(days=7))
        elif period == "upcoming":
            qs = qs.filter(hearing_date__gte=today, **open_)
        elif period == "late":
            qs = qs.filter(hearing_date__lt=today, **open_)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(legal_case__case_file__number__icontains=q) | qs.filter(legal_case__case_number__icontains=q)
        lawyer = self.request.GET.get("lawyer")
        if lawyer:
            qs = qs.filter(lawyer_id=lawyer)
        return qs

    def get_context_data(self, **kwargs):
        from django.contrib.auth import get_user_model

        ctx = super().get_context_data(**kwargs)
        ctx.update(periods=PERIODS, period=self.request.GET.get("period", "upcoming"),
                   lawyers=get_user_model().objects.filter(is_active=True))
        return ctx


class HearingCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "hearings.add"
    form_class = HearingForm
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.legal_case = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            case_pk = kwargs.get("case_pk")
            if case_pk:
                self.legal_case = get_object_or_404(visible_legal_cases(request.user), pk=case_pk)
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["legal_case"] = self.legal_case
        kw["user"] = self.request.user
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cancel = (
            reverse("cases:legalcase_detail", args=[self.legal_case.pk])
            if self.legal_case
            else reverse("hearings:list")
        )
        ctx.update(title="جلسة جديدة", cancel_url=cancel)
        return ctx

    def form_valid(self, form):
        if self.legal_case:
            form.instance.legal_case = self.legal_case
        self.object = services.save_hearing(form.save(commit=False), self.request.user, creating=True)
        record(self.request, Action.CREATE, self.object)
        messages.success(self.request, "تم تسجيل الجلسة.")
        return redirect("cases:legalcase_detail", pk=self.object.legal_case_id)


class HearingUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "hearings.change"
    form_class = HearingForm
    template_name = "crud/form.html"

    def get_queryset(self):
        return visible_hearings(self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="تعديل الجلسة / تسجيل النتيجة",
                   cancel_url=reverse("cases:legalcase_detail", args=[self.object.legal_case_id]))
        return ctx

    def form_valid(self, form):
        changes = form_changes(form)
        self.object = services.save_hearing(form.save(commit=False), self.request.user, creating=False)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        messages.success(self.request, "تم حفظ الجلسة.")
        return redirect("cases:legalcase_detail", pk=self.object.legal_case_id)


class HearingArchiveView(AppPermissionRequiredMixin, View):
    required_perm = "hearings.delete"

    def post(self, request, pk):
        obj = get_object_or_404(visible_hearings(request.user, include_archived=True), pk=pk)
        obj.is_archived = not obj.is_archived
        obj.save(update_fields=["is_archived", "updated_at"])
        record(request, Action.ARCHIVE if obj.is_archived else Action.RESTORE, obj)
        return redirect("cases:legalcase_detail", pk=obj.legal_case_id)
