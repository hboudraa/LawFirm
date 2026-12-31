from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.audit.models import Action
from apps.audit.services import record
from apps.backups import service


class Command(BaseCommand):
    help = "يستعيد نسخة احتياطية: يستبدل قاعدة البيانات والمرفقات الحالية. أوقف التطبيق قبل التنفيذ."

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--yes", action="store_true", help="تأكيد صريح: ستُستبدل بيانات النظام الحالية.")
        parser.add_argument("--no-pre-backup", action="store_true", help="لا تنشئ نسخة أمان قبل الاستعادة (غير مستحسن).")

    def handle(self, *args, **opts):
        path = Path(opts["path"])
        if not path.is_file():
            raise CommandError("الملف غير موجود.")
        if not opts["yes"]:
            raise CommandError("هذا الأمر يستبدل قاعدة البيانات والمرفقات الحالية. أعد التشغيل مع --yes بعد إيقاف التطبيق.")
        try:
            result = service.restore_backup(path, pre_backup=not opts["no_pre_backup"])
        except service.BackupError as exc:
            raise CommandError(str(exc)) from exc
        record(None, Action.BACKUP_RESTORE, None, {"file": ["", path.name]}, username="system")
        self.stdout.write(self.style.SUCCESS("تمت الاستعادة."))
        if result["safety_backup"]:
            self.stdout.write(f"نسخة الأمان قبل الاستعادة: {result['safety_backup']}")
        if result["old_media_dir"]:
            self.stdout.write(f"المرفقات السابقة حُفظت في: {result['old_media_dir']} (احذفها يدوياً بعد التأكد).")
