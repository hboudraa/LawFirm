from django.conf import settings
from django.urls import reverse


def office(request):
    """بيانات المكتب والقائمة الجانبية والصلاحيات المتاحة للقالب."""
    from apps.lawyers.models import OfficeSettings

    try:
        cfg = OfficeSettings.load()
        name, subtitle, has_logo, version = cfg.name, cfg.subtitle, bool(cfg.logo), int(cfg.updated_at.timestamp())
    except Exception:  # قبل تنفيذ الهجرات
        name, subtitle, has_logo, version = settings.OFFICE_NAME_DEFAULT, settings.OFFICE_NAME_AR_DEFAULT, False, 0

    user = getattr(request, "user", None)
    perms = user.get_app_perms() if user is not None and user.is_authenticated else set()
    perms_app = {code.replace(".", "_"): True for code in perms}

    nav = [{"label": "الرئيسية", "icon": "bi-house-door", "url": reverse("core:home"), "name": "core:home"}]
    if "clients.view" in perms:
        nav.append({"label": "الموكلون", "icon": "bi-people", "url": reverse("clients:list"), "prefix": "clients:"})
    if "cases.view" in perms:
        nav.append({"label": "الملفات والقضايا", "icon": "bi-briefcase", "url": reverse("cases:list"), "prefix": "cases:"})
    if "hearings.view" in perms:
        nav.append({"label": "الجلسات", "icon": "bi-calendar-event", "url": reverse("hearings:list"), "prefix": "hearings:"})
    if "documents.view" in perms:
        nav.append({"label": "الوثائق", "icon": "bi-folder2-open", "url": reverse("documents:list"), "prefix": "documents:"})
    if "tasks.view" in perms:
        nav.append({"label": "المهام", "icon": "bi-check2-square", "url": reverse("tasks:list"), "prefix": "tasks:"})
    if perms & {"clients.view", "cases.view", "documents.view", "tasks.view"}:
        nav.append({"label": "الأرشيف", "icon": "bi-archive", "url": reverse("core:archive"), "name": "core:archive"})
    if "finance.view" in perms:
        nav.append({"label": "الأتعاب", "icon": "bi-cash-coin", "url": reverse("finance:agreements"), "prefix": "finance:agree"})
    if "expenses.view" in perms:
        nav.append({"label": "المصاريف", "icon": "bi-receipt", "url": reverse("finance:expenses"), "prefix": "finance:expense"})
    if perms & {"reports.print", "reports.export", "cases.print", "cases.export", "hearings.print", "hearings.export"}:
        nav.append({"label": "التقارير", "icon": "bi-file-earmark-text", "url": reverse("reports:hub"), "prefix": "reports:"})
    if "backups.view" in perms:
        nav.append({"label": "النسخ الاحتياطي", "icon": "bi-hdd", "url": reverse("backups:list"), "prefix": "backups:"})
    if "audit.view" in perms:
        nav.append({"label": "سجل النشاطات", "icon": "bi-journal-text", "url": reverse("audit:list"), "prefix": "audit:"})
    if perms & {"users.view", "settings.view"}:
        nav.append({"label": "الإعدادات", "icon": "bi-gear", "url": reverse("core:settings"), "prefix": "core:settings"})

    return {
        "office_name": name,
        "office_subtitle": subtitle,
        "office_has_logo": has_logo,
        "office_logo_version": version,
        "perms_app": perms_app,
        "nav_items": nav,
    }
