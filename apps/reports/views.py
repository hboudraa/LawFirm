from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.views import View
from django.views.generic import TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin

from apps.audit.models import Action
from apps.audit.services import record

from . import renderers
from .registry import REGISTRY, allowed_formats

MIME = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class ReportDownloadView(LoginRequiredMixin, View):
    def get(self, request, slug, fmt, pk=None):
        spec = REGISTRY.get(slug)
        if spec is None or fmt not in MIME or (spec.needs_object and pk is None):
            raise Http404
        if fmt not in allowed_formats(request.user, spec):
            raise PermissionDenied
        report = spec.builder(request.user, request.GET, pk)
        render = {"pdf": renderers.to_pdf, "xlsx": renderers.to_xlsx, "docx": renderers.to_docx}[fmt]
        content = render(report, request.user)
        record(request, Action.PRINT if fmt == "pdf" else Action.EXPORT, None,
               {"report": ["", report.title], "format": ["", fmt], "object": ["", str(pk or "")]})
        resp = HttpResponse(content, content_type=MIME[fmt])
        disposition = "inline" if fmt == "pdf" else "attachment"
        resp["Content-Disposition"] = f'{disposition}; filename="{report.filename}.{fmt}"'
        resp["X-Content-Type-Options"] = "nosniff"
        return resp


class ReportHubView(LoginRequiredMixin, TemplateView):
    template_name = "reports/hub.html"

    def get_context_data(self, **kwargs):
        from django.contrib.auth import get_user_model

        from apps.cases.models import CaseStage, CaseType, Court

        ctx = super().get_context_data(**kwargs)
        items = [(s, allowed_formats(self.request.user, s)) for s in REGISTRY.values() if not s.needs_object]
        ctx["items"] = [{"spec": s, "formats": f} for s, f in items if f]
        ctx.update(case_types=CaseType.objects.all(), stages=CaseStage.objects.all(), courts=Court.objects.all(),
                   users=get_user_model().objects.filter(is_active=True))
        if not ctx["items"]:
            raise PermissionDenied
        return ctx
