from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from apps.audit.models import Action
from apps.audit.services import form_changes, record
from apps.cases.selectors import visible_case_files
from apps.core.mixins import AppPermissionRequiredMixin

from . import services
from .forms import DocumentEditForm, DocumentForm, MovementForm
from .models import DocStatus, DocumentMovement, MovementKind, Nature
from .selectors import overdue_documents, visible_documents


class DocumentListView(AppPermissionRequiredMixin, ListView):
    required_perm = "documents.view"
    template_name = "documents/list.html"
    paginate_by = 25

    def get_queryset(self):
        g = self.request.GET
        show_archived = g.get("archived") == "1"
        qs = visible_documents(self.request.user, include_archived=show_archived)
        if show_archived:
            qs = qs.filter(is_archived=True)
        q = g.get("q", "").strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(case_file__number__icontains=q) | Q(client__first_name__icontains=q)
                           | Q(client__last_name__icontains=q) | Q(client__org_name__icontains=q))
        if g.get("nature") in Nature.values:
            qs = qs.filter(nature=g["nature"])
        status = g.get("status")
        if status == "overdue":
            qs = qs.filter(pk__in=overdue_documents(self.request.user).values("pk"))
        elif status == "unreturned":
            qs = qs.exclude(status=DocStatus.RETURNED)
        elif status in DocStatus.values:
            qs = qs.filter(status=status)
        return qs.select_related("case_file", "client")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(natures=Nature.choices, statuses=DocStatus.choices)
        return ctx


class DocumentDetailView(AppPermissionRequiredMixin, DetailView):
    required_perm = "documents.view"
    template_name = "documents/detail.html"

    def get_queryset(self):
        return visible_documents(self.request.user, include_archived=True).select_related("case_file", "client", "received_by")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["movements"] = self.object.movements.select_related("recorded_by", "court")
        ctx["can_move"] = bool(services.allowed_kinds(self.object)) and not self.object.is_archived
        ctx["receipt_kinds"] = (MovementKind.RECEIVED, MovementKind.RETURNED_CLIENT)
        return ctx


class _FileScoped(AppPermissionRequiredMixin):
    """يتحقق من الصلاحية قبل البحث عن الملف، ثم يحصر الملف بما يراه المستخدم."""

    def dispatch(self, request, *args, **kwargs):
        self.case_file = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            self.case_file = get_object_or_404(visible_case_files(request.user), pk=kwargs["file_pk"])
        return super().dispatch(request, *args, **kwargs)


class DocumentCreateView(_FileScoped, CreateView):
    required_perm = "documents.add"
    form_class = DocumentForm
    template_name = "crud/form.html"

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["case_file"] = self.case_file
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=f"استلام وثيقة — الملف {self.case_file.number}",
                   cancel_url=reverse("cases:detail", args=[self.case_file.pk]))
        return ctx

    def form_valid(self, form):
        form.instance.case_file = self.case_file
        self.object = services.create_document(form.save(commit=False), self.request.user)
        record(self.request, Action.CREATE, self.object)
        messages.success(self.request, "تم تسجيل استلام الوثيقة. يمكنك طباعة وصل الاستلام من صفحتها.")
        return redirect("documents:detail", pk=self.object.pk)


class DocumentUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "documents.change"
    form_class = DocumentEditForm
    template_name = "crud/form.html"

    def get_queryset(self):
        return visible_documents(self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="تعديل بيانات الوثيقة", cancel_url=reverse("documents:detail", args=[self.object.pk]),
                   note="طبيعة الوثيقة وحالتها لا تُعدَّلان هنا: الحالة تتغير بتسجيل الحركات فقط.")
        return ctx

    def form_valid(self, form):
        changes = form_changes(form)
        response = super().form_valid(form)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        return response

    def get_success_url(self):
        return reverse("documents:detail", args=[self.object.pk])


class MovementCreateView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "documents.change"
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.document = None
        if request.user.is_authenticated:
            if not request.user.has_app_perm(self.required_perm):
                raise PermissionDenied
            self.document = get_object_or_404(visible_documents(request.user), pk=kwargs["pk"])
            if not services.allowed_kinds(self.document):
                messages.info(request, "لا حركات متاحة: الوثيقة أُعيدت للموكل.")
                return redirect("documents:detail", pk=self.document.pk)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            title=f"تسجيل حركة: {self.document.name}",
            form=kwargs.get("form") or MovementForm(document=self.document),
            cancel_url=reverse("documents:detail", args=[self.document.pk]),
            note=f"الحالة الحالية: {self.document.get_status_display()}.",
        )
        return ctx

    def post(self, request, *args, **kwargs):
        form = MovementForm(request.POST, document=self.document)
        if form.is_valid():
            d = form.cleaned_data
            try:
                movement = services.register_movement(self.document, d["kind"], d["movement_date"], request.user,
                                                      d["notes"], d["court"])
            except ValidationError as exc:
                form.add_error(None, exc.messages[0])
            else:
                record(request, Action.CREATE, movement, {"kind": ["", movement.kind]})
                if movement.receipt_number:
                    messages.success(request, f"تم التسجيل. رقم الوصل: {movement.receipt_number}.")
                else:
                    messages.success(request, "تم تسجيل الحركة.")
                return redirect("documents:detail", pk=self.document.pk)
        return self.render_to_response(self.get_context_data(form=form))


class ReceiptView(AppPermissionRequiredMixin, TemplateView):
    """وصل استلام أو إرجاع قابل للطباعة من المتصفح (PDF مخصص في مرحلة التقارير)."""

    required_perm = "documents.print"
    template_name = "documents/receipt.html"

    def get_context_data(self, **kwargs):
        from apps.lawyers.models import LawyerProfile, OfficeSettings

        ctx = super().get_context_data(**kwargs)
        movement = get_object_or_404(
            DocumentMovement.objects.select_related("document__client", "document__case_file", "recorded_by"),
            pk=self.kwargs["pk"], document__in=visible_documents(self.request.user, include_archived=True),
            kind__in=[MovementKind.RECEIVED, MovementKind.RETURNED_CLIENT],
        )
        record(self.request, Action.PRINT, movement.document, {"receipt": ["", movement.receipt_number]})
        office = OfficeSettings.load()
        ctx.update(movement=movement, document=movement.document, office=office,
                   lawyer=LawyerProfile.load(), is_return=movement.kind == MovementKind.RETURNED_CLIENT,
                   logo_src=reverse("lawyers:logo") if office.logo else "")
        return ctx

    def render_to_response(self, context, **kwargs):
        if self.request.GET.get("pdf"):
            from apps.reports.renderers import pdf_response

            return pdf_response(self.request, self.template_name, context, f"receipt-{context['movement'].receipt_number}")
        return super().render_to_response(context, **kwargs)


class DocumentFileView(AppPermissionRequiredMixin, View):
    required_perm = "documents.view"

    def get(self, request, pk):
        doc = get_object_or_404(visible_documents(request.user, include_archived=True), pk=pk)
        if not doc.file:
            raise Http404
        record(request, Action.EXPORT, doc, {"file": [doc.file.name, ""]})
        ext = doc.file.name[doc.file.name.rfind("."):]
        return FileResponse(doc.file.open("rb"), as_attachment=True, filename=f"document-{doc.pk}{ext}",
                            headers={"X-Content-Type-Options": "nosniff"})


class DocumentArchiveView(AppPermissionRequiredMixin, View):
    required_perm = "documents.delete"

    def post(self, request, pk):
        doc = get_object_or_404(visible_documents(request.user, include_archived=True), pk=pk)
        if not doc.is_archived and doc.status != DocStatus.RETURNED:
            messages.error(request, "لا تُؤرشف وثيقة لم تُعَد بعد إلى الموكل.")
            return redirect("documents:detail", pk=doc.pk)
        doc.is_archived = not doc.is_archived
        doc.save(update_fields=["is_archived", "updated_at"])
        record(request, Action.ARCHIVE if doc.is_archived else Action.RESTORE, doc)
        return redirect("documents:detail", pk=doc.pk)
