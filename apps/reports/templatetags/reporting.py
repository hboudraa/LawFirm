from django import template

from apps.reports.data import fmt as _fmt

register = template.Library()
register.filter("fmt", _fmt)
