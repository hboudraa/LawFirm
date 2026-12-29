import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.cases.models import CaseEvent, EventKind, ImmutableError, Judgment
from apps.core.testing import make_case_file, make_legal_case, make_user

TMP = tempfile.mkdtemp()
PDF = b"%PDF-1.4\n%test\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


class EventImmutabilityTests(TestCase):
    def setUp(self):
        self.lc = make_legal_case(make_case_file())
        self.user = make_user("lead", "lead_lawyer")
        self.event = CaseEvent.objects.create(legal_case=self.lc, kind=EventKind.OTHER,
                                              event_date=timezone.localdate(), recorded_by=self.user)

    def test_cannot_edit_or_delete(self):
        self.event.reason = "تعديل"
        with self.assertRaises(ImmutableError):
            self.event.save()
        with self.assertRaises(ImmutableError):
            self.event.delete()

    def test_protected_from_case_deletion(self):
        from django.db.models import ProtectedError
        with self.assertRaises(ProtectedError):
            self.lc.delete()


@override_settings(PRIVATE_MEDIA_ROOT=TMP)
class JudgmentAndTimelineTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.lc = make_legal_case(make_case_file(lead_lawyer=self.lead))
        self.client.force_login(self.lead)

    def data(self, **extra):
        d = {"index_number": "55", "judgment_date": "2026-03-01", "ruling_text": "منطوق تجريبي", "notes": ""}
        d.update(extra)
        return d

    def test_add_event_via_view_and_timeline_order(self):
        url = reverse("cases:event_create", args=[self.lc.pk])
        self.client.post(url, {"kind": "other", "event_date": "2026-01-01", "reason": "أول", "details": ""})
        self.client.post(url, {"kind": "appeal", "event_date": "2026-02-01", "reason": "ثانٍ", "details": ""})
        r = self.client.get(reverse("cases:legalcase_detail", args=[self.lc.pk]))
        self.assertEqual([e.reason for e in r.context["events"]], ["ثانٍ", "أول"])
        self.assertContains(r, "سجّله")

    def test_judgment_creates_timeline_event(self):
        r = self.client.post(reverse("cases:judgment_create", args=[self.lc.pk]), self.data())
        self.assertEqual(r.status_code, 302)
        j = Judgment.objects.get()
        self.assertEqual(j.created_by, self.lead)
        self.assertTrue(CaseEvent.objects.filter(legal_case=self.lc, kind=EventKind.JUDGMENT).exists())

    def test_judgment_file_upload_and_protected_download(self):
        f = SimpleUploadedFile("حكم.pdf", PDF, content_type="application/pdf")
        self.client.post(reverse("cases:judgment_create", args=[self.lc.pk]), self.data(file=f))
        j = Judgment.objects.get()
        self.assertTrue(j.file)
        r = self.client.get(reverse("cases:judgment_file", args=[j.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        r.close()
        self.assertTrue(AuditLog.objects.filter(action="export", object_id=str(j.pk)).exists())
        self.client.logout()
        self.assertEqual(self.client.get(reverse("cases:judgment_file", args=[j.pk])).status_code, 302)

    def test_fake_pdf_and_bad_extension_rejected(self):
        for name, content in [("x.pdf", b"not a pdf at all"), ("x.exe", PDF), ("x.html", b"<script>")]:
            f = SimpleUploadedFile(name, content)
            r = self.client.post(reverse("cases:judgment_create", args=[self.lc.pk]), self.data(file=f))
            self.assertEqual(r.status_code, 200, name)
        self.assertEqual(Judgment.objects.count(), 0)

    def test_oversize_upload_rejected(self):
        big = SimpleUploadedFile("big.pdf", PDF + b"0" * (10 * 1024 * 1024))
        r = self.client.post(reverse("cases:judgment_create", args=[self.lc.pk]), self.data(file=big))
        self.assertEqual(r.status_code, 200)

    def test_download_denied_for_invisible_case(self):
        f = SimpleUploadedFile("a.pdf", PDF)
        self.client.post(reverse("cases:judgment_create", args=[self.lc.pk]), self.data(file=f))
        j = Judgment.objects.get()
        self.client.force_login(make_user("col", "collaborator"))  # غير مسند
        self.assertEqual(self.client.get(reverse("cases:judgment_file", args=[j.pk])).status_code, 404)

    def test_accountant_cannot_add_judgment_or_event(self):
        self.client.force_login(make_user("acc", "accountant"))
        self.assertEqual(self.client.post(reverse("cases:judgment_create", args=[self.lc.pk]), self.data()).status_code, 403)
        self.assertEqual(self.client.post(reverse("cases:event_create", args=[self.lc.pk]), {}).status_code, 403)

    def test_judgment_edit_logs_change(self):
        self.client.post(reverse("cases:judgment_create", args=[self.lc.pk]), self.data())
        j = Judgment.objects.get()
        self.client.post(reverse("cases:judgment_edit", args=[j.pk]), self.data(is_delivered="on"))
        j.refresh_from_db()
        self.assertTrue(j.is_delivered)
        self.assertIn("is_delivered", AuditLog.objects.get(action="update", object_id=str(j.pk)).changes)
