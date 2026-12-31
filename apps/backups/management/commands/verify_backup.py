from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.backups import service


class Command(BaseCommand):
    help = "يتحقق من ملف نسخة احتياطية (فك التشفير، البصمات، سلامة قاعدة البيانات) دون أي تعديل."

    def add_arguments(self, parser):
        parser.add_argument("path")

    def handle(self, *args, **opts):
        path = Path(opts["path"])
        if not path.is_file():
            raise CommandError("الملف غير موجود.")
        try:
            m = service.verify_backup(path)
        except service.BackupError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f"سليمة. أُنشئت في {m['created_at']} — الملفات: {len(m['files'])} — القاعدة: {m['db_vendor']}")
