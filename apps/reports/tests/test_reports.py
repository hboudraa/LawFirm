from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.core.testing import (make_agreement, make_case_file, make_client, make_document, make_hearing,
                               make_legal_case, make_party, make_payment, make_user)
from apps.finance import services as fin
from apps.finance.models import Expense, ExpenseCategory
from apps.reports import builders, renderers
from apps.reports.charts import dashboard_charts
from apps.reports.data import fmt
from apps.reports.registry import REGISTRY, allowed_formats

today = timezone.localdate
D = Decimal


def sec(report, title_part):
    return next(s for s in report.sections if title_part in s.title)


class FormatTests(TestCase):
    def test_fmt(self):
        self.assertEqual(fmt(None), "—")
        self.assertEqual(fmt(True), "نعم")
        self.assertEqual(fmt(D("1234567.5")), "1\u00a0234\u00a0567.50")
        self.assertEqual(fmt(today().replace(day=1)).count("/"), 2)


class BuilderTests(TestCase):
    def setUp(self):
        self.boss = make_user("boss", "manager")
        self.client_obj = make_client("أحمد", "بن علي", mobile_1="0550123456")
        self.f = make_case_file(self.client_obj, lead_lawyer=self.boss)
        self.lc = make_legal_case(self.f, "10/26")
        make_party(self.lc, side="client", name="أحمد بن علي", capacity="plaintiff")
        make_party(self.lc, name="الخصم")
        make_hearing(self.lc, 5, lawyer=self.boss)   # قادمة
        make_hearing(self.lc, -4, lawyer=self.boss)  # ماضية
        self.ag = make_agreement(self.f, "100000")
        self.p1 = make_payment(self.ag, "40000", self.boss)
        self.p2 = make_payment(self.ag, "5000", self.boss)
        fin.reverse_payment(self.p2, "خطأ", self.boss)
        make_document(self.f, self.boss, name="سند ملكية")

    def test_client_card_has_all_sections(self):
        r = builders.client_card(self.boss, {}, self.client_obj.pk)
        titles = [s.title for s in r.sections]
        self.assertEqual(titles, ["بيانات الموكل", "الملفات", "الأتعاب", "الوثائق"])
        self.assertIn(("الهاتف المحمول", "0550123456"), sec(r, "بيانات").kv)
        self.assertEqual(sec(r, "الأتعاب").rows[0][3], D("60000.00"))

    def test_statement_ignores_reversed_in_totals_but_lists_it(self):
        r = builders.client_statement(self.boss, {}, self.client_obj.pk)
        self.assertEqual(dict(sec(r, "الملخص").kv)["المحصّل فعلاً (د.ج)"], D("40000.00"))
        rows = sec(r, "الملف").rows
        self.assertEqual(len(rows), 2)
        self.assertTrue(any(str(x[4]).startswith("ملغاة") for x in rows))

    def test_case_file_card_and_tracking(self):
        card = builders.case_file_card(self.boss, {}, self.f.pk)
        self.assertEqual(len(sec(card, "القضايا").rows), 1)
        self.assertEqual(len(sec(card, "الأطراف").rows), 2)
        trk = builders.case_tracking(self.boss, {}, self.lc.pk)
        self.assertEqual([s.title for s in trk.sections][-1], "السجل الزمني")

    def test_cases_list_filters(self):
        make_legal_case(make_case_file(), "99/26")
        self.assertEqual(len(builders.cases_list(self.boss, {}).sections[0].rows), 2)
        self.assertEqual(len(builders.cases_list(self.boss, {"status": "closed"}).sections[0].rows), 0)
        rep = builders.cases_list(self.boss, {"court": str(self.lc.court_id), "date_from": "2000-01-01"})
        self.assertEqual(len(rep.sections[0].rows), 2)
        self.assertEqual(len(builders.cases_list(self.boss, {"date_from": "not-a-date"}).sections[0].rows), 2)

    def test_hearings_report_period_and_lawyer(self):
        make_hearing(self.lc, -60)   # خارج النافذة الافتراضية
        make_hearing(self.lc, 90)    # خارجها كذلك
        rows = builders.hearings_report(self.boss, {}).sections[0].rows
        self.assertEqual(len(rows), 2)
        other = make_user("o", "lead_lawyer")
        self.assertEqual(len(builders.hearings_report(self.boss, {"lawyer": str(other.pk)}).sections[0].rows), 0)
        wide = builders.hearings_report(self.boss, {"date_from": str(today() - timedelta(days=90)), "date_to": str(today() + timedelta(days=30))})
        self.assertEqual(len(wide.sections[0].rows), 3)

    def test_period_swaps_inverted_range(self):
        r = builders.hearings_report(self.boss, {"date_from": str(today() + timedelta(days=10)), "date_to": str(today() - timedelta(days=10))})
        self.assertEqual(len(r.sections[0].rows), 2)  # النطاق بعد التبديل (-10..+10) يضم الجلستين (-4 و+5)

    def test_income_expense_excludes_reversed_and_voided(self):
        e1 = Expense.objects.create(category=ExpenseCategory.objects.first(), amount=D("1000"), expense_date=today(), description="أ")
        e2 = Expense.objects.create(category=ExpenseCategory.objects.first(), amount=D("500"), expense_date=today(), description="ب")
        fin.void_expense(e2, "خطأ", self.boss)
        r = builders.income_expense(self.boss, {})
        kv = dict(sec(r, "الملخص").kv)
        self.assertEqual(kv["المحصّل في الفترة"], D("40000.00"))
        self.assertEqual(kv["المصاريف في الفترة"], D("1000.00"))
        self.assertEqual(kv["صافي الفترة"], D("39000.00"))
        self.assertEqual(len(sec(r, "المداخيل").rows), 1)
        self.assertEqual(len(sec(r, "المصاريف").rows), 1)
        self.assertIsNotNone(e1)

    def test_activity_report_counts(self):
        kv = dict(builders.activity_report(self.boss, {}).sections[0].kv)
        self.assertEqual(kv["موكلون جدد"], 1)
        self.assertEqual(kv["جلسات الفترة"], 1)  # الماضية فقط؛ القادمة خارج فترة النشاط
        self.assertEqual(kv["عدد الدفعات"], 1)
        self.assertEqual(kv["وثائق مستلمة"], 1)

    def test_activity_report_only_shows_permitted_modules(self):
        kv = dict(builders.activity_report(make_user("sec", "secretary"), {}).sections[0].kv)
        self.assertIn("موكلون جدد", kv)
        kv_acc = dict(builders.activity_report(make_user("acc", "accountant"), {}).sections[0].kv)
        self.assertNotIn("وثائق مستلمة", kv_acc)  # المحاسب لا يرى الوثائق


class RenderTests(TestCase):
    def setUp(self):
        self.boss = make_user("boss", "manager")
        self.c = make_client("سعيد", "مراد")
        self.f = make_case_file(self.c, lead_lawyer=self.boss)
        make_agreement(self.f, "2500.50")
        self.report = builders.client_statement(self.boss, {}, self.c.pk)

    def test_pdf(self):
        data = renderers.to_pdf(self.report, self.boss)
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertGreater(len(data), 5000)

    def test_xlsx_numeric_cells_and_rtl(self):
        from openpyxl import load_workbook

        wb = load_workbook(BytesIO(renderers.to_xlsx(self.report, self.boss)))
        ws = wb.active
        self.assertTrue(ws.sheet_view.rightToLeft)
        values = [c.value for row in ws.iter_rows() for c in row if c.value is not None]
        self.assertIn(2500.5, values)
        self.assertTrue(any(isinstance(v, str) and "سعيد" in v for v in values))

    def test_docx_text_and_bidi(self):
        from docx import Document

        doc = Document(BytesIO(renderers.to_docx(self.report, self.boss)))
        text = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("كشف حساب الموكل", text)
        self.assertIn("سعيد مراد", text)
        self.assertTrue(all("bidiVisual" in t._tbl.xml for t in doc.tables))
        self.assertTrue(all("<w:bidi/>" in p._p.xml for p in doc.paragraphs if p.text))

    def test_docx_amounts_are_ltr(self):
        """الأرقام في Word يجب أن تكون في runs باتجاه LTR حتى لا تُقلب (70000 -> 00007)."""
        from docx import Document
        from docx.oxml.ns import qn

        c = make_client("سعيد", "مراد")
        f = make_case_file(c, lead_lawyer=self.boss)
        make_agreement(f, "70000")
        rep = builders.client_statement(self.boss, {}, c.pk)
        doc = Document(BytesIO(renderers.to_docx(rep, self.boss)))
        runs = [r for p in doc.paragraphs for r in p.runs if "70" in r.text]
        runs += [r for t in doc.tables for row in t.rows for cell in row.cells
                 for p in cell.paragraphs for r in p.runs if "70" in r.text]
        self.assertTrue(runs)
        for run in runs:
            rtl = run._r.rPr.find(qn("w:rtl"))
            self.assertIsNotNone(rtl)
            self.assertEqual(rtl.get(qn("w:val")), "0")
        self.assertTrue(any("70\u00a0000.00" in r.text for r in runs))

    def test_every_report_renders_in_all_formats_even_when_empty(self):
        empty_boss = make_user("boss2", "manager")
        lc = make_legal_case(self.f, "5/26")
        for slug, spec in REGISTRY.items():
            obj = {"client-card": self.c.pk, "client-statement": self.c.pk, "case-file-card": self.f.pk,
                   "case-tracking": lc.pk}.get(slug)
            rep = spec.builder(empty_boss, {}, obj)
            for fn in (renderers.to_pdf, renderers.to_xlsx, renderers.to_docx):
                self.assertTrue(len(fn(rep, empty_boss)) > 1000, (slug, fn.__name__))

    def test_special_characters_do_not_break_rendering(self):
        c = make_client("<b>تجربة</b>", "&\"'")
        rep = builders.client_card(self.boss, {}, c.pk)
        self.assertTrue(renderers.to_pdf(rep, self.boss).startswith(b"%PDF"))
        renderers.to_xlsx(rep, self.boss)
        renderers.to_docx(rep, self.boss)

    def test_fetcher_blocks_network_and_path_traversal(self):
        f = renderers.make_fetcher()
        for url in ("http://evil.example/x.png", "file:///etc/passwd", "http://local/static/../../etc/passwd",
                    "https://local/static/css/app.css"):
            with self.assertRaises(Exception, msg=url):
                f.fetch(url)
        self.assertTrue(f.fetch("http://local/static/css/print.css").read())


class DownloadViewTests(TestCase):
    def setUp(self):
        self.boss = make_user("boss", "manager")
        self.lead = make_user("lead", "lead_lawyer")
        self.sec = make_user("sec", "secretary")
        self.acc = make_user("acc", "accountant")
        self.c = make_client("سعيد", "مراد")
        self.f = make_case_file(self.c, lead_lawyer=self.lead)
        self.lc = make_legal_case(self.f)
        make_agreement(self.f, "1000")

    def url(self, slug, fmt, pk=None):
        return reverse("reports:download_obj", args=[slug, pk, fmt]) if pk else reverse("reports:download", args=[slug, fmt])

    def test_content_types_and_audit(self):
        self.client.force_login(self.lead)
        r = self.client.get(self.url("client-card", "pdf", self.c.pk))
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "application/pdf"))
        self.assertIn("inline", r["Content-Disposition"])
        self.assertTrue(r.content.startswith(b"%PDF"))
        r = self.client.get(self.url("client-card", "xlsx", self.c.pk))
        self.assertIn("spreadsheetml", r["Content-Type"])
        self.assertIn("attachment", r["Content-Disposition"])
        r = self.client.get(self.url("client-card", "docx", self.c.pk))
        self.assertIn("wordprocessingml", r["Content-Type"])
        self.assertEqual(AuditLog.objects.filter(action="print").count(), 1)
        self.assertEqual(AuditLog.objects.filter(action="export").count(), 2)

    def test_secretary_cannot_print_or_export_client_card(self):
        self.client.force_login(self.sec)
        for fmt in ("pdf", "xlsx", "docx"):
            self.assertEqual(self.client.get(self.url("client-card", fmt, self.c.pk)).status_code, 403)

    def test_accountant_statement_allowed_but_not_client_card(self):
        self.client.force_login(self.acc)
        self.assertEqual(self.client.get(self.url("client-statement", "pdf", self.c.pk)).status_code, 200)
        self.assertEqual(self.client.get(self.url("client-card", "pdf", self.c.pk)).status_code, 403)
        self.assertEqual(self.client.get(self.url("income-expense", "xlsx")).status_code, 200)
        self.assertEqual(self.client.get(self.url("cases-list", "pdf")).status_code, 403)

    def test_secretary_statement_needs_print_permission(self):
        self.client.force_login(self.sec)  # يملك finance.view دون print/export
        self.assertEqual(self.client.get(self.url("client-statement", "pdf", self.c.pk)).status_code, 403)

    def test_idor_scoped_user_cannot_build_documents_for_unassigned(self):
        from apps.accounts import services as acc

        col = make_user("col", "collaborator")
        acc.set_user_permissions(col, col.role_codenames() | {"cases.print", "cases.export", "clients.print"})
        col = type(col).objects.get(pk=col.pk)
        self.client.force_login(col)
        for slug, pk in (("client-card", self.c.pk), ("case-file-card", self.f.pk), ("case-tracking", self.lc.pk)):
            self.assertEqual(self.client.get(self.url(slug, "pdf", pk)).status_code, 404, slug)
        rows = self.client.get(self.url("cases-list", "xlsx")).content
        from openpyxl import load_workbook

        ws = load_workbook(BytesIO(rows)).active
        self.assertFalse(any(self.f.number in str(c.value) for row in ws.iter_rows() for c in row))

    def test_confidential_file_card_hidden_from_secretary(self):
        from apps.accounts import services as acc

        secret = make_case_file(is_confidential=True)
        acc.set_user_permissions(self.sec, self.sec.role_codenames() | {"cases.print"})
        sec = type(self.sec).objects.get(pk=self.sec.pk)
        self.client.force_login(sec)
        self.assertEqual(self.client.get(self.url("case-file-card", "pdf", secret.pk)).status_code, 404)

    def test_unknown_slug_and_format(self):
        self.client.force_login(self.boss)
        self.assertEqual(self.client.get("/reports/nope/pdf/").status_code, 404)
        self.assertEqual(self.client.get("/reports/cases-list/exe/").status_code, 404)
        self.assertEqual(self.client.get("/reports/client-card/pdf/").status_code, 404)  # يحتاج معرّف الكائن

    def test_anonymous_redirected(self):
        self.assertEqual(self.client.get(self.url("cases-list", "pdf")).status_code, 302)

    def test_hub_lists_only_allowed(self):
        self.client.force_login(self.acc)
        slugs = [i["spec"].slug for i in self.client.get(reverse("reports:hub")).context["items"]]
        self.assertEqual(set(slugs), {"income-expense", "activity-report"})
        self.client.force_login(self.sec)
        self.assertEqual(self.client.get(reverse("reports:hub")).status_code, 403)

    def test_allowed_formats_matrix(self):
        spec = REGISTRY["cases-list"]
        self.assertEqual(allowed_formats(self.lead, spec), ["pdf", "xlsx", "docx"])
        self.assertEqual(allowed_formats(self.sec, spec), [])

    def test_report_params_via_url(self):
        self.client.force_login(self.boss)
        r = self.client.get(self.url("hearings-report", "pdf") + "?date_from=2020-01-01&date_to=2030-01-01&lawyer=")
        self.assertEqual(r.status_code, 200)


class ReceiptPdfTests(TestCase):
    def test_both_receipts_download_as_pdf_without_toolbar(self):
        boss = make_user("boss", "manager")
        f = make_case_file()
        doc = make_document(f, boss)
        ag = make_agreement(f, "900")
        pay = make_payment(ag, "100", boss)
        self.client.force_login(boss)
        for url in (reverse("documents:receipt", args=[doc.movements.first().pk]), reverse("finance:receipt", args=[pay.pk])):
            html = self.client.get(url)
            self.assertContains(html, "طباعة")
            self.assertContains(html, "?pdf=1")
            pdf = self.client.get(url + "?pdf=1")
            self.assertEqual(pdf["Content-Type"], "application/pdf")
            self.assertTrue(pdf.content.startswith(b"%PDF"))


class ChartTests(TestCase):
    def test_charts_scoped_and_real(self):
        lead = make_user("lead", "lead_lawyer")
        f = make_case_file(lead_lawyer=lead)
        make_legal_case(f)
        ag = make_agreement(f, "1000")
        make_payment(ag, "400", lead)
        d = dashboard_charts(lead)
        self.assertEqual(len(d["labels"]), 12)
        self.assertEqual(sum(d["cases_monthly"]), 1)
        self.assertEqual(sum(d["income_monthly"]), 400.0)
        self.assertEqual(d["paid_vs_remaining"], {"paid": 400.0, "remaining": 600.0})
        col = make_user("col", "collaborator")
        dc = dashboard_charts(col)
        self.assertEqual(sum(dc["cases_monthly"]), 0)
        self.assertNotIn("income_monthly", dc)
        self.assertEqual(dashboard_charts(make_user("none")), {"labels": dashboard_charts(lead)["labels"]})

    def test_dashboard_embeds_chart_data_for_permitted_users(self):
        boss = make_user("boss", "manager")
        self.client.force_login(boss)
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, 'id="charts-data"')
        self.assertContains(r, "chart-income")
        self.client.force_login(make_user("none"))
        self.assertNotContains(self.client.get(reverse("core:home")), "charts-data")
