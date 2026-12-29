"""سجل الوحدات والإجراءات لنظام الصلاحيات (RBAC). الرمز الكامل: <module>.<action>"""

MODULES = [
    ("users", "المستخدمون والأدوار"),
    ("settings", "إعدادات المكتب"),
    ("clients", "الموكلون"),
    ("cases", "الملفات والقضايا"),
    ("hearings", "الجلسات"),
    ("documents", "الوثائق"),
    ("finance", "الأتعاب والمدفوعات"),
    ("expenses", "المصاريف"),
    ("tasks", "المهام"),
    ("reports", "التقارير"),
    ("audit", "سجل النشاطات"),
    ("backups", "النسخ الاحتياطي"),
]

ACTIONS = [
    ("view", "عرض"),
    ("add", "إضافة"),
    ("change", "تعديل"),
    ("delete", "حذف / أرشفة"),
    ("print", "طباعة"),
    ("export", "تصدير"),
]

# صلاحيات خاصة لا تنتمي إلى مصفوفة الإجراءات
CONFIDENTIAL = "cases.confidential"
OVERPAY = "finance.overpay"
EXTRA_PERMISSIONS = [(CONFIDENTIAL, "الاطلاع على الملفات السرية"), (OVERPAY, "السماح بدفعة تتجاوز المتبقي")]


def all_codenames():
    codes = {f"{m}.{a}" for m, _ in MODULES for a, _ in ACTIONS}
    codes.update(code for code, _ in EXTRA_PERMISSIONS)
    return codes


def build_matrix(granted):
    """يبني بنية العرض للمصفوفة: قائمة وحدات، لكل منها خلايا الإجراءات."""
    granted = set(granted)
    rows = []
    for module, label in MODULES:
        cells = [
            {"code": f"{module}.{a}", "label": al, "checked": f"{module}.{a}" in granted}
            for a, al in ACTIONS
        ]
        rows.append({"module": module, "label": label, "cells": cells})
    extras = [
        {"code": c, "label": l, "checked": c in granted} for c, l in EXTRA_PERMISSIONS
    ]
    return rows, extras
