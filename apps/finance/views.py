from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import F, Q, Sum
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView
from django.http import JsonResponse
from django.views import View

from apps.audit.models import Action
from apps.audit.services import form_changes, record
from apps.cases.selectors import visible_case_files
from apps.core.mixins import AppPermissionRequiredMixin

from . import services
from .forms import ExpenseForm, FeeAgreementForm, PaymentForm, ReasonForm, ReportFilterForm
from .models import Expense, ExpenseCategory, FeeAgreement, Payment, Receipt, ZERO
from .selectors import summary, visible_agreements, visible_expenses, visible_payments


class AgreementListView(AppPermissionRequiredMixin, ListView):
    required_perm = "finance.view"
    template_name = "finance/agreement_list.html"
    paginate_by = 25

    def get_queryset(self):
        from django.utils import timezone

        g = self.request.GET
        qs = visible_agreements(self.request.user)
        q = g.get("q", "").strip()
        if q:
            qs = qs.filter(Q(case_file__number__icontains=q) | Q(client__first_name__icontains=q)
                           | Q(client__last_name__icontains=q) | Q(client__org_name__icontains=q)
                           | Q(client__number__icontains=q))
        status = g.get("status")
        if status == "unpaid":
            qs = qs.filter(remaining_total__gt=0)
        elif status == "settled":
            qs = qs.filter(remaining_total__lte=0)
        elif status == "late":
            qs = qs.filter(remaining_total__gt=0, due_on__lt=timezone.localdate())
        return qs.order_by("-agreed_on", "-created_at")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        rows = list(self.object_list.values_list("agreed_amount", "paid_total"))
        agreed, paid = sum((r[0] for r in rows), ZERO), sum((r[1] for r in rows), ZERO)
        ctx["totals"] = {"agreed": agreed, "paid": paid, "remaining": agreed - paid}
        return ctx


class FileClientsView(AppPermissionRequiredMixin, View):
    required_perm = "finance.add"

    def get(self, request, *args, **kwargs):
        case_file = get_object_or_404(visible_case_files(request.user), pk=kwargs["file_pk"])
        clients = [{"id": str(c.pk), "name": c.display_name} for c in case_file.clients.order_by("last_name", "first_name", "org_name")]
        return JsonResponse({"clients": clients})


class AgreementCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "finance.add"
    form_class = FeeAgreementForm
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.case_file = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            file_pk = kwargs.get("file_pk")
            if file_pk:
                self.case_file = get_object_or_404(visible_case_files(request.user), pk=file_pk)
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["case_file"] = self.case_file
        kw["user"] = self.request.user
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cancel = reverse("cases:detail", args=[self.case_file.pk]) if self.case_file else reverse("finance:agreements")
        title = f"إضافة اتفاق أتعاب — ملف {self.case_file.number}" if self.case_file else "إضافة اتفاق أتعاب جديد"
        ctx.update(title=title, cancel_url=cancel)
        return ctx

    def form_valid(self, form):
        case_file = self.case_file or form.cleaned_data["case_file"]
        client = form.cleaned_data["client"]
        if FeeAgreement.objects.filter(case_file=case_file, client=client).exists():
            form.add_error("client", "يوجد اتفاق أتعاب لهذا الموكل في هذا الملف.")
            return self.form_invalid(form)
        form.instance.case_file = case_file
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record(self.request, Action.CREATE, self.object)
        messages.success(self.request, "تم تسجيل اتفاق الأتعاب.")
        return response

    def get_success_url(self):
        return reverse("finance:agreement", args=[self.object.pk])


class AgreementDetailView(AppPermissionRequiredMixin, DetailView):
    required_perm = "finance.view"
    template_name = "finance/agreement_detail.html"

    def get_queryset(self):
        return visible_agreements(self.request.user, include_archived=True)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["payments"] = self.object.payments.select_related("method", "recorded_by", "receipt", "reversal")
        ctx["legal_cases"] = self.object.case_file.legal_cases.filter(is_archived=False)
        return ctx


class AgreementUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "finance.change"
    form_class = FeeAgreementForm
    template_name = "crud/form.html"

    def get_queryset(self):
        return visible_agreements(self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="تعديل اتفاق الأتعاب", cancel_url=reverse("finance:agreement", args=[self.object.pk]))
        return ctx

    def form_valid(self, form):
        if "agreed_amount" in form.changed_data:
            try:
                services.update_agreement_amount_check(form.instance, form.cleaned_data["agreed_amount"])
            except ValidationError as exc:
                form.add_error("agreed_amount", exc.messages[0])
                return self.form_invalid(form)
        changes = form_changes(form)
        response = super().form_valid(form)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        return response

    def get_success_url(self):
        return reverse("finance:agreement", args=[self.object.pk])


class PaymentCreateView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "finance.add"
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.agreement = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            self.agreement = get_object_or_404(visible_agreements(request.user), pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        from django.utils.html import format_html

        from apps.core.templatetags.money import _format_number

        ctx = super().get_context_data(**kwargs)
        ctx.update(
            title=f"تسجيل دفعة — {self.agreement}",
            form=kwargs.get("form") or PaymentForm(user=self.request.user),
            cancel_url=reverse("finance:agreement", args=[self.agreement.pk]),
            note=format_html(
                'المتفق عليه: <span dir="ltr">{} د.ج</span> — المحصّل: <span dir="ltr">{} د.ج</span> — المتبقي: <span dir="ltr">{} د.ج</span>',
                _format_number(self.agreement.agreed_amount),
                _format_number(self.agreement.paid_total),
                _format_number(self.agreement.remaining_total),
            ),
        )
        return ctx

    def post(self, request, *args, **kwargs):
        form = PaymentForm(request.POST, user=request.user)
        if form.is_valid():
            d = form.cleaned_data
            try:
                payment = services.register_payment(
                    self.agreement, d["amount"], d["paid_on"], d["method"], request.user, d["reference"], d["notes"],
                    allow_overpay=bool(d.get("allow_overpay")) and form.can_overpay,
                    overpay_reason=d.get("overpay_reason", "") if form.can_overpay else "",
                )
            except ValidationError as exc:
                form.add_error(None, exc.messages[0])
            else:
                record(request, Action.CREATE, payment, {"amount": ["", str(payment.amount)],
                                                         "receipt": ["", payment.receipt.number]})
                messages.success(request, f"تم تسجيل الدفعة. رقم الوصل: {payment.receipt.number}.")
                return redirect("finance:agreement", pk=self.agreement.pk)
        return self.render_to_response(self.get_context_data(form=form))


class PaymentReverseView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "finance.delete"
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.payment = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            self.payment = get_object_or_404(visible_payments(request.user), pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="إلغاء دفعة (عكس موثق)", form=kwargs.get("form") or ReasonForm(),
                   cancel_url=reverse("finance:agreement", args=[self.payment.agreement_id]),
                   note="لا تُحذف الدفعة: يبقى سجلها ووصلها ويظهر أنها ملغاة، ويرتفع المتبقي بمقدارها.")
        return ctx

    def post(self, request, *args, **kwargs):
        form = ReasonForm(request.POST)
        if form.is_valid():
            try:
                reversal = services.reverse_payment(self.payment, form.cleaned_data["reason"], request.user)
            except ValidationError as exc:
                form.add_error(None, exc.messages[0])
            else:
                record(request, Action.ARCHIVE, self.payment, {"reversal_reason": ["", reversal.reason]})
                messages.success(request, "تم إلغاء الدفعة وتوثيق السبب.")
                return redirect("finance:agreement", pk=self.payment.agreement_id)
        return self.render_to_response(self.get_context_data(form=form))


class ReceiptView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "finance.print"
    template_name = "finance/receipt.html"

    def get_context_data(self, **kwargs):
        from apps.lawyers.models import LawyerProfile, OfficeSettings

        ctx = super().get_context_data(**kwargs)
        payment = get_object_or_404(
            visible_payments(self.request.user).select_related(
                "agreement__client", "agreement__case_file", "method", "recorded_by", "receipt"),
            pk=self.kwargs["pk"])
        Receipt.objects.filter(pk=payment.receipt.pk).update(printed_count=F("printed_count") + 1)
        record(self.request, Action.PRINT, payment, {"receipt": ["", payment.receipt.number]})
        office = OfficeSettings.load()
        ctx.update(payment=payment, receipt=payment.receipt, agreement=payment.agreement, office=office,
                   lawyer=LawyerProfile.load(), reversal=getattr(payment, "reversal", None),
                   legal_cases=payment.agreement.case_file.legal_cases.filter(is_archived=False),
                   logo_src=reverse("lawyers:logo") if office.logo else "")
        return ctx

    def render_to_response(self, context, **kwargs):
        if self.request.GET.get("pdf"):
            from apps.reports.renderers import pdf_response

            return pdf_response(self.request, self.template_name, context, f"receipt-{context['receipt'].number}")
        return super().render_to_response(context, **kwargs)


# ---------------- المصاريف ----------------
class ExpenseListView(AppPermissionRequiredMixin, ListView):
    required_perm = "expenses.view"
    template_name = "finance/expense_list.html"
    paginate_by = 30

    def get_queryset(self):
        g = self.request.GET
        qs = visible_expenses(self.request.user).select_related("category", "case_file", "voided_by")
        if g.get("category"):
            qs = qs.filter(category_id=g["category"])
        if g.get("from"):
            qs = qs.filter(expense_date__gte=g["from"])
        if g.get("to"):
            qs = qs.filter(expense_date__lte=g["to"])
        if g.get("q"):
            qs = qs.filter(Q(description__icontains=g["q"]) | Q(case_file__number__icontains=g["q"]))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["total"] = self.object_list.filter(voided_at__isnull=True).aggregate(s=Sum("amount", default=ZERO))["s"]
        ctx["categories"] = ExpenseCategory.objects.filter(is_active=True)
        return ctx


class ExpenseCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "expenses.add"
    form_class = ExpenseForm
    template_name = "crud/form.html"

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["user"] = self.request.user
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="مصروف جديد", cancel_url=reverse("finance:expenses"))
        return ctx

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record(self.request, Action.CREATE, self.object, {"amount": ["", str(self.object.amount)]})
        messages.success(self.request, "تم تسجيل المصروف.")
        return response

    def get_success_url(self):
        return reverse("finance:expenses")


class ExpenseVoidView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "expenses.delete"
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.expense = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            self.expense = get_object_or_404(visible_expenses(request.user), pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="إلغاء مصروف", form=kwargs.get("form") or ReasonForm(), cancel_url=reverse("finance:expenses"),
                   note="لا يُحذف المصروف: يبقى سجله مع سبب الإلغاء ويُستثنى من المجاميع.")
        return ctx

    def post(self, request, *args, **kwargs):
        form = ReasonForm(request.POST)
        if form.is_valid():
            try:
                services.void_expense(self.expense, form.cleaned_data["reason"], request.user)
            except ValidationError as exc:
                form.add_error(None, exc.messages[0])
            else:
                record(request, Action.ARCHIVE, self.expense, {"void_reason": ["", form.cleaned_data["reason"]]})
                messages.success(request, "تم إلغاء المصروف.")
                return redirect("finance:expenses")
        return self.render_to_response(self.get_context_data(form=form))


class ReportView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "reports.view"
    template_name = "finance/report.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.has_app_perm("reports.view") \
                and not request.user.has_app_perm("finance.view"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        form = ReportFilterForm(self.request.GET or None)
        d = form.cleaned_data if form.is_valid() else {}
        ctx.update(form=form, report=summary(self.request.user, d.get("date_from"), d.get("date_to")))
        return ctx
