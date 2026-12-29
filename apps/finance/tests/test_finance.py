import threading
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditError, AuditLog
from apps.core.testing import make_agreement, make_case_file, make_client, make_payment, make_user
from apps.finance import services
from apps.finance.models import (Expense, ExpenseCategory, FeeAgreement, FinanceImmutableError, Payment,
                                 PaymentMethod, PaymentReversal)
from apps.finance.selectors import summary, visible_agreements, visible_expenses

D = Decimal
today = timezone.localdate


class AgreementAndPaymentTests(TestCase):
    def setUp(self):
        self.acc = make_user("acc", "accountant")
        self.f = make_case_file()
        self.ag = make_agreement(self.f, "10000.00")

    def test_remaining_is_computed_from_payments(self):
        make_payment(self.ag, "2500.50", self.acc)
        make_payment(self.ag, "1000.00", self.acc)
        self.assertEqual(self.ag.paid_total(), D("3500.50"))
        self.assertEqual(self.ag.remaining(), D("6499.50"))
        row = visible_agreements(self.acc).get(pk=self.ag.pk)
        self.assertEqual(row.paid_total, D("3500.50"))
        self.assertEqual(row.remaining_total, D("6499.50"))

    def test_agreement_without_payments(self):
        self.assertEqual(visible_agreements(self.acc).get(pk=self.ag.pk).remaining_total, D("10000.00"))

    def test_one_agreement_per_file_and_client(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_agreement(self.f, "500")

    def test_negative_agreed_amount_blocked_by_db(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            FeeAgreement.objects.create(case_file=make_case_file(), client=make_client("س", "ص"),
                                        agreed_amount=D("-1"), agreed_on=today())

    def test_receipt_sequence_f_year(self):
        p1, p2 = make_payment(self.ag, "100", self.acc), make_payment(self.ag, "200", self.acc)
        self.assertEqual(p1.receipt.number, f"F-{today().year}-0001")
        self.assertEqual(p2.receipt.number, f"F-{today().year}-0002")

    def test_receipt_prefix_configurable(self):
        from apps.lawyers.models import OfficeSettings

        cfg = OfficeSettings.load()
        cfg.receipt_prefix = "REC"
        cfg.save()
        self.assertTrue(make_payment(self.ag, "100", self.acc).receipt.number.startswith("REC-"))

    def test_zero_and_negative_payments_rejected(self):
        for amt in ("0", "-5"):
            with self.assertRaises(ValidationError):
                make_payment(self.ag, amt, self.acc)
        self.assertEqual(Payment.objects.count(), 0)

    def test_db_constraint_blocks_non_positive_amount(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Payment.objects.create(agreement=self.ag, amount=D("0"), paid_on=today(), method=PaymentMethod.objects.first())

    def test_future_payment_rejected(self):
        with self.assertRaises(ValidationError):
            make_payment(self.ag, "100", self.acc, paid_on=today() + timedelta(days=1))

    def test_amount_rounded_to_two_places(self):
        self.assertEqual(make_payment(self.ag, "10.005", self.acc).amount, D("10.01"))

    def test_overpayment_blocked_without_permission_flag(self):
        make_payment(self.ag, "9000", self.acc)
        with self.assertRaises(ValidationError):
            make_payment(self.ag, "1000.01", self.acc)
        self.assertEqual(self.ag.paid_total(), D("9000.00"))

    def test_exact_remaining_is_allowed(self):
        make_payment(self.ag, "10000", self.acc)
        self.assertEqual(self.ag.remaining(), D("0.00"))

    def test_overpayment_needs_reason_and_is_flagged(self):
        with self.assertRaises(ValidationError):
            make_payment(self.ag, "10001", self.acc, allow_overpay=True, overpay_reason=" ")
        p = make_payment(self.ag, "10001", self.acc, allow_overpay=True, overpay_reason="دفعة مقدمة لملف إضافي")
        self.assertTrue(p.is_overpayment)
        self.assertEqual(p.overpayment_reason, "دفعة مقدمة لملف إضافي")
        self.assertEqual(self.ag.remaining(), D("-1.00"))

    def test_failed_payment_creates_no_receipt_or_sequence_gap(self):
        with self.assertRaises(ValidationError):
            make_payment(self.ag, "99999", self.acc)
        ok = make_payment(self.ag, "100", self.acc)
        self.assertTrue(ok.receipt.number.endswith("-0001"))


class ImmutabilityAndReversalTests(TestCase):
    def setUp(self):
        self.acc = make_user("acc", "accountant")
        self.ag = make_agreement(make_case_file(), "5000")
        self.p = make_payment(self.ag, "2000", self.acc)

    def test_payment_cannot_be_edited_or_deleted(self):
        self.p.amount = D("1")
        with self.assertRaises(FinanceImmutableError):
            self.p.save()
        with self.assertRaises(FinanceImmutableError):
            self.p.delete()
        with self.assertRaises(AuditError):
            Payment.objects.all().delete()
        with self.assertRaises(AuditError):
            Payment.objects.update(amount=1)

    def test_reversal_restores_remaining_and_keeps_record(self):
        services.reverse_payment(self.p, "خطأ في المبلغ", self.acc)
        self.assertEqual(self.ag.paid_total(), D("0.00"))
        self.assertEqual(self.ag.remaining(), D("5000.00"))
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(self.p.reversal.reason, "خطأ في المبلغ")
        self.assertTrue(Payment.objects.get(pk=self.p.pk).is_reversed)

    def test_reversal_requires_reason_and_only_once(self):
        with self.assertRaises(ValidationError):
            services.reverse_payment(self.p, "  ", self.acc)
        services.reverse_payment(self.p, "سبب", self.acc)
        with self.assertRaises(ValidationError):
            services.reverse_payment(self.p, "مرة أخرى", self.acc)
        self.assertEqual(PaymentReversal.objects.count(), 1)

    def test_reversal_is_immutable(self):
        r = services.reverse_payment(self.p, "سبب", self.acc)
        with self.assertRaises(FinanceImmutableError):
            r.delete()

    def test_reversed_payment_frees_room_for_new_payment(self):
        services.reverse_payment(self.p, "سبب", self.acc)
        make_payment(self.ag, "5000", self.acc)
        self.assertEqual(self.ag.remaining(), D("0.00"))

    def test_receipt_number_not_reused_after_reversal(self):
        services.reverse_payment(self.p, "سبب", self.acc)
        nxt = make_payment(self.ag, "100", self.acc)
        self.assertTrue(nxt.receipt.number.endswith("-0002"))

    def test_cannot_lower_agreed_amount_below_collected(self):
        with self.assertRaises(ValidationError):
            services.update_agreement_amount_check(self.ag, D("1999.99"))
        services.update_agreement_amount_check(self.ag, D("2000.00"))


class ConcurrencyTests(TransactionTestCase):
    """يتأكد أن دفعتين متزامنتين لا تتجاوزان المتبقي (تعمل القفل على PostgreSQL؛ على SQLite تُسلسَل المعاملات)."""

    serialized_rollback = True  # يعيد البيانات الأولية (الأدوار...) بعد أي TransactionTestCase سابق يفرّغ الجداول

    def test_two_payments_cannot_both_overshoot(self):
        acc = make_user("acc", "accountant")
        ag = make_agreement(make_case_file(), "1000")
        results = []

        def pay():
            try:
                make_payment(ag, "800", acc)
                results.append("ok")
            except Exception:
                results.append("fail")
            finally:
                from django.db import connection
                connection.close()

        threads = [threading.Thread(target=pay) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertLessEqual(ag.paid_total(), D("1000.00"))
        self.assertEqual(results.count("ok"), 1)


class ExpenseTests(TestCase):
    def setUp(self):
        self.acc = make_user("acc", "accountant")

    def make(self, amount="500", **extra):
        return Expense.objects.create(category=ExpenseCategory.objects.first(), amount=D(amount),
                                      expense_date=today(), description="مصروف", created_by=self.acc, **extra)

    def test_seeded_lookups(self):
        self.assertEqual(ExpenseCategory.objects.count(), 10)
        self.assertEqual(PaymentMethod.objects.count(), 4)

    def test_void_keeps_record_and_excludes_from_totals(self):
        e = self.make("700")
        self.make("300")
        services.void_expense(e, "تسجيل مكرر", self.acc)
        e.refresh_from_db()
        self.assertTrue(e.is_voided)
        self.assertEqual(Expense.objects.count(), 2)
        self.assertEqual(summary(self.acc)["expenses"], D("300.00"))
        with self.assertRaises(ValidationError):
            services.void_expense(e, "مرة ثانية", self.acc)

    def test_non_positive_expense_blocked_by_db(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make("0")


class SummaryTests(TestCase):
    def setUp(self):
        self.acc = make_user("acc", "accountant")
        self.f1, self.f2 = make_case_file(), make_case_file()
        self.a1, self.a2 = make_agreement(self.f1, "10000"), make_agreement(self.f2, "5000", due_on=today() - timedelta(days=3))
        make_payment(self.a1, "4000", self.acc)
        make_payment(self.a2, "1000", self.acc)
        Expense.objects.create(category=ExpenseCategory.objects.first(), amount=D("1500"), expense_date=today(),
                               description="كراء", created_by=self.acc)

    def test_totals_do_not_double_count_joined_rows(self):
        s = summary(self.acc)
        self.assertEqual(s["agreed"], D("15000.00"))
        self.assertEqual(s["collected"], D("5000.00"))
        self.assertEqual(s["expenses"], D("1500.00"))
        self.assertEqual(s["net"], D("3500.00"))
        self.assertEqual(s["remaining_all"], D("10000.00"))

    def test_agreed_is_not_counted_as_collected(self):
        make_agreement(make_case_file(), "99999")
        self.assertEqual(summary(self.acc)["collected"], D("5000.00"))

    def test_reversed_payment_not_collected(self):
        p = make_payment(self.a1, "500", self.acc)
        services.reverse_payment(p, "خطأ", self.acc)
        self.assertEqual(summary(self.acc)["collected"], D("5000.00"))

    def test_debts_and_late(self):
        s = summary(self.acc)
        self.assertEqual([a.pk for a in s["debts"]], [self.a1.pk, self.a2.pk])
        self.assertEqual([a.pk for a in s["late"]], [self.a2.pk])

    def test_period_filter(self):
        old = make_payment(self.a1, "300", self.acc, paid_on=today() - timedelta(days=60))
        s = summary(self.acc, date_from=today() - timedelta(days=10))
        self.assertEqual(s["collected"], D("5000.00"))
        self.assertEqual(summary(self.acc)["collected"], D("5300.00"))
        self.assertIsNotNone(old)

    def test_by_month_and_client(self):
        s = summary(self.acc)
        self.assertEqual(len(s["by_month"]), 1)
        self.assertEqual(s["by_month"][0]["net"], D("3500.00"))
        self.assertEqual(len(s["by_client"]), 2)


class ViewTests(TestCase):
    def setUp(self):
        self.acc = make_user("acc", "accountant")
        self.boss = make_user("boss", "manager")
        self.f = make_case_file()
        self.ag = make_agreement(self.f, "3000")
        self.client.force_login(self.acc)

    def pay_data(self, **extra):
        d = {"amount": "1000", "paid_on": str(today()), "method": PaymentMethod.objects.first().pk, "reference": "", "notes": ""}
        d.update(extra)
        return d

    def test_create_agreement(self):
        f2 = make_case_file()
        r = self.client.post(reverse("finance:agreement_create", args=[f2.pk]), {
            "client": f2.clients.first().pk, "agreed_amount": "7500.00", "agreed_on": str(today()),
            "mandate_date": "", "due_on": "", "payment_method": "", "notes": ""})
        self.assertEqual(r.status_code, 302)
        ag = FeeAgreement.objects.get(case_file=f2)
        self.assertEqual(ag.created_by, self.acc)
        self.assertTrue(AuditLog.objects.filter(action="create", object_id=str(ag.pk)).exists())

    def test_duplicate_agreement_rejected_politely(self):
        r = self.client.post(reverse("finance:agreement_create", args=[self.f.pk]), {
            "client": self.f.clients.first().pk, "agreed_amount": "1", "agreed_on": str(today()),
            "mandate_date": "", "due_on": "", "payment_method": "", "notes": ""})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(FeeAgreement.objects.filter(case_file=self.f).count(), 1)

    def test_payment_via_view_creates_receipt_and_audit(self):
        r = self.client.post(reverse("finance:payment_create", args=[self.ag.pk]), self.pay_data())
        self.assertEqual(r.status_code, 302)
        p = Payment.objects.get()
        self.assertEqual(p.recorded_by, self.acc)
        self.assertTrue(AuditLog.objects.filter(action="create", object_id=str(p.pk)).exists())
        self.assertContains(self.client.get(reverse("finance:agreement", args=[self.ag.pk])), p.receipt.number)

    def test_accountant_cannot_overpay_even_if_posting_flag(self):
        r = self.client.post(reverse("finance:payment_create", args=[self.ag.pk]),
                             self.pay_data(amount="9999", allow_overpay="on", overpay_reason="حيلة"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Payment.objects.count(), 0)

    def test_manager_can_overpay_with_reason(self):
        self.client.force_login(self.boss)
        r = self.client.post(reverse("finance:payment_create", args=[self.ag.pk]),
                             self.pay_data(amount="3500", allow_overpay="on", overpay_reason="مقدّم"))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Payment.objects.get().is_overpayment)
        r = self.client.post(reverse("finance:payment_create", args=[self.ag.pk]),
                             self.pay_data(amount="1", allow_overpay="on", overpay_reason=""))
        self.assertEqual(r.status_code, 200)

    def test_reverse_flow(self):
        p = make_payment(self.ag, "1000", self.acc)
        url = reverse("finance:payment_reverse", args=[p.pk])
        self.assertEqual(self.client.post(url, {"reason": ""}).status_code, 200)
        self.assertEqual(self.client.post(url, {"reason": "إدخال خاطئ"}).status_code, 302)
        self.assertTrue(Payment.objects.get(pk=p.pk).is_reversed)
        self.assertTrue(AuditLog.objects.filter(action="archive", object_id=str(p.pk)).exists())

    def test_receipt_page_shows_words_and_is_counted(self):
        p = make_payment(self.ag, "1250.50", self.acc)
        r = self.client.get(reverse("finance:receipt", args=[p.pk]))
        self.assertContains(r, "ألف ومئتان وخمسون ديناراً جزائرياً وخمسون سنتيماً")
        self.assertContains(r, p.receipt.number)
        p.receipt.refresh_from_db()
        self.assertEqual(p.receipt.printed_count, 1)
        self.assertTrue(AuditLog.objects.filter(action="print", object_id=str(p.pk)).exists())

    def test_reversed_receipt_marked_void(self):
        p = make_payment(self.ag, "100", self.acc)
        services.reverse_payment(p, "خطأ", self.acc)
        self.assertContains(self.client.get(reverse("finance:receipt", args=[p.pk])), "ملغى")

    def test_agreement_edit_cannot_go_below_collected(self):
        make_payment(self.ag, "2000", self.acc)
        r = self.client.post(reverse("finance:agreement_edit", args=[self.ag.pk]), {
            "agreed_amount": "1500", "agreed_on": str(today()), "mandate_date": "", "due_on": "",
            "payment_method": "", "notes": ""})
        self.assertEqual(r.status_code, 200)
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.agreed_amount, D("3000.00"))

    def test_expense_flow(self):
        r = self.client.post(reverse("finance:expense_create"), {
            "category": ExpenseCategory.objects.first().pk, "amount": "1200", "expense_date": str(today()),
            "description": "فاتورة", "case_file": "", "method": "", "reference": "", "notes": ""})
        self.assertEqual(r.status_code, 302)
        e = Expense.objects.get()
        r = self.client.post(reverse("finance:expense_void", args=[e.pk]), {"reason": "خطأ"})
        self.assertEqual(r.status_code, 302)
        e.refresh_from_db()
        self.assertTrue(e.is_voided)

    def test_list_filters_and_totals(self):
        make_payment(self.ag, "3000", self.acc)
        other = make_agreement(make_case_file(), "800")
        url = reverse("finance:agreements")
        r = self.client.get(url)
        self.assertEqual(r.context["totals"]["agreed"], D("3800.00"))
        self.assertEqual(r.context["totals"]["paid"], D("3000.00"))
        self.assertEqual(r.context["totals"]["remaining"], D("800.00"))
        self.assertEqual([a.pk for a in self.client.get(url + "?status=unpaid").context["object_list"]], [other.pk])
        self.assertEqual([a.pk for a in self.client.get(url + "?status=settled").context["object_list"]], [self.ag.pk])

    def test_report_page(self):
        make_payment(self.ag, "1000", self.acc)
        r = self.client.get(reverse("finance:report"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["report"]["collected"], D("1000.00"))
        bad = self.client.get(reverse("finance:report") + f"?date_from={today()}&date_to={today() - timedelta(days=1)}")
        self.assertEqual(bad.status_code, 200)


class PermissionAndScopeTests(TestCase):
    def setUp(self):
        self.acc = make_user("acc", "accountant")
        self.f = make_case_file()
        self.ag = make_agreement(self.f, "4000")
        self.p = make_payment(self.ag, "500", self.acc)

    def test_secretary_views_but_cannot_modify_or_print(self):
        self.client.force_login(make_user("sec", "secretary"))
        self.assertEqual(self.client.get(reverse("finance:agreement", args=[self.ag.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("finance:agreements")).status_code, 200)
        self.assertEqual(self.client.post(reverse("finance:payment_create", args=[self.ag.pk]), {}).status_code, 403)
        self.assertEqual(self.client.post(reverse("finance:payment_reverse", args=[self.p.pk]), {}).status_code, 403)
        self.assertEqual(self.client.get(reverse("finance:receipt", args=[self.p.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("finance:expenses")).status_code, 403)
        self.assertEqual(self.client.get(reverse("finance:report")).status_code, 403)

    def test_collaborator_and_assistant_have_no_finance(self):
        for role in ("collaborator", "assistant"):
            self.client.force_login(make_user(role, role))
            self.assertEqual(self.client.get(reverse("finance:agreements")).status_code, 403)

    def test_lead_lawyer_scope_and_confidential(self):
        secret = make_case_file(is_confidential=True)
        ag = make_agreement(secret, "100")
        acc_visible = set(visible_agreements(self.acc).values_list("pk", flat=True))
        self.assertNotIn(ag.pk, acc_visible)  # المحاسب بلا صلاحية الملفات السرية
        lead = make_user("lead", "lead_lawyer")
        self.assertIn(ag.pk, set(visible_agreements(lead).values_list("pk", flat=True)))
        self.client.force_login(self.acc)
        self.assertEqual(self.client.get(reverse("finance:agreement", args=[ag.pk])).status_code, 404)

    def test_user_override_lets_accountant_see_confidential(self):
        from apps.accounts import services as acc_services

        secret = make_case_file(is_confidential=True)
        ag = make_agreement(secret, "100")
        acc_services.set_user_permissions(self.acc, self.acc.role_codenames() | {"cases.confidential"})
        acc = type(self.acc).objects.get(pk=self.acc.pk)
        self.assertIn(ag.pk, set(visible_agreements(acc).values_list("pk", flat=True)))

    def test_idor_on_payment_and_receipt_for_invisible_agreement(self):
        lead_scoped = make_user("lead2", "lead_lawyer")
        secret = make_case_file(is_confidential=True)
        ag = make_agreement(secret, "100")
        pay = make_payment(ag, "10", lead_scoped)
        self.client.force_login(self.acc)
        self.assertEqual(self.client.get(reverse("finance:receipt", args=[pay.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("finance:payment_reverse", args=[pay.pk])).status_code, 404)

    def test_expense_visibility(self):
        secret = make_case_file(is_confidential=True)
        e_secret = Expense.objects.create(category=ExpenseCategory.objects.first(), amount=D("5"), expense_date=today(),
                                          description="سري", case_file=secret)
        e_office = Expense.objects.create(category=ExpenseCategory.objects.first(), amount=D("5"), expense_date=today(),
                                          description="مكتب")
        ids = set(visible_expenses(self.acc).values_list("pk", flat=True))
        self.assertIn(e_office.pk, ids)
        self.assertNotIn(e_secret.pk, ids)

    def test_nav_labels_for_roles(self):
        self.client.force_login(self.acc)
        labels = [i["label"] for i in self.client.get(reverse("core:home")).context["nav_items"]]
        self.assertIn("\u0627\u0644\u0623\u062a\u0639\u0627\u0628", labels)
        self.assertIn("\u0627\u0644\u0645\u0635\u0627\u0631\u064a\u0641", labels)
        self.client.force_login(make_user("sec", "secretary"))
        labels = [i["label"] for i in self.client.get(reverse("core:home")).context["nav_items"]]
        self.assertIn("\u0627\u0644\u0623\u062a\u0639\u0627\u0628", labels)
        self.assertNotIn("\u0627\u0644\u0645\u0635\u0627\u0631\u064a\u0641", labels)

    def test_standalone_agreement_create_from_list(self):
        # إنشاء اتفاق أتعاب من الصفحة المستقلة (بدون ملف مسبق)
        self.client.force_login(self.acc)
        f = make_case_file()
        client = make_client("?", "?")
        f.clients.add(client)
        page = self.client.get(reverse("finance:agreement_create"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'name="case_file"')
        r = self.client.post(reverse("finance:agreement_create"),
                             {"case_file": f.pk, "client": client.pk, "agreed_amount": "5000.00", "agreed_on": str(today())})
        self.assertEqual(r.status_code, 302)
        ag = FeeAgreement.objects.get(case_file=f, client=client)
        self.assertEqual(r["Location"], reverse("finance:agreement", args=[ag.pk]))

    def test_file_clients_endpoint(self):
        self.client.force_login(self.acc)
        f = make_case_file()
        client = make_client("?", "?")
        f.clients.add(client)
        r = self.client.get(reverse("finance:file_clients", args=[f.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["clients"][0]["id"], str(client.pk))
