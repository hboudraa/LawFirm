from django.core.paginator import Paginator
from django.views.generic import TemplateView

from apps.core.mixins import AppPermissionRequiredMixin

from .models import Action, AuditLog


class AuditListView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "audit.view"
    template_name = "audit/list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        qs = AuditLog.objects.select_related("user")
        action = self.request.GET.get("action", "")
        q = self.request.GET.get("q", "").strip()
        if action in Action.values:
            qs = qs.filter(action=action)
        if q:
            qs = qs.filter(username__icontains=q) | qs.filter(object_repr__icontains=q)
        page = Paginator(qs, 50).get_page(self.request.GET.get("page"))
        ctx.update(page=page, actions=Action.choices, action=action, q=q)
        return ctx
