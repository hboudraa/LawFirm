import logging
import time
from datetime import datetime, timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

logger = logging.getLogger("anie.backup")


def next_run(now, at):
    """أقرب موعد يومي HH:MM بعد now (التوقيت المحلي). now وات كلاهما بلا tzinfo أو كلاهما معه."""
    hour, minute = (int(x) for x in at.split(":"))
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return candidate if candidate > now else candidate + timedelta(days=1)


class Command(BaseCommand):
    help = "حلقة جدولة بسيطة: تشغّل backup_now يومياً في الوقت المحدد (لحاوية Docker). الفشل يُسجَّل ويُعاد غداً."

    def add_arguments(self, parser):
        parser.add_argument("--at", default="02:30", help="وقت التشغيل اليومي HH:MM بتوقيت الجزائر")
        parser.add_argument("--once", action="store_true", help="شغّل الآن مرة واحدة ثم اخرج (للاختبار)")

    def handle(self, *args, **opts):
        try:
            next_run(datetime.now(), opts["at"])
        except ValueError as exc:
            raise CommandError("صيغة --at يجب أن تكون HH:MM") from exc
        if opts["once"]:
            call_command("backup_now")
            return
        self.stdout.write(f"جدولة النسخ الاحتياطي يومياً عند {opts['at']}")
        while True:
            now = timezone.localtime().replace(tzinfo=None)
            target = next_run(now, opts["at"])
            time.sleep(max(1, (target - now).total_seconds()))
            try:
                call_command("backup_now")
                logger.info("نسخة احتياطية مجدولة ناجحة")
            except Exception:  # noqa: BLE001
                logger.exception("فشلت النسخة الاحتياطية المجدولة؛ ستُعاد في الموعد التالي")
