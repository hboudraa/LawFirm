from django.core.management.base import BaseCommand

from apps.backups import service


class Command(BaseCommand):
    help = "يحذف النسخ الاحتياطية الأقدم من مدة الاحتفاظ، ويُبقي دائماً أحدث عدد أدنى من النسخ السليمة."

    def handle(self, *args, **opts):
        removed = service.prune_backups()
        self.stdout.write(f"حُذف {len(removed)} نسخة قديمة." if removed else "لا شيء للحذف.")
