from django.contrib import messages
from django.db import transaction
from django.utils.decorators import method_decorator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import TemplateView

from apps.audit.models import Action
from apps.audit.services import record
from apps.core.mixins import AppPermissionRequiredMixin

from . import service
from .models import BackupRecord


class BackupListView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "backups.view"
    template_name = "backups/list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(records=BackupRecord.objects.select_related("created_by")[:100], health=service.health())
        return ctx


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class BackupCreateView(AppPermissionRequiredMixin, View):
    required_perm = "backups.add"

    def post(self, request):
        try:
            rec = service.create_backup(BackupRecord.Kind.MANUAL, request.user, request.POST.get("note", "")[:255])
            service.verify_record(rec)
        except service.BackupError as exc:
            messages.error(request, f"فشل النسخ الاحتياطي: {exc}")
        else:
            record(request, Action.BACKUP, rec, {"kind": ["", "manual"]})
            messages.success(request, f"تمت النسخة {rec.filename} والتحقق من سلامتها.")
        return redirect("backups:list")


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class BackupVerifyView(AppPermissionRequiredMixin, View):
    required_perm = "backups.change"

    def post(self, request, pk):
        rec = get_object_or_404(BackupRecord, pk=pk)
        try:
            service.verify_record(rec)
        except service.BackupError as exc:
            messages.error(request, f"النسخة غير سليمة: {exc}")
        else:
            messages.success(request, "النسخة سليمة.")
        return redirect("backups:list")


class BackupDownloadView(AppPermissionRequiredMixin, View):
    """تنزيل الملف المشفّر كما هو. لا تُقدَّم نسخة مفكوكة التشفير عبر الويب."""

    required_perm = "backups.export"

    def get(self, request, pk):
        rec = get_object_or_404(BackupRecord, pk=pk)
        path = service.backup_dir() / rec.filename
        if rec.status in (BackupRecord.Status.PRUNED, BackupRecord.Status.FAILED, BackupRecord.Status.RUNNING) or not path.is_file():
            raise Http404
        record(request, Action.EXPORT, rec, {"file": ["", rec.filename]})
        return FileResponse(open(path, "rb"), as_attachment=True, filename=rec.filename,
                            headers={"X-Content-Type-Options": "nosniff"})
