from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.core.testing import make_case_file, make_client, make_legal_case, make_party, make_user


class AllPagesRenderTests(TestCase):
    """يفتح كل صفحة قابلة للعرض بحساب المدير للتأكد من سلامة القوالب والروابط."""

    def test_every_get_page_returns_200(self):
        manager = make_user("boss", "manager")
        cl = make_client(mobile_1="0550000000")
        f = make_case_file(cl)
        lc = make_legal_case(f)
        party = make_party(lc)
        role = Role.objects.get(code="secretary")
        sec = make_user("sec", "secretary")
        urls = [
            reverse("core:home"), reverse("core:settings"),
            reverse("core:lookup_list", args=["courts"]), reverse("core:lookup_create", args=["courts"]),
            reverse("accounts:user_list"), reverse("accounts:user_create"),
            reverse("accounts:user_edit", args=[sec.pk]), reverse("accounts:user_password", args=[sec.pk]),
            reverse("accounts:user_permissions", args=[sec.pk]), reverse("accounts:role_list"),
            reverse("accounts:role_create"), reverse("accounts:role_edit", args=[role.pk]),
            reverse("accounts:role_permissions", args=[role.pk]),
            reverse("lawyers:office"), reverse("lawyers:lawyer"), reverse("audit:list"),
            reverse("clients:list"), reverse("clients:create"), reverse("clients:detail", args=[cl.pk]),
            reverse("clients:edit", args=[cl.pk]),
            reverse("cases:list"), reverse("cases:create"), reverse("cases:detail", args=[f.pk]),
            reverse("cases:edit", args=[f.pk]), reverse("cases:legalcase_create", args=[f.pk]),
            reverse("cases:legalcase_edit", args=[lc.pk]), reverse("cases:party_create", args=[lc.pk]),
            reverse("cases:party_edit", args=[party.pk]),
        ]
        self.client.force_login(manager)
        for url in urls:
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 200, url)
                self.assertContains(r, 'dir="rtl"')


class DashboardTests(TestCase):
    def test_dashboard_stats_are_real_and_scoped(self):
        from apps.core.testing import make_hearing

        lead = make_user("lead", "lead_lawyer")
        f = make_case_file(lead_lawyer=lead)
        lc = make_legal_case(f)
        make_hearing(lc, 0)
        make_case_file()  # ملف آخر
        self.client.force_login(lead)
        r = self.client.get(reverse("core:home"))
        stats = dict(r.context["stats"])
        self.assertEqual(stats["الملفات المفتوحة"], 2)
        self.assertEqual(stats["القضايا الجارية"], 1)
        self.assertEqual(len(r.context["alerts"]["today"]), 1)
        collab = make_user("col", "collaborator")
        self.client.force_login(collab)
        r = self.client.get(reverse("core:home"))
        self.assertEqual(dict(r.context["stats"])["الملفات المفتوحة"], 0)

    def test_new_pages_render(self):
        from apps.core.testing import make_hearing

        boss = make_user("boss", "manager")
        lc = make_legal_case(make_case_file())
        h = make_hearing(lc, 2)
        self.client.force_login(boss)
        for url in [reverse("hearings:list"), reverse("hearings:create", args=[lc.pk]),
                    reverse("hearings:edit", args=[h.pk]), reverse("cases:legalcase_detail", args=[lc.pk]),
                    reverse("cases:event_create", args=[lc.pk]), reverse("cases:judgment_create", args=[lc.pk]),
                    reverse("core:lookup_list", args=["hearing-types"])]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class DocumentPagesRenderTests(TestCase):
    def test_pages_render(self):
        from apps.core.testing import make_document

        boss = make_user("boss", "manager")
        f = make_case_file()
        d = make_document(f, boss)
        m = d.movements.get()
        self.client.force_login(boss)
        for url in [reverse("documents:list"), reverse("documents:create", args=[f.pk]),
                    reverse("documents:detail", args=[d.pk]), reverse("documents:edit", args=[d.pk]),
                    reverse("documents:movement", args=[d.pk]), reverse("documents:receipt", args=[m.pk]),
                    reverse("core:lookup_list", args=["document-types"])]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class FinancePagesRenderTests(TestCase):
    def test_pages_render(self):
        from apps.core.testing import make_agreement, make_payment

        boss = make_user("boss", "manager")
        f = make_case_file()
        ag = make_agreement(f, "5000")
        p = make_payment(ag, "100", boss)
        self.client.force_login(boss)
        for url in [reverse("finance:agreements"), reverse("finance:agreement_create", args=[make_case_file().pk]),
                    reverse("finance:agreement", args=[ag.pk]), reverse("finance:agreement_edit", args=[ag.pk]),
                    reverse("finance:payment_create", args=[ag.pk]), reverse("finance:payment_reverse", args=[p.pk]),
                    reverse("finance:receipt", args=[p.pk]), reverse("finance:expenses"),
                    reverse("finance:expense_create"), reverse("finance:report"),
                    reverse("core:lookup_list", args=["payment-methods"]),
                    reverse("core:lookup_list", args=["expense-categories"]),
                    reverse("cases:detail", args=[f.pk]), reverse("clients:detail", args=[f.clients.first().pk])]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        dash = self.client.get(reverse("core:home"))
        self.assertIn("إجمالي المحصّل", dict(dash.context["stats"]))


class TasksSearchArchivePagesRenderTests(TestCase):
    def test_pages_render(self):
        from apps.core.testing import make_task

        boss = make_user("boss", "manager")
        t = make_task(boss)
        self.client.force_login(boss)
        for url in [reverse("tasks:list"), reverse("tasks:create"), reverse("tasks:edit", args=[t.pk]),
                    reverse("core:archive"), reverse("core:search"), reverse("core:search") + "?q=مهمة",
                    reverse("core:home")]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        nav = [i["label"] for i in self.client.get(reverse("core:home")).context["nav_items"]]
        self.assertIn("المهام", nav)
        self.assertIn("الأرشيف", nav)
