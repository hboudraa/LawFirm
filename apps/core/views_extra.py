from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView

from .search import search


class SearchView(LoginRequiredMixin, TemplateView):
    template_name = "core/search.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        q = self.request.GET.get("q", "").strip()
        ctx.update(q=q, sections=search(self.request.user, q), too_short=bool(q) and len(q) < 2)
        return ctx


class ArchiveView(LoginRequiredMixin, TemplateView):
    template_name = "core/archive.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            perms = {"clients.view", "cases.view", "documents.view", "tasks.view"}
            if not perms & request.user.get_app_perms():
                from django.core.exceptions import PermissionDenied
                raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        from apps.cases.models import FileStatus
        from apps.cases.selectors import visible_case_files
        from apps.clients.selectors import visible_clients
        from apps.documents.selectors import visible_documents
        from apps.tasks.selectors import visible_tasks

        from .search import tokens_q

        ctx = super().get_context_data(**kwargs)
        u, q = self.request.user, self.request.GET.get("q", "").strip()
        sections = {}
        if u.has_app_perm("cases.view"):
            archived = visible_case_files(u, include_archived=True).filter(is_archived=True)
            if q:
                archived = archived.filter(number__icontains=q)
            sections["files"] = archived.prefetch_related("clients")[:50]
            sections["closed_files"] = visible_case_files(u).filter(status=FileStatus.CLOSED)[:50]
        if u.has_app_perm("clients.view"):
            archived = visible_clients(u, include_archived=True).filter(is_archived=True)
            if q:
                archived = archived.filter(tokens_q(["first_name", "last_name", "org_name"], q))
            sections["clients"] = archived[:50]
            inactive = visible_clients(u).exclude(case_files__status=FileStatus.OPEN, case_files__is_archived=False)
            sections["inactive_clients"] = inactive.distinct()[:50]
        if u.has_app_perm("documents.view"):
            archived = visible_documents(u, include_archived=True).filter(is_archived=True)
            if q:
                archived = archived.filter(tokens_q(["name"], q))
            sections["documents"] = archived.select_related("client", "case_file")[:50]
        if u.has_app_perm("tasks.view"):
            archived = visible_tasks(u, include_archived=True).filter(is_archived=True)
            if q:
                archived = archived.filter(tokens_q(["title"], q))
            sections["tasks"] = archived[:50]
        ctx.update(sections=sections, q=q)
        return ctx
