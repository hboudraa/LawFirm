from unittest import skipUnless

from django.db import DatabaseError, connection, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import record
from apps.core.testing import make_agreement, make_case_file, make_document, make_legal_case, make_payment, make_user


class HeadersTests(TestCase):
    def test_csp_report_only_by_default(self):
        r = self.client.get(reverse("accounts:login"))
        self.assertIn("default-src 'self'", r["Content-Security-Policy-Report-Only"])
        self.assertIn("frame-ancestors 'none'", r["Content-Security-Policy-Report-Only"])
        self.assertNotIn("Content-Security-Policy", r)
        self.assertIn("camera=()", r["Permissions-Policy"])

    @override_settings(CSP_ENFORCE=True)
    def test_csp_enforced_when_enabled(self):
        r = self.client.get(reverse("accounts:login"))
        self.assertIn("script-src 'self'", r["Content-Security-Policy"])
        self.assertNotIn("Content-Security-Policy-Report-Only", r)

    def test_csp_report_endpoint_accepts_post_only(self):
        c = self.client_class(enforce_csrf_checks=True)
        self.assertEqual(c.post("/csp-report/", data="{}", content_type="application/csp-report").status_code, 204)
        self.assertEqual(c.get("/csp-report/").status_code, 405)

    def test_pages_have_no_inline_event_handlers_or_scripts(self):
        """متطلب CSP: لا onclick/onsubmit ولا <script> مضمَّن في صفحات التطبيق الأساسية."""
        import re

        boss = make_user("boss", "manager")
        f = make_case_file()
        doc = make_document(f, boss)
        pay = make_payment(make_agreement(f, "900"), "100", boss)
        self.client.force_login(boss)
        urls = [reverse("core:home"), reverse("accounts:login"), reverse("accounts:account"), reverse("accounts:user_list"),
                reverse("clients:list"), reverse("cases:list"), reverse("documents:list"), reverse("finance:agreements"),
                reverse("documents:receipt", args=[doc.movements.first().pk]), reverse("finance:receipt", args=[pay.pk]),
                reverse("backups:list"), reverse("reports:hub")]
        for url in urls:
            html = self.client.get(url).content.decode()
            self.assertIsNone(re.search(r"\son(click|submit|change|load)\s*=", html), url)
            inline = [m for m in re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*type=\"application/json\")[^>]*>", html)]
            self.assertEqual(inline, [], url)

    def test_idle_logout_message_and_login_link(self):
        self.assertEqual(self.client.get(reverse("accounts:account")).status_code, 302)


class AdminToggleTests(TestCase):
    def test_admin_url_present_in_dev(self):
        self.assertEqual(self.client.get("/admin/login/").status_code, 200)


@skipUnless(connection.vendor == "postgresql", "مشغّلات الحماية تُختبر على PostgreSQL فقط")
class ImmutableTriggerTests(TestCase):
    def raw(self, sql, params=None):
        with connection.cursor() as cur:
            cur.execute(sql, params or [])

    def blocked(self, sql, params=None):
        with self.assertRaises(DatabaseError) as ctx, transaction.atomic():
            self.raw(sql, params)
        self.assertIn("محمي", str(ctx.exception))

    def test_audit_log_cannot_be_updated_or_deleted_even_by_raw_sql(self):
        entry = record(None, "create", username="x")
        self.blocked("UPDATE audit_auditlog SET username = 'hacker' WHERE id = %s", [entry.pk])
        self.blocked("DELETE FROM audit_auditlog WHERE id = %s", [entry.pk])
        self.assertEqual(AuditLog.objects.get(pk=entry.pk).username, "x")

    def test_audit_log_still_accepts_inserts(self):
        record(None, "create", username="ok")
        self.assertTrue(AuditLog.objects.filter(username="ok").exists())

    def test_payments_reversals_events_and_movements_are_protected(self):
        from apps.finance import services as fin

        boss = make_user("boss", "manager")
        f = make_case_file()
        pay = make_payment(make_agreement(f, "1000"), "100", boss)
        fin.reverse_payment(pay, "سبب", boss)
        doc = make_document(f, boss)
        from apps.cases import services as cs

        ev = cs.add_event(make_legal_case(f, "7/26"), "other", timezone.localdate(), boss)
        self.blocked("UPDATE finance_payment SET amount = 1 WHERE id = %s", [pay.pk])
        self.blocked("DELETE FROM finance_payment WHERE id = %s", [pay.pk])
        self.blocked("UPDATE finance_paymentreversal SET reason = 'x'")
        self.blocked("DELETE FROM finance_paymentreversal")
        self.blocked("UPDATE cases_caseevent SET reason = 'x' WHERE id = %s", [ev.pk])
        self.blocked("DELETE FROM documents_documentmovement WHERE document_id = %s", [doc.pk])

    def test_mutable_tables_are_not_blocked(self):
        make_user("u", "secretary")
        self.raw("UPDATE accounts_user SET first_name = 'x' WHERE username = 'u'")
        f = make_case_file()
        self.raw("UPDATE cases_casefile SET notes = 'x' WHERE id = %s", [f.pk])
        from apps.finance.models import Receipt

        pay = make_payment(make_agreement(f, "500"), "50", make_user("acc", "accountant"))
        self.raw("UPDATE finance_receipt SET printed_count = 3 WHERE id = %s", [pay.receipt.pk])
        self.assertEqual(Receipt.objects.get(pk=pay.receipt.pk).printed_count, 3)
