from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.cases.models import CaseFile
from apps.clients.models import Client, ClientType
from apps.core.search import normalize, search, token_pattern
from apps.core.testing import (make_agreement, make_case_file, make_client, make_document, make_legal_case,
                               make_party, make_payment, make_task, make_user)


class NormalizeTests(SimpleTestCase):
    def test_arabic_variants_collapse(self):
        self.assertEqual(normalize("أحمد"), normalize("احمد"))
        self.assertEqual(normalize("إبراهيم"), normalize("ابراهيم"))
        self.assertEqual(normalize("فاطمة"), normalize("فاطمه"))
        self.assertEqual(normalize("مُحَمَّد"), normalize("محمد"))
        self.assertEqual(normalize("على"), normalize("علي"))

    def test_latin_accents_and_case(self):
        self.assertEqual(normalize("Ibrahîm"), "ibrahim")
        self.assertEqual(normalize("  FRANÇOIS  "), "francois")

    def test_pattern_escapes_regex_chars(self):
        import re

        self.assertTrue(re.search(token_pattern(normalize("a.b")), "xa.by"))
        self.assertFalse(re.search(token_pattern(normalize("a.b")), "xaXby"))


def labels(user, term):
    return {s["label"]: s["items"] for s in search(user, term)}


class SearchTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.client_obj = make_client("أحمد", "بن علي", mobile_1="0550 12 34 56")
        self.f = make_case_file(self.client_obj, lead_lawyer=self.lead)
        self.lc = make_legal_case(self.f, "445/26")
        make_party(self.lc, name="فاطمة الزهراء")

    def test_clients_by_name_variants_number_and_phone(self):
        for term in ("احمد", "أحمد بن", "بن علي أحمد", self.client_obj.number, "0550123456", "0550 12 34"):
            with self.subTest(term=term):
                self.assertEqual(len(labels(self.lead, term).get("الموكلون", [])), 1, term)

    def test_latin_names(self):
        make_client("Ibrahîm", "Benali")
        self.assertEqual(len(labels(self.lead, "ibrahim")["الموكلون"]), 1)
        self.assertEqual(len(labels(self.lead, "benali ibrah")["الموكلون"]), 1)

    def test_files_cases_courts_parties(self):
        self.assertEqual(len(labels(self.lead, self.f.number)["الملفات"]), 1)
        self.assertEqual(len(labels(self.lead, "445/26")["القضايا والجهات القضائية"]), 1)
        self.assertEqual(len(labels(self.lead, "محكمة الاختبار")["القضايا والجهات القضائية"]), 1)
        self.assertEqual(len(labels(self.lead, "فاطمه الزهراء")["الأطراف والخصوم"]), 1)  # ة/ه

    def test_documents_receipts_and_payments(self):
        doc = make_document(self.f, self.lead, name="عقد إيجار")
        ag = make_agreement(self.f, "5000")
        pay = make_payment(ag, "1500", self.lead, reference="CHQ-778")
        self.assertEqual(len(labels(self.lead, "عقد ايجار")["الوثائق"]), 1)
        self.assertEqual(len(labels(self.lead, doc.movements.first().receipt_number)["وصلات الوثائق"]), 1)
        self.assertEqual(len(labels(self.lead, pay.receipt.number)["إيصالات الأتعاب"]), 1)
        self.assertEqual(len(labels(self.lead, "CHQ-778")["العمليات المالية"]), 1)
        self.assertEqual(len(labels(self.lead, "1500")["العمليات المالية"]), 1)

    def test_short_or_empty_query(self):
        self.assertEqual(search(self.lead, ""), [])
        self.assertEqual(search(self.lead, "أ"), [])

    def test_no_match(self):
        self.assertEqual(search(self.lead, "لا يوجد شيء كهذا"), [])

    def test_limit_per_section(self):
        for i in range(15):
            make_client("سامي", f"لقب{i}")
        self.assertEqual(len(labels(self.lead, "سامي")["الموكلون"]), 10)

    def test_archived_clients_excluded(self):
        Client.objects.filter(pk=self.client_obj.pk).update(is_archived=True)
        self.assertNotIn("الموكلون", labels(self.lead, "أحمد"))


class SearchVisibilityTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.col = make_user("col", "collaborator")
        self.sec = make_user("sec", "secretary")
        self.acc = make_user("acc", "accountant")
        self.mine_client = make_client("سمير", "خاص")
        self.other_client = make_client("سمير", "آخر")
        self.mine = make_case_file(self.mine_client, lead_lawyer=self.col)
        self.other = make_case_file(self.other_client)
        self.secret_client = make_client("سمير", "سري")
        self.secret = make_case_file(self.secret_client, is_confidential=True)
        for f in (self.mine, self.other, self.secret):
            lc = make_legal_case(f, f"{f.pk.hex[:4]}/26")
            make_party(lc, name="خصم مشترك")

    def test_scoped_collaborator_finds_only_assigned(self):
        r = labels(self.col, "سمير")
        self.assertEqual([i["title"] for i in r["الموكلون"]], [self.mine_client.display_name])
        self.assertEqual(len(labels(self.col, "خصم مشترك")["الأطراف والخصوم"]), 1)

    def test_confidential_hidden_from_secretary_visible_to_lead(self):
        self.assertEqual(len(labels(self.sec, "خصم مشترك")["الأطراف والخصوم"]), 2)
        self.assertEqual(len(labels(self.lead, "خصم مشترك")["الأطراف والخصوم"]), 3)
        self.assertEqual(len(labels(self.sec, "سمير")["الموكلون"]), 3)  # الموكلون ليسوا مقيّدين بسرية الملف

    def test_accountant_sees_finance_not_documents(self):
        make_document(self.other, self.lead, name="وثيقة سرية المحتوى")
        ag = make_agreement(self.other, "100")
        make_payment(ag, "10", self.acc, reference="REF-1")
        r = labels(self.acc, "REF-1")
        self.assertIn("العمليات المالية", r)
        self.assertNotIn("الوثائق", labels(self.acc, "وثيقة سرية"))

    def test_secretary_no_expenses_section_and_no_finance_edit_links(self):
        from apps.finance.models import Expense, ExpenseCategory
        from django.utils import timezone

        Expense.objects.create(category=ExpenseCategory.objects.first(), amount=5, expense_date=timezone.localdate(),
                               description="كراء خاص")
        self.assertNotIn("المصاريف", labels(self.sec, "كراء"))
        self.assertIn("المصاريف", labels(self.acc, "كراء"))

    def test_user_without_role_finds_nothing(self):
        self.assertEqual(search(make_user("none"), "سمير"), [])


class SearchViewTests(TestCase):
    def test_requires_login(self):
        self.assertEqual(self.client.get(reverse("core:search") + "?q=abc").status_code, 302)

    def test_xss_escaped_in_results_and_query(self):
        lead = make_user("lead", "lead_lawyer")
        Client.objects.create(client_type=ClientType.ORGANIZATION, org_name="<script>alert(1)</script> شركة")
        self.client.force_login(lead)
        r = self.client.get(reverse("core:search") + "?q=" + "<script>alert(1)</script>")
        self.assertNotContains(r, "<script>alert(1)</script>")
        r = self.client.get(reverse("core:search") + "?q=script")
        self.assertContains(r, "&lt;script&gt;")

    def test_short_query_message(self):
        self.client.force_login(make_user("lead", "lead_lawyer"))
        self.assertContains(self.client.get(reverse("core:search") + "?q=أ"), "حرفين على الأقل")


class ArchiveViewTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.client.force_login(self.lead)

    def test_lists_archived_and_closed_and_inactive(self):
        archived_file = make_case_file(is_archived=True)
        closed = make_case_file(status="closed")
        make_case_file()  # ملف مفتوح
        c_inactive = make_client("خامل", "تماماً")
        make_document(archived_file, self.lead, is_archived=True, name="وثيقة قديمة")
        make_task(self.lead, "قديمة", is_archived=True)
        r = self.client.get(reverse("core:archive"))
        s = r.context["sections"]
        self.assertEqual([f.pk for f in s["files"]], [archived_file.pk])
        self.assertEqual([f.pk for f in s["closed_files"]], [closed.pk])
        self.assertIn(c_inactive.pk, [c.pk for c in s["inactive_clients"]])
        self.assertEqual(len(s["documents"]), 1)
        self.assertEqual(len(s["tasks"]), 1)

    def test_active_clients_not_listed_inactive(self):
        f = make_case_file()
        r = self.client.get(reverse("core:archive"))
        self.assertNotIn(f.clients.first().pk, [c.pk for c in r.context["sections"]["inactive_clients"]])

    def test_archive_search(self):
        make_case_file(is_archived=True)
        f2 = make_case_file(is_archived=True)
        r = self.client.get(reverse("core:archive") + f"?q={f2.number}")
        self.assertEqual([f.pk for f in r.context["sections"]["files"]], [f2.pk])

    def test_restore_from_archive_page(self):
        f = make_case_file(is_archived=True)
        self.client.post(reverse("cases:archive", args=[f.pk]))
        f.refresh_from_db()
        self.assertFalse(f.is_archived)

    def test_scoped_user_sees_only_own_archived(self):
        col = make_user("col", "collaborator")
        mine = make_case_file(is_archived=True, lead_lawyer=col)
        make_case_file(is_archived=True)
        self.client.force_login(col)
        r = self.client.get(reverse("core:archive"))
        self.assertEqual([f.pk for f in r.context["sections"]["files"]], [mine.pk])

    def test_no_module_permission_blocked(self):
        self.client.force_login(make_user("acc", "accountant"))
        self.assertEqual(self.client.get(reverse("core:archive")).status_code, 200)  # لديه عرض الموكلين والملفات
        self.client.force_login(make_user("none"))
        self.assertEqual(self.client.get(reverse("core:archive")).status_code, 403)

    def test_nothing_is_auto_deleted(self):
        make_case_file(is_archived=True)
        self.client.get(reverse("core:archive"))
        self.assertEqual(CaseFile.objects.count(), 1)
