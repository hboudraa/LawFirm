from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.cases.models import CaseFile, CaseParty, CaseStage, CaseType, Court, LegalCase
from apps.cases.selectors import visible_case_files
from apps.cases.services import opponent_matches_client
from apps.core.testing import make_case_file, make_client, make_legal_case, make_party, make_user


class CaseFileModelTests(TestCase):
    def test_number_format_and_sequence(self):
        year = timezone.localdate().year
        a, b = make_case_file(), make_case_file()
        self.assertEqual(a.number, f"D-{year}-0001")
        self.assertEqual(b.number, f"D-{year}-0002")

    def test_sequence_restarts_per_year(self):
        f = make_case_file(opened_on=timezone.datetime(2024, 5, 1).date())
        self.assertEqual(f.number, "D-2024-0001")

    def test_duplicate_court_case_number_rejected(self):
        f = make_case_file()
        make_legal_case(f, "55/26")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_legal_case(make_case_file(), "55/26")

    def test_blank_case_numbers_allowed_twice(self):
        f = make_case_file()
        make_legal_case(f, "")
        make_legal_case(f, "")
        self.assertEqual(LegalCase.objects.count(), 2)

    def test_seeded_lookups_present(self):
        self.assertEqual(CaseType.objects.count(), 9)
        self.assertEqual(CaseStage.objects.count(), 5)


class VisibilityTests(TestCase):
    def setUp(self):
        self.collab = make_user("col", "collaborator")
        self.assistant = make_user("asst", "assistant")
        self.secretary = make_user("sec", "secretary")
        self.lead = make_user("lead", "lead_lawyer")
        self.accountant = make_user("acc", "accountant")
        self.mine = make_case_file(lead_lawyer=self.collab)
        self.assisted = make_case_file(assistant=self.assistant)
        self.secret = make_case_file(is_confidential=True)
        self.plain = make_case_file()

    def numbers(self, user):
        return set(visible_case_files(user).values_list("pk", flat=True))

    def test_collaborator_sees_only_assigned(self):
        self.assertEqual(self.numbers(self.collab), {self.mine.pk})

    def test_assistant_sees_only_assigned(self):
        self.assertEqual(self.numbers(self.assistant), {self.assisted.pk})

    def test_secretary_does_not_see_confidential(self):
        self.assertEqual(self.numbers(self.secretary), {self.mine.pk, self.assisted.pk, self.plain.pk})

    def test_lead_lawyer_sees_everything(self):
        self.assertEqual(len(self.numbers(self.lead)), 4)

    def test_assigned_user_sees_confidential_file_assigned_to_them(self):
        self.secret.assistant = self.secretary
        self.secret.save()
        self.assertIn(self.secret.pk, self.numbers(self.secretary))

    def test_archived_hidden_by_default(self):
        self.plain.is_archived = True
        self.plain.save()
        self.assertNotIn(self.plain.pk, self.numbers(self.lead))

    def test_user_without_perm_sees_nothing(self):
        self.assertEqual(self.numbers(make_user("nobody")), set())

    def test_idor_detail_is_404(self):
        self.client.force_login(self.collab)
        self.assertEqual(self.client.get(reverse("cases:detail", args=[self.plain.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("cases:detail", args=[self.mine.pk])).status_code, 200)

    def test_idor_confidential_detail_404_for_secretary(self):
        self.client.force_login(self.secretary)
        self.assertEqual(self.client.get(reverse("cases:detail", args=[self.secret.pk])).status_code, 404)

    def test_idor_on_nested_objects(self):
        lc = make_legal_case(self.plain)
        party = make_party(lc)
        self.client.force_login(self.collab)  # لا يملك صلاحية add/change على الأطراف أو لا يرى الملف
        self.assertIn(self.client.get(reverse("cases:legalcase_edit", args=[lc.pk])).status_code, (403, 404))
        self.assertIn(self.client.get(reverse("cases:party_edit", args=[party.pk])).status_code, (403, 404))
        self.assertEqual(self.client.post(reverse("cases:party_create", args=[lc.pk]), {}).status_code, 403)
        self.assertEqual(self.client.get(reverse("cases:legalcase_create", args=[self.plain.pk])).status_code, 403)

    def test_idor_on_nested_objects_for_user_with_add_permission(self):
        lc = make_legal_case(self.plain)  # ملف غير مسند للمساعد
        self.client.force_login(self.assistant)  # يملك cases.add لكنه مقيّد بالمسند إليه
        self.assertEqual(self.client.post(reverse("cases:party_create", args=[lc.pk]), {}).status_code, 404)
        self.assertEqual(self.client.get(reverse("cases:legalcase_create", args=[self.plain.pk])).status_code, 404)

    def test_accountant_view_only(self):
        self.client.force_login(self.accountant)
        self.assertEqual(self.client.get(reverse("cases:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("cases:create")).status_code, 403)

    def test_list_search_by_party_name(self):
        lc = make_legal_case(self.plain)
        make_party(lc, name="خصم نادر")
        self.client.force_login(self.lead)
        r = self.client.get(reverse("cases:list") + "?q=نادر")
        self.assertEqual([f.pk for f in r.context["object_list"]], [self.plain.pk])


class CaseWorkflowTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.client.force_login(self.lead)
        self.c1 = make_client()

    def test_create_file_with_multiple_clients(self):
        c2 = make_client("سعيد", "مراد")
        r = self.client.post(reverse("cases:create"), {
            "opened_on": "2026-01-10", "status": "open", "clients": [self.c1.pk, c2.pk],
            "lead_lawyer": self.lead.pk, "assistant": "", "notes": "",
        })
        self.assertEqual(r.status_code, 302)
        f = CaseFile.objects.get()
        self.assertEqual(f.clients.count(), 2)
        self.assertEqual(f.created_by, self.lead)
        self.assertTrue(f.number.startswith("D-2026-"))

    def test_file_requires_a_client(self):
        r = self.client.post(reverse("cases:create"), {"opened_on": "2026-01-10", "status": "open"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(CaseFile.objects.count(), 0)

    def test_add_legal_case_and_parties_flow(self):
        f = make_case_file(self.c1)
        court = Court.objects.create(name="محكمة بجاية")
        r = self.client.post(reverse("cases:legalcase_create", args=[f.pk]), {
            "court": court.pk, "case_number": "10/26", "case_type": CaseType.objects.first().pk,
            "stage": CaseStage.objects.first().pk, "subject": "نزاع", "first_hearing_date": "2026-02-01", "notes": "",
        })
        self.assertEqual(r.status_code, 302)
        lc = LegalCase.objects.get()
        self.client.post(reverse("cases:party_create", args=[lc.pk]), {
            "side": "client", "name": "أحمد بن علي", "capacity": "plaintiff",
            "linked_client": self.c1.pk, "mandate_date": "2026-01-05", "is_detained": "",
        })
        self.client.post(reverse("cases:party_create", args=[lc.pk]), {
            "side": "opponent", "name": "طرف مقابل", "capacity": "defendant",
        })
        self.assertEqual(lc.parties.count(), 2)
        detail = self.client.get(reverse("cases:detail", args=[f.pk]))
        self.assertNotContains(detail, "يلزم تسجيل طرف موكِّل وخصم")

    def test_detail_warns_when_a_side_is_missing(self):
        f = make_case_file(self.c1)
        lc = make_legal_case(f)
        make_party(lc, side="client", name="موكل", capacity="plaintiff")
        self.assertContains(self.client.get(reverse("cases:detail", args=[f.pk])), "يلزم تسجيل طرف موكِّل وخصم")

    def test_opponent_cannot_have_linked_client_or_mandate(self):
        f = make_case_file(self.c1)
        lc = make_legal_case(f)
        self.client.post(reverse("cases:party_create", args=[lc.pk]), {
            "side": "opponent", "name": "خصم", "capacity": "defendant",
            "linked_client": self.c1.pk, "mandate_date": "2026-01-05",
        })
        p = CaseParty.objects.get()
        self.assertIsNone(p.linked_client)
        self.assertIsNone(p.mandate_date)

    def test_conflict_warning_when_opponent_matches_client(self):
        make_client("سعيد", "مراد")
        f = make_case_file(self.c1)
        lc = make_legal_case(f)
        r = self.client.post(reverse("cases:party_create", args=[lc.pk]), {
            "side": "opponent", "name": "سعيد مراد", "capacity": "defendant",
        }, follow=True)
        self.assertContains(r, "تضارب مصالح")

    def test_no_conflict_warning_for_unrelated_name(self):
        self.assertFalse(opponent_matches_client("اسم غير موجود"))
        self.assertTrue(opponent_matches_client("  أحمد   بن علي "))
        self.assertTrue(opponent_matches_client("بن علي أحمد"))

    def test_party_archive_not_delete(self):
        f = make_case_file(self.c1)
        p = make_party(make_legal_case(f))
        self.client.post(reverse("cases:party_archive", args=[p.pk]))
        p.refresh_from_db()
        self.assertTrue(p.is_archived)
        self.assertEqual(CaseParty.objects.count(), 1)

    def test_archive_file_and_audit(self):
        f = make_case_file(self.c1)
        self.client.post(reverse("cases:archive", args=[f.pk]))
        f.refresh_from_db()
        self.assertTrue(f.is_archived)
        self.assertTrue(AuditLog.objects.filter(action="archive", object_id=str(f.pk)).exists())

    def test_edit_file_logs_changes(self):
        f = make_case_file(self.c1)
        r = self.client.post(reverse("cases:edit", args=[f.pk]), {
            "opened_on": str(f.opened_on), "status": "closed", "clients": [self.c1.pk],
            "lead_lawyer": "", "assistant": "", "notes": "",
        })
        self.assertEqual(r.status_code, 302)
        self.assertIn("status", AuditLog.objects.get(action="update", object_id=str(f.pk)).changes)

    def test_delete_protected_relations(self):
        f = make_case_file(self.c1)
        make_legal_case(f)
        from django.db.models import ProtectedError
        with self.assertRaises(ProtectedError):
            f.delete()


class LookupSettingsTests(TestCase):
    def test_manager_creates_court_and_toggles(self):
        self.client.force_login(make_user("boss", "manager"))
        r = self.client.post(reverse("core:lookup_create", args=["courts"]),
                             {"name": "مجلس قضاء بجاية", "court_type": "council", "wilaya": "بجاية", "is_active": "on"})
        self.assertEqual(r.status_code, 302)
        court = Court.objects.get(name="مجلس قضاء بجاية")
        self.client.post(reverse("core:lookup_toggle", args=["courts", court.pk]))
        court.refresh_from_db()
        self.assertFalse(court.is_active)

    def test_secretary_forbidden_on_lookups(self):
        self.client.force_login(make_user("sec", "secretary"))
        self.assertEqual(self.client.get(reverse("core:lookup_list", args=["courts"])).status_code, 403)

    def test_unknown_lookup_key_404(self):
        self.client.force_login(make_user("boss", "manager"))
        self.assertEqual(self.client.get(reverse("core:lookup_list", args=["nope"])).status_code, 404)

    def test_settings_hub_visibility(self):
        self.client.force_login(make_user("sec", "secretary"))
        self.assertEqual(self.client.get(reverse("core:settings")).status_code, 403)
        self.client.force_login(make_user("boss", "manager"))
        self.assertEqual(self.client.get(reverse("core:settings")).status_code, 200)

    def test_nav_shows_only_allowed_items(self):
        self.client.force_login(make_user("acc", "accountant"))
        r = self.client.get(reverse("core:home"))
        labels = [i["label"] for i in r.context["nav_items"]]
        self.assertIn("الموكلون", labels)
        self.assertNotIn("الإعدادات", labels)
        self.assertNotIn("سجل النشاطات", labels)
