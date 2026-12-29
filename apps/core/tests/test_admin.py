"""اختبارات لوحة إدارة Django (/admin/): الوصول، القوائم، البحث، وحماية السجلات المضافة فقط."""
import shutil
import tempfile

from django.contrib import admin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.cases.models import CaseEvent
from apps.documents.models import DocumentMovement
from apps.finance.models import Expense, ExpenseCategory, Payment, PaymentReversal
from apps.lawyers.models import OfficeSettings
from apps.core.testing import make_agreement, make_case_file, make_client, make_payment, make_user

IMMUTABLE_MODELS = (Payment, PaymentReversal, CaseEvent, DocumentMovement, AuditLog)


class AdminAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_user = make_user("root", None, is_staff=True, is_superuser=True)
        cls.worker = make_user("worker", "secretary")

    def test_admin_index_renders_rtl_for_superuser(self):
        self.client.force_login(self.admin_user)
        r = self.client.get("/admin/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'dir="rtl"')
        # كل وحدات العمل تظهر في الفهرس
        for label in ("الموكلون", "الملفات", "القضايا", "الجلسات", "الوثائق",
                      "اتفاقات الأتعاب", "الدفعات", "المهام", "سجل النشاطات", "النسخ الاحتياطية"):
            self.assertContains(r, label)

    def test_admin_login_page_renders(self):
        r = self.client.get("/admin/login/")
        self.assertEqual(r.status_code, 200)

    def test_non_staff_is_redirected_from_admin(self):
        self.client.force_login(self.worker)
        r = self.client.get("/admin/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/admin/login/", r["Location"])

    def test_every_registered_changelist_renders(self):
        self.client.force_login(self.admin_user)
        for model in admin.site._registry:
            url = reverse(
                "admin:%s_%s_changelist" % (model._meta.app_label, model._meta.model_name)
            )
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_search_narrows_changelist_results(self):
        make_client(first="فاطمة", last="الزرواني")
        make_client(first="خالد", last="بن عمر")
        self.client.force_login(self.admin_user)
        url = reverse("admin:clients_client_changelist")
        r = self.client.get(url, {"q": "فاطمة"})
        self.assertContains(r, "فاطمة")
        self.assertNotContains(r, "خالد")


class ImmutableModelsProtectionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_user = make_user("root", None, is_staff=True, is_superuser=True)
        cls.factory = RequestFactory()

    def _request(self):
        req = self.factory.get("/")
        req.user = self.admin_user
        return req

    def test_write_permissions_are_blocked(self):
        for model in IMMUTABLE_MODELS:
            model_admin = admin.site._registry[model]
            req = self._request()
            with self.subTest(model=model.__name__):
                self.assertFalse(model_admin.has_add_permission(req))
                self.assertFalse(model_admin.has_change_permission(req))
                self.assertFalse(model_admin.has_delete_permission(req))

    def test_change_form_is_view_only_and_post_is_denied(self):
        case_file = make_case_file()
        agreement = make_agreement(case_file, "5000")
        payment = make_payment(agreement, "1000", self.admin_user)
        self.client.force_login(self.admin_user)
        url = reverse("admin:finance_payment_change", args=[payment.pk])
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, 'name="_save"')  # لا زر حفظ في وضع القراءة فقط
        r = self.client.post(url, {"amount": "1"})
        self.assertEqual(r.status_code, 403)

    def test_delete_view_is_denied(self):
        case_file = make_case_file()
        agreement = make_agreement(case_file, "5000")
        payment = make_payment(agreement, "1000", self.admin_user)
        self.client.force_login(self.admin_user)
        url = reverse("admin:finance_payment_delete", args=[payment.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        # السجل لم يُحذف
        self.assertTrue(Payment.objects.filter(pk=payment.pk).exists())

    def test_add_view_is_denied(self):
        self.client.force_login(self.admin_user)
        for model in IMMUTABLE_MODELS:
            url = reverse(
                "admin:%s_%s_add" % (model._meta.app_label, model._meta.model_name)
            )
            with self.subTest(model=model.__name__):
                self.assertEqual(self.client.get(url).status_code, 403)


class ExpenseDeleteProtectionTests(TestCase):
    def test_admin_cannot_delete_expense(self):
        admin_user = make_user("root", None, is_staff=True, is_superuser=True)
        self.client.force_login(admin_user)
        category = ExpenseCategory.objects.first()
        expense = Expense.objects.create(
            description="مصاريف اختبار", amount="100",
            expense_date="2026-01-01", category=category,
        )
        url = reverse("admin:finance_expense_delete", args=[expense.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertTrue(Expense.objects.filter(pk=expense.pk).exists())


class FeeAgreementChangelistTests(TestCase):
    def test_paid_and_remaining_totals_show(self):
        admin_user = make_user("root", None, is_staff=True, is_superuser=True)
        case_file = make_case_file()
        agreement = make_agreement(case_file, "5000")
        make_payment(agreement, "1000", admin_user)
        self.client.force_login(admin_user)
        url = reverse("admin:finance_feeagreement_changelist")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "5000")
        self.assertContains(r, "1000")


class PrivateFileAdminTests(TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self._tmp, ignore_errors=True)
        patcher = override_settings(PRIVATE_MEDIA_ROOT=self._tmp)
        patcher.enable()
        self.addCleanup(patcher.disable)
        self.admin_user = make_user("root", None, is_staff=True, is_superuser=True)

    def test_office_settings_change_form_with_logo_renders(self):
        """نموذج تغيير إعدادات المكتب مع شعار لا ينهار: PrivateFileWidget يتجاوز storage.url()."""
        settings_obj = OfficeSettings.objects.create(name="مكتب أنيّ")
        settings_obj.logo.save("logo.png", SimpleUploadedFile("logo.png", b"fake"), save=True)
        self.client.force_login(self.admin_user)
        url = reverse("admin:lawyers_officesettings_change", args=[settings_obj.pk])
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "logo.png")

    def test_singleton_admin_allows_one_object_and_blocks_delete(self):
        req = RequestFactory().get("/")
        req.user = self.admin_user
        model_admin = admin.site._registry[OfficeSettings]
        self.assertFalse(OfficeSettings.objects.exists())
        self.assertTrue(model_admin.has_add_permission(req))
        OfficeSettings.objects.create(name="مكتب")
        self.assertFalse(model_admin.has_add_permission(req))
        self.assertFalse(model_admin.has_delete_permission(req))
