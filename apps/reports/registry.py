from dataclasses import dataclass, field

from . import builders


@dataclass
class Spec:
    slug: str
    title: str
    module: str                 # وحدة صلاحيات الطباعة/التصدير
    builder: callable
    needs_object: bool = False
    require: tuple = ()         # صلاحيات عرض إضافية
    fields: tuple = ()          # حقول التصفية في صفحة التقارير
    description: str = ""


REGISTRY = {s.slug: s for s in [
    Spec("client-card", "بطاقة معلومات الموكل", "clients", builders.client_card, True),
    Spec("case-file-card", "بطاقة الملف القضائي", "cases", builders.case_file_card, True),
    Spec("case-tracking", "تقرير تتبع القضية", "cases", builders.case_tracking, True),
    Spec("client-statement", "كشف حساب الموكل", "finance", builders.client_statement, True, require=("finance.view",)),
    Spec("cases-list", "كشف القضايا", "cases", builders.cases_list, fields=("date_from", "date_to", "status", "case_type", "stage", "court"),
         description="كل القضايا التي يحق لك رؤيتها مع التصفية."),
    Spec("hearings-report", "تقرير الجلسات", "hearings", builders.hearings_report, fields=("date_from", "date_to", "lawyer"),
         require=("hearings.view",), description="جلسات الفترة ونتائجها."),
    Spec("income-expense", "تقرير المداخيل والمصاريف", "reports", builders.income_expense, fields=("date_from", "date_to"),
         require=("finance.view",), description="المحصّل الفعلي والمصاريف والصافي حسب الفترة."),
    Spec("activity-report", "تقرير نشاط المكتب", "reports", builders.activity_report, fields=("date_from", "date_to"),
         description="ملخص نشاط الفترة بحسب ما يحق لك رؤيته."),
]}


def allowed_formats(user, spec):
    """الصيغ المتاحة: PDF بصلاحية الطباعة، وExcel/Word بصلاحية التصدير."""
    if not all(user.has_app_perm(p) for p in spec.require):
        return []
    out = []
    if user.has_app_perm(f"{spec.module}.print"):
        out.append("pdf")
    if user.has_app_perm(f"{spec.module}.export"):
        out += ["xlsx", "docx"]
    return out
