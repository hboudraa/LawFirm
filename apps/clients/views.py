from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.audit.models import Action
from apps.audit.services import form_changes, record
from apps.core.mixins import AppPermissionRequiredMixin

from . import geo as dz_geo
from .forms import ClientForm
from .models import Client, ClientType
from .selectors import search_clients, visible_clients


class ClientListView(AppPermissionRequiredMixin, ListView):
    required_perm = "clients.view"
    template_name = "clients/list.html"
    paginate_by = 25

    def get_queryset(self):
        show_archived = self.request.GET.get("archived") == "1"
        qs = visible_clients(self.request.user, include_archived=show_archived)
        if show_archived:
            qs = qs.filter(is_archived=True)
        qs = search_clients(qs, self.request.GET.get("q"))
        ctype = self.request.GET.get("type")
        if ctype in ClientType.values:
            qs = qs.filter(client_type=ctype)
        wilaya = self.request.GET.get("wilaya", "").strip()
        if wilaya:
            qs = qs.filter(wilaya=wilaya)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["types"] = ClientType.choices
        ctx["wilaya_choices"] = dz_geo.wilaya_choices(include_empty=True)
        return ctx


class ClientDetailView(AppPermissionRequiredMixin, DetailView):
    required_perm = "clients.view"
    template_name = "clients/detail.html"

    def get_queryset(self):
        return visible_clients(self.request.user, include_archived=True)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from apps.cases.selectors import visible_case_files
        ctx["case_files"] = visible_case_files(self.request.user).filter(clients=self.object)
        if self.request.user.has_app_perm("finance.view"):
            from apps.finance.selectors import visible_agreements
            ctx["client_agreements"] = visible_agreements(self.request.user).filter(client=self.object)
        if self.request.user.has_app_perm("documents.view"):
            from apps.documents.selectors import visible_documents
            ctx["documents_of_client"] = visible_documents(self.request.user).filter(client=self.object)
        return ctx


class ClientCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "clients.add"
    form_class = ClientForm
    template_name = "crud/form.html"
    extra_context = {"title": "موكل جديد"}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("clients:list")
        return ctx

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record(self.request, Action.CREATE, self.object)
        messages.success(self.request, f"تم تسجيل الموكل برقم {self.object.number}.")
        return response

    def get_success_url(self):
        return reverse("clients:detail", args=[self.object.pk])


class ClientUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "clients.change"
    form_class = ClientForm
    template_name = "crud/form.html"

    def get_queryset(self):
        return visible_clients(self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=f"تعديل الموكل {self.object.number}", cancel_url=reverse("clients:detail", args=[self.object.pk]))
        return ctx

    def form_valid(self, form):
        changes = form_changes(form)
        response = super().form_valid(form)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        messages.success(self.request, "تم حفظ التعديلات.")
        return response

    def get_success_url(self):
        return reverse("clients:detail", args=[self.object.pk])


class ClientArchiveView(AppPermissionRequiredMixin, View):
    required_perm = "clients.delete"

    def post(self, request, pk):
        client = get_object_or_404(visible_clients(request.user, include_archived=True), pk=pk)
        client.is_archived = not client.is_archived
        client.save(update_fields=["is_archived", "updated_at"])
        record(request, Action.ARCHIVE if client.is_archived else Action.RESTORE, client)
        messages.success(request, "تمت أرشفة الموكل." if client.is_archived else "تم استرجاع الموكل.")
        return redirect("clients:detail", pk=client.pk)


class WilayaDairasView(AppPermissionRequiredMixin, View):
    required_perm = "clients.view"

    def get(self, request):
        wilaya = (request.GET.get("wilaya") or "").strip()
        daira = (request.GET.get("daira") or "").strip()
        dairas = [{"code": d.code, "name": d.name_ar} for d in dz_geo.geo.get_dairas(wilaya)] if wilaya else []
        if daira:
            communes = [{"code": c.code, "name": c.name_ar} for c in dz_geo.geo.get_communes_by_daira(daira)]
        elif wilaya:
            communes = [{"code": c.code, "name": c.name_ar} for c in dz_geo.geo.get_communes(wilaya)]
        else:
            communes = []
        return JsonResponse({"dairas": dairas, "communes": communes})
