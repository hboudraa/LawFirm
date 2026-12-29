"""بنية بيانات موحّدة للمستندات: يبنيها builder واحد وتُصيَّر إلى PDF وExcel وWord."""
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from django.utils import timezone


@dataclass
class Section:
    title: str
    kv: list = field(default_factory=list)          # [(label, value)]
    headers: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    totals: list = field(default_factory=list)      # [(label, value)] تُعرض تحت الجدول
    empty_text: str = "لا بيانات."


@dataclass
class Report:
    slug: str
    title: str
    subtitle: str = ""
    meta: list = field(default_factory=list)        # [(label, value)] في رأس المستند
    sections: list = field(default_factory=list)
    landscape: bool = False

    @property
    def filename(self):
        return f"{self.slug}-{timezone.localdate():%Y%m%d}"


NBSP = "\u00a0"


def fmt(value):
    """تنسيق عرض موحّد (PDF/Word): تواريخ جزائرية وأرقام بفاصل آلاف."""
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "نعم" if value else "لا"
    if isinstance(value, datetime):
        return timezone.localtime(value).strftime("%d/%m/%Y %H:%M") if timezone.is_aware(value) else value.strftime("%d/%m/%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, Decimal):
        return f"{value:,.2f}".replace(",", NBSP)  # NBSP يحفظ ترتيب الأرقام داخل النص العربي (RTL)
    return str(value)
