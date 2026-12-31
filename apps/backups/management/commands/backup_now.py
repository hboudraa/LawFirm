from django.core.management.base import BaseCommand, CommandError

from apps.audit.models import Action
from apps.audit.services import record
from apps.backups import service
from apps.backups.models import BackupRecord


class Command(BaseCommand):
    help = "ينشئ نسخة احتياطية مشفّرة، ويتحقق منها، ويطبّق سياسة الاحتفاظ. للجدولة اليومية."

    def add_arguments(self, parser):
        parser.add_argument("--note", default="")
        parser.add_argument("--no-verify", action="store_true")
        parser.add_argument("--no-prune", action="store_true")

    def handle(self, *args, **opts):
        try:
            rec = service.create_backup(BackupRecord.Kind.SCHEDULED, note=opts["note"])
            self.stdout.write(f"تم إنشاء {rec.filename} ({rec.size_bytes:,} بايت) — النسخة الثانية: {rec.get_copy_status_display()}")
            if rec.copy_status == BackupRecord.CopyStatus.FAILED:
                raise CommandError("نُشئت النسخة لكن فشل نسخها إلى الموقع الثاني.")
            if not opts["no_verify"]:
                service.verify_record(rec)
                self.stdout.write("تم التحقق من سلامة النسخة.")
            if not opts["no_prune"]:
                removed = service.prune_backups()
                if removed:
                    self.stdout.write(f"حُذف وفق سياسة الاحتفاظ: {len(removed)}")
            record(None, Action.BACKUP, rec, {"kind": ["", "scheduled"]}, username="system")
        except (service.BackupError, Exception) as exc:  # noqa: BLE001
            if isinstance(exc, CommandError):
                raise
            raise CommandError(f"فشل النسخ الاحتياطي: {exc}") from exc
