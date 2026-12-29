from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.cases.models import CaseEvent, EventKind
from apps.core.testing import make_case_file, make_hearing, make_legal_case, make_user
from apps.hearings.models import Hearing
from apps.hearings.selectors import alerts, hearing_summary, visible_hearings


class HearingModelTests(TestCase):
    def setUp(self):
        self.lc = make_legal_case(make_case_file())

    def test_days_remaining_computed_from_today(self):
        self.assertEqual(make_hearing(self.lc, 5).days_remaining, 5)
        self.assertEqual(make_hearing(self.lc, -3).days_remaining, -3)

    def test_needs_outcome_only_for_past_unrecorded(self):
        self.assertTrue(make_hearing(self.lc, -1).needs_outcome)
        self.assertFalse(make_hearing(self.lc, 1).needs_outcome)
        self.assertFalse(make_hearing(self.lc, -1, outcome="حُجزت للمداولة").needs_outcome)
        self.assertFalse(make_hearing(self.lc, -1, is_postponed=True,
                                      next_hearing_date=timezone.localdate()).needs_outcome)

    def test_postponement_requires_next_date(self):
        with self.assertRaises(ValidationError):
            make_hearing(self.lc, 1, is_postponed=True).full_clean()

    def test_next_date_must_be_after_hearing(self):
        h = make_hearing(self.lc, 5, is_postponed=True, next_hearing_date=timezone.localdate())
        with self.assertRaises(ValidationError):
            h.full_clean()


class SummaryAndAlertsTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.lc = make_legal_case(make_case_file(lead_lawyer=self.lead))

    def test_next_hearing_is_nearest_future_open_one(self):
        make_hearing(self.lc, -5)
        far, near = make_hearing(self.lc, 20), make_hearing(self.lc, 3)
        make_hearing(self.lc, 1, outcome="تمت")
        self.assertEqual(hearing_summary(self.lc)["next_hearing"], near)
        self.assertNotEqual(hearing_summary(self.lc)["next_hearing"], far)

    def test_no_next_hearing(self):
        self.assertIsNone(hearing_summary(self.lc)["next_hearing"])

    def test_alert_buckets(self):
        t, tm = make_hearing(self.lc, 0), make_hearing(self.lc, 1)
        wk = make_hearing(self.lc, 4)
        late = make_hearing(self.lc, -2)
        make_hearing(self.lc, 30)
        a = alerts(self.lead)
        self.assertEqual(list(a["today"]), [t])
        self.assertEqual(list(a["tomorrow"]), [tm])
        self.assertEqual(list(a["week"]), [wk])
        self.assertEqual(list(a["late"]), [late])

    def test_stale_cases_detected_and_fresh_ones_not(self):
        from apps.cases.models import LegalCase

        LegalCase.objects.filter(pk=self.lc.pk).update(updated_at=timezone.now() - timedelta(days=45))
        a = alerts(self.lead)
        self.assertEqual([c.pk for c in a["stale"]], [self.lc.pk])
        self.assertGreaterEqual(a["stale"][0].days_idle, 45)
        make_hearing(self.lc, 2)  # نشاط جديد يُنعش القضية
        self.assertEqual(alerts(self.lead)["stale"], [])

    def test_closed_files_are_not_stale(self):
        from apps.cases.models import LegalCase

        self.lc.case_file.status = "closed"
        self.lc.case_file.save()
        LegalCase.objects.filter(pk=self.lc.pk).update(updated_at=timezone.now() - timedelta(days=90))
        self.assertEqual(alerts(self.lead)["stale"], [])

    def test_alerts_respect_visibility(self):
        make_hearing(self.lc, 0)
        collab = make_user("col", "collaborator")
        self.assertEqual(alerts(collab)["today"].count(), 0)


class HearingViewTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.lc = make_legal_case(make_case_file(lead_lawyer=self.lead))
        self.client.force_login(self.lead)

    def form(self, **extra):
        data = {"court": self.lc.court_id, "hearing_date": str(timezone.localdate() + timedelta(days=3)),
                "hearing_time": "09:30", "room": "4", "hearing_type": "", "lawyer": self.lead.pk,
                "outcome": "", "postponement_reason": "", "next_hearing_date": "", "notes": ""}
        data.update(extra)
        return data

    def test_create_hearing_defaults_and_audit(self):
        r = self.client.post(reverse("hearings:create", args=[self.lc.pk]), self.form())
        self.assertEqual(r.status_code, 302)
        h = Hearing.objects.get()
        self.assertEqual(h.created_by, self.lead)
        self.assertTrue(AuditLog.objects.filter(action="create", object_id=str(h.pk)).exists())

    def test_add_button_on_list_and_standalone_create(self):
        page = self.client.get(reverse("hearings:list"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, reverse("hearings:create"))
        form_page = self.client.get(reverse("hearings:create"))
        self.assertEqual(form_page.status_code, 200)
        self.assertContains(form_page, 'name="legal_case"')
        r = self.client.post(reverse("hearings:create"), self.form(legal_case=self.lc.pk))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], reverse("cases:legalcase_detail", args=[self.lc.pk]))
        self.assertEqual(Hearing.objects.get().legal_case_id, self.lc.pk)

    def test_postponement_creates_next_hearing_and_event_once(self):
        h = make_hearing(self.lc, 0)
        nxt = timezone.localdate() + timedelta(days=14)
        data = self.form(hearing_date=str(h.hearing_date), is_postponed="on",
                         postponement_reason="غياب الخصم", next_hearing_date=str(nxt))
        self.client.post(reverse("hearings:edit", args=[h.pk]), data)
        self.client.post(reverse("hearings:edit", args=[h.pk]), data)  # حفظ ثانٍ لا يكرر
        self.assertEqual(Hearing.objects.filter(hearing_date=nxt).count(), 1)
        events = CaseEvent.objects.filter(legal_case=self.lc, kind=EventKind.POSTPONEMENT)
        self.assertEqual(events.count(), 1)
        self.assertIn("غياب الخصم", events.get().reason)

    def test_postponement_without_next_date_rejected(self):
        h = make_hearing(self.lc, 0)
        r = self.client.post(reverse("hearings:edit", args=[h.pk]),
                             self.form(hearing_date=str(h.hearing_date), is_postponed="on"))
        self.assertEqual(r.status_code, 200)
        h.refresh_from_db()
        self.assertFalse(h.is_postponed)

    def test_list_periods(self):
        make_hearing(self.lc, 0)
        make_hearing(self.lc, -2)
        make_hearing(self.lc, 10)
        url = reverse("hearings:list")
        self.assertEqual(self.client.get(url + "?period=today").context["object_list"].count(), 1)
        self.assertEqual(self.client.get(url + "?period=late").context["object_list"].count(), 1)
        self.assertEqual(self.client.get(url + "?period=all").context["object_list"].count(), 3)
        self.assertEqual(self.client.get(url).context["object_list"].count(), 2)

    def test_archive_not_delete(self):
        h = make_hearing(self.lc, 1)
        self.client.post(reverse("hearings:archive", args=[h.pk]))
        h.refresh_from_db()
        self.assertTrue(h.is_archived)
        self.assertEqual(visible_hearings(self.lead).count(), 0)

    def test_permissions(self):
        sec = make_user("sec", "secretary")
        acc = make_user("acc", "accountant")  # بلا صلاحية الجلسات
        self.client.force_login(acc)
        self.assertEqual(self.client.get(reverse("hearings:list")).status_code, 403)
        self.assertEqual(self.client.post(reverse("hearings:create", args=[self.lc.pk]), self.form()).status_code, 403)
        self.client.force_login(sec)  # عرض وإضافة وتعديل، بلا أرشفة
        h = make_hearing(self.lc, 1)
        self.assertEqual(self.client.post(reverse("hearings:archive", args=[h.pk])).status_code, 403)

    def test_scoped_user_cannot_touch_unassigned_hearing(self):
        h = make_hearing(self.lc, 1)
        assistant = make_user("asst", "assistant")
        self.client.force_login(assistant)
        self.assertEqual(self.client.get(reverse("hearings:edit", args=[h.pk])).status_code, 403)  # لا صلاحية تعديل
        self.assertEqual(self.client.post(reverse("hearings:create", args=[self.lc.pk]), self.form()).status_code, 404)
        self.assertEqual(self.client.get(reverse("hearings:list") + "?period=all").context["object_list"].count(), 0)


class HearingFormDefaultsTests(TestCase):
    def test_new_hearing_form_prefills_court_and_lawyer(self):
        lead = make_user("lead", "lead_lawyer")
        lc = make_legal_case(make_case_file(lead_lawyer=lead))
        self.client.force_login(lead)
        r = self.client.get(reverse("hearings:create", args=[lc.pk]))
        self.assertEqual(r.context["form"].fields["court"].initial, lc.court_id)
        self.assertEqual(r.context["form"].fields["lawyer"].initial, lead.pk)
