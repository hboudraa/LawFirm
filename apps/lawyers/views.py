from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from apps.audit.models import Action
from apps.audit.services import form_changes, record
from apps.core.mixins import AppPermissionRequiredMixin

from .forms import LawyerProfileForm, OfficeSettingsForm
from .models import LawyerProfile, OfficeSettings


class SingletonFormView(AppPermissionRequiredMixin, TemplateView):
    template_name = "crud/form.html"
    model = None
    form_class = None
    title = ""

    @property
    def required_perm(self):
        return "settings.change" if self.request.method == "POST" else "settings.view"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        form = kwargs.get("form") or self.form_class(instance=self.model.load())
        if not self.request.user.has_app_perm("settings.change"):
            for f in form.fields.values():
                f.disabled = True
        ctx.update(title=self.title, form=form, cancel_url=reverse("core:settings"),
                   readonly=not self.request.user.has_app_perm("settings.change"))
        return ctx

    def post(self, request, *args, **kwargs):
        instance = self.model.load()
        form = self.form_class(request.POST, request.FILES, instance=instance)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))
        changes = form_changes(form)
        form.save()
        record(request, Action.UPDATE, instance, changes)
        messages.success(request, "تم حفظ الإعدادات.")
        return redirect(request.path)


class OfficeSettingsView(SingletonFormView):
    model = OfficeSettings
    form_class = OfficeSettingsForm
    title = "بيانات المكتب"


class LawyerProfileView(SingletonFormView):
    model = LawyerProfile
    form_class = LawyerProfileForm
    title = "بيانات المحامي"


class _ImageView(AppPermissionRequiredMixin, View):
    """تقديم الصور الخاصة لأي مستخدم مسجل (الشعار يظهر في كل الصفحات)."""

    model = None
    field = None

    def get(self, request):
        f = getattr(self.model.load(), self.field)
        if not f:
            raise Http404
        return FileResponse(f.open("rb"), headers={"Cache-Control": "private, max-age=300"})


class LogoView(_ImageView):
    model, field = OfficeSettings, "logo"


class PhotoView(_ImageView):
    model, field = LawyerProfile, "photo"
