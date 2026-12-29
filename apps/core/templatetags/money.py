from decimal import Decimal

from django import template
from django.utils.html import format_html

register = template.Library()
NBSP = "\u00a0"  # مسافة لا تكسر ولا تقلب ترتيب الأرقام في سياق RTL


def _format_number(value):
    """1234.5 -> «1 234.50» بفاصل NBSP (نص رقمي فقط، دون العملة)."""
    value = Decimal(value).quantize(Decimal("0.01"))
    whole, frac = f"{value:.2f}".split(".")
    sign = "-" if whole.startswith("-") else ""
    whole = whole.lstrip("-")
    groups = []
    while whole:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    return f"{sign}{NBSP.join(groups)}.{frac}"


@register.filter
def money(value):
    """1234.5 -> «1 234.50 د.ج»"""
    if value in (None, ""):
        return "—"
    return f"{_format_number(value)} د.ج"


@register.filter
def money_html(value):
    """نفس تنسيق money مع عزل الأرقام بـ dir=ltr حتى لا تنعكس في صفحة RTL."""
    if value in (None, ""):
        return "—"
    return format_html('<span dir="ltr">{}</span> د.ج', _format_number(value))


@register.filter
def words(value):
    from apps.core.arabic_numbers import amount_to_arabic_words

    return amount_to_arabic_words(value)
