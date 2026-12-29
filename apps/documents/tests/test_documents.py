import tempfile
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.core.testing import make_case_file, make_client, make_document, make_user
from apps.documents import services
from apps.documents.models import CaseDocument, DocStatus, DocumentMovement, ImmutableError, MovementKind
from apps.documents.selectors import overdue_documents, visible_documents

TMP = tempfile.mkdtemp()
PDF = b"%PDF-1.4\n%test\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
today = timezone.localdate


class ServiceTests(TestCase):
    def setUp(self):
        self.user = make_user("lead", "lead_lawyer")
        self.doc = make_document(make_case_file(), self.user)

    def test_creation_logs_receipt_movement(self):
        m = self.doc.movements.get()
        self.assertEqual(m.kind, MovementKind.RECEIVED)
        self.assertEqual(m.receipt_number, f"RD-{today().year}-0001")
        self.assertEqual(self.doc.status, DocStatus.AT_OFFICE)
        self.assertEqual(self.doc.received_by, self.user)

    def test_receipt_numbers_sequential_and_separate_per_kind(self):
        second = make_document(make_case_file(), self.user)
        self.assertTrue(second.movements.get().receipt_number.endswith("-0002"))
        m = services.register_movement(self.doc, MovementKind.RETURNED_CLIENT, today(), self.user)
        self.assertEqual(m.receipt_number, f"RR-{today().year}-0001")

    def test_full_cycle_court_then_client(self):
        services.register_movement(self.doc, MovementKind.SUBMITTED_COURT, today(), self.user)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.status, DocStatus.AT_COURT)
        services.register_movement(self.doc, MovementKind.RETRIEVED_COURT, today(), self.user)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.status, DocStatus.AT_OFFICE)
        services.register_movement(self.doc, MovementKind.RETURNED_CLIENT, today(), self.user)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.status, DocStatus.RETURNED)
        self.assertEqual(self.doc.movements.count(), 4)

    def test_court_submission_has_no_receipt(self):
        m = services.register_movement(self.doc, MovementKind.SUBMITTED_COURT, today(), self.user)
        self.assertEqual(m.receipt_number, "")

    def test_cannot_return_while_at_court(self):
        services.register_movement(self.doc, MovementKind.SUBMITTED_COURT, today(), self.user)
        with self.assertRaises(ValidationError):
            services.register_movement(self.doc, MovementKind.RETURNED_CLIENT, today(), self.user)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.status, DocStatus.AT_COURT)

    def test_returned_document_accepts_no_more_movements(self):
        services.register_movement(self.doc, MovementKind.RETURNED_CLIENT, today(), self.user)
        for kind in MovementKind.values:
            with self.assertRaises(ValidationError):
                services.register_movement(self.doc, kind, today(), self.user)

    def test_future_and_backdated_movements_rejected(self):
        with self.assertRaises(ValidationError):
            services.register_movement(self.doc, MovementKind.RETURNED_CLIENT, today() + timedelta(days=1), self.user)
        services.register_movement(self.doc, MovementKind.SUBMITTED_COURT, today(), self.user)
        with self.assertRaises(ValidationError):
            services.register_movement(self.doc, MovementKind.RETRIEVED_COURT, today() - timedelta(days=5), self.user)

    def test_failed_movement_leaves_no_trace(self):
        before = DocumentMovement.objects.count()
        with self.assertRaises(ValidationError):
            services.register_movement(self.doc, MovementKind.RETRIEVED_COURT, today(), self.user)
        self.assertEqual(DocumentMovement.objects.count(), before)

    def test_movements_are_immutable(self):
        m = self.doc.movements.get()
        m.notes = "x"
        with self.assertRaises(ImmutableError):
            m.save()
        with self.assertRaises(ImmutableError):
            m.delete()

    def test_status_is_not_an_editable_field(self):
        self.assertFalse(CaseDocument._meta.get_field("status").editable)
        self.assertFalse(CaseDocument._meta.get_field("received_by").editable)


class OverdueTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.f = make_case_file()

    def test_expected_date_in_past_is_overdue(self):
        d = make_document(self.f, self.lead, expected_return_on=today() - timedelta(days=1), received_days_ago=5)
        self.assertEqual(list(overdue_documents(self.lead)), [d])

    def test_future_expected_date_not_overdue_even_if_old(self):
        make_document(self.f, self.lead, expected_return_on=today() + timedelta(days=3), received_days_ago=90)
        self.assertEqual(overdue_documents(self.lead).count(), 0)

    def test_without_expected_date_uses_hold_days(self):
        make_document(self.f, self.lead, received_days_ago=10)
        old = make_document(self.f, self.lead, received_days_ago=31)
        self.assertEqual(list(overdue_documents(self.lead)), [old])

    def test_returned_documents_are_not_overdue(self):
        d = make_document(self.f, self.lead, received_days_ago=90)
        services.register_movement(d, MovementKind.RETURNED_CLIENT, today(), self.lead)
        self.assertEqual(overdue_documents(self.lead).count(), 0)


@override_settings(PRIVATE_MEDIA_ROOT=TMP)
class ViewTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.f = make_case_file(lead_lawyer=self.lead)
        self.client.force_login(self.lead)

    def form(self, **extra):
        d = {"client": self.f.clients.first().pk, "name": "شهادة ميلاد", "document_type": "", "nature": "original",
             "received_on": str(today()), "expected_return_on": "", "notes": ""}
        d.update(extra)
        return d

    def test_create_document_flow_with_audit(self):
        r = self.client.post(reverse("documents:create", args=[self.f.pk]), self.form())
        self.assertEqual(r.status_code, 302)
        doc = CaseDocument.objects.get()
        self.assertEqual(doc.created_by, self.lead)
        self.assertTrue(AuditLog.objects.filter(action="create", object_id=str(doc.pk)).exists())
        self.assertContains(self.client.get(r["Location"]), "RD-")

    def test_client_must_belong_to_file(self):
        stranger = make_client("غريب", "عني")
        r = self.client.post(reverse("documents:create", args=[self.f.pk]), self.form(client=stranger.pk))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(CaseDocument.objects.count(), 0)

    def test_future_received_date_rejected(self):
        r = self.client.post(reverse("documents:create", args=[self.f.pk]),
                             self.form(received_on=str(today() + timedelta(days=2))))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(CaseDocument.objects.count(), 0)

    def test_edit_cannot_change_nature_or_status(self):
        doc = make_document(self.f, self.lead, nature="original")
        r = self.client.post(reverse("documents:edit", args=[doc.pk]),
                             {"name": "اسم جديد", "document_type": "", "expected_return_on": "", "notes": "",
                              "nature": "copy", "status": "returned"})
        self.assertEqual(r.status_code, 302)
        doc.refresh_from_db()
        self.assertEqual(doc.name, "اسم جديد")
        self.assertEqual(doc.nature, "original")
        self.assertEqual(doc.status, DocStatus.AT_OFFICE)

    def test_movement_view_flow_and_return_receipt(self):
        doc = make_document(self.f, self.lead)
        url = reverse("documents:movement", args=[doc.pk])
        r = self.client.post(url, {"kind": "returned_client", "movement_date": str(today()), "court": "", "notes": "سُلّمت باليد"})
        self.assertEqual(r.status_code, 302)
        doc.refresh_from_db()
        self.assertEqual(doc.status, DocStatus.RETURNED)
        m = doc.movements.get(kind="returned_client")
        self.assertTrue(m.receipt_number.startswith("RR-"))
        self.assertEqual(self.client.get(url).status_code, 302)  # لا حركات بعد الإرجاع

    def test_movement_form_offers_only_allowed_kinds(self):
        doc = make_document(self.f, self.lead)
        r = self.client.get(reverse("documents:movement", args=[doc.pk]))
        offered = {v for v, _ in r.context["form"].fields["kind"].choices}
        self.assertEqual(offered, {"submitted_court", "returned_client"})
        r = self.client.post(reverse("documents:movement", args=[doc.pk]),
                             {"kind": "retrieved_court", "movement_date": str(today())})
        self.assertEqual(r.status_code, 200)  # خيار غير مسموح
        doc.refresh_from_db()
        self.assertEqual(doc.status, DocStatus.AT_OFFICE)

    def test_receipt_print_logged_and_rendered(self):
        doc = make_document(self.f, self.lead)
        m = doc.movements.get()
        r = self.client.get(reverse("documents:receipt", args=[m.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, m.receipt_number)
        self.assertContains(r, "وصل استلام وثيقة")
        self.assertTrue(AuditLog.objects.filter(action="print", object_id=str(doc.pk)).exists())

    def test_court_movement_has_no_receipt_page(self):
        doc = make_document(self.f, self.lead)
        m = services.register_movement(doc, MovementKind.SUBMITTED_COURT, today(), self.lead)
        self.assertEqual(self.client.get(reverse("documents:receipt", args=[m.pk])).status_code, 404)

    def test_receipt_needs_print_permission(self):
        doc = make_document(self.f, self.lead)
        m = doc.movements.get()
        col = make_user("col", "collaborator")  # يرى الوثائق لكن بلا صلاحية الطباعة
        self.f.assistant = col
        self.f.save()
        self.client.force_login(col)
        self.assertEqual(self.client.get(reverse("documents:detail", args=[doc.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("documents:receipt", args=[m.pk])).status_code, 403)

    def test_archive_only_after_return(self):
        doc = make_document(self.f, self.lead)
        self.client.post(reverse("documents:archive", args=[doc.pk]))
        doc.refresh_from_db()
        self.assertFalse(doc.is_archived)
        services.register_movement(doc, MovementKind.RETURNED_CLIENT, today(), self.lead)
        self.client.post(reverse("documents:archive", args=[doc.pk]))
        doc.refresh_from_db()
        self.assertTrue(doc.is_archived)
        self.assertEqual(visible_documents(self.lead).count(), 0)

    def test_upload_valid_and_protected_download(self):
        pdf = SimpleUploadedFile("عقد.pdf", PDF, content_type="application/pdf")
        self.client.post(reverse("documents:create", args=[self.f.pk]), self.form(file=pdf))
        doc = CaseDocument.objects.get()
        page = self.client.get(reverse("documents:edit", args=[doc.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, reverse("documents:file", args=[doc.pk]))
        r = self.client.get(reverse("documents:file", args=[doc.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        r.close()
        self.client.logout()
        self.assertEqual(self.client.get(reverse("documents:file", args=[doc.pk])).status_code, 302)

    def test_fake_files_rejected(self):
        for name, body in [("a.pdf", b"nope"), ("a.exe", PDF), ("a.svg", b"<svg onload=alert(1)>")]:
            r = self.client.post(reverse("documents:create", args=[self.f.pk]),
                                 self.form(file=SimpleUploadedFile(name, body)))
            self.assertEqual(r.status_code, 200, name)
        self.assertEqual(CaseDocument.objects.count(), 0)

    def test_list_filters(self):
        make_document(self.f, self.lead, nature="copy", name="نسخة")
        orig = make_document(self.f, self.lead, nature="original", name="أصل", received_days_ago=40)
        url = reverse("documents:list")
        self.assertEqual(self.client.get(url + "?nature=original").context["object_list"].count(), 1)
        self.assertEqual(list(self.client.get(url + "?status=overdue").context["object_list"]), [orig])
        services.register_movement(orig, MovementKind.RETURNED_CLIENT, today(), self.lead)
        self.assertEqual(self.client.get(url + "?status=unreturned").context["object_list"].count(), 1)
        self.assertEqual(self.client.get(url + "?status=returned").context["object_list"].count(), 1)
        self.assertEqual(self.client.get(url + "?q=نسخة").context["object_list"].count(), 1)

    def test_pages_show_documents(self):
        doc = make_document(self.f, self.lead)
        cl = self.f.clients.first()
        self.assertContains(self.client.get(reverse("cases:detail", args=[self.f.pk])), doc.name)
        self.assertContains(self.client.get(reverse("clients:detail", args=[cl.pk])), doc.name)
        dash = self.client.get(reverse("core:home"))
        self.assertEqual(dict(dash.context["stats"])["وثائق غير مستردة"], 1)


class PermissionAndScopeTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.f = make_case_file()
        self.doc = make_document(self.f, self.lead)

    def test_accountant_has_no_access(self):
        self.client.force_login(make_user("acc", "accountant"))
        for url in [reverse("documents:list"), reverse("documents:detail", args=[self.doc.pk]),
                    reverse("documents:create", args=[self.f.pk])]:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_scoped_assistant_cannot_see_or_create_on_unassigned_file(self):
        asst = make_user("asst", "assistant")
        self.client.force_login(asst)
        self.assertEqual(self.client.get(reverse("documents:detail", args=[self.doc.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("documents:create", args=[self.f.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("documents:file", args=[self.doc.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("documents:list")).context["object_list"].count(), 0)

    def test_confidential_file_documents_hidden_from_secretary(self):
        secret = make_case_file(is_confidential=True)
        d = make_document(secret, self.lead)
        self.client.force_login(make_user("sec", "secretary"))
        self.assertEqual(self.client.get(reverse("documents:detail", args=[d.pk])).status_code, 404)

    def test_secretary_can_add_and_move_but_not_archive(self):
        sec = make_user("sec", "secretary")
        self.client.force_login(sec)
        self.assertEqual(self.client.get(reverse("documents:create", args=[self.f.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("documents:movement", args=[self.doc.pk])).status_code, 200)
        self.assertEqual(self.client.post(reverse("documents:archive", args=[self.doc.pk])).status_code, 403)

    def test_collaborator_cannot_add_or_move(self):
        col = make_user("col", "collaborator")
        self.f.lead_lawyer = col
        self.f.save()
        self.client.force_login(col)
        self.assertEqual(self.client.get(reverse("documents:create", args=[self.f.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("documents:movement", args=[self.doc.pk]), {}).status_code, 403)
