from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.core.testing import make_case_file, make_client, make_task, make_user
from apps.tasks.models import Task, TaskStatus
from apps.tasks.selectors import my_open_tasks, overdue_tasks, visible_tasks

today = timezone.localdate


class TaskModelTests(TestCase):
    def setUp(self):
        self.u = make_user("lead", "lead_lawyer")

    def test_overdue_is_computed_not_stored(self):
        late, ok, done = make_task(self.u, days=-2), make_task(self.u, days=3), make_task(self.u, days=-5)
        Task.objects.filter(pk=done.pk).update(status=TaskStatus.DONE)
        done.refresh_from_db()
        self.assertTrue(late.is_overdue)
        self.assertFalse(ok.is_overdue)
        self.assertFalse(done.is_overdue)
        self.assertEqual(late.status, TaskStatus.NEW)
        self.assertEqual(late.days_left, -2)

    def test_no_due_date_never_overdue(self):
        self.assertFalse(make_task(self.u).is_overdue)

    def test_due_before_start_rejected(self):
        t = Task(title="x", assignee=self.u, start_date=today(), due_date=today() - timedelta(days=1))
        with self.assertRaises(ValidationError):
            t.full_clean()

    def test_status_not_editable_field(self):
        self.assertFalse(Task._meta.get_field("status").editable)


class TaskViewTests(TestCase):
    def setUp(self):
        self.lead = make_user("lead", "lead_lawyer")
        self.client.force_login(self.lead)

    def data(self, **extra):
        d = {"title": "إيداع مذكرة", "description": "", "case_file": "", "client": "", "assignee": self.lead.pk,
             "start_date": "", "due_date": str(today() + timedelta(days=2)), "priority": "high", "notes": ""}
        d.update(extra)
        return d

    def test_create_with_file_and_audit(self):
        f = make_case_file()
        r = self.client.post(reverse("tasks:create"), self.data(case_file=f.pk, client=f.clients.first().pk))
        self.assertEqual(r.status_code, 302)
        t = Task.objects.get()
        self.assertEqual((t.status, t.created_by, t.case_file), (TaskStatus.NEW, self.lead, f))
        self.assertTrue(AuditLog.objects.filter(action="create", object_id=str(t.pk)).exists())

    def test_prefill_file_from_query(self):
        f = make_case_file()
        r = self.client.get(reverse("tasks:create") + f"?file={f.pk}")
        self.assertEqual(str(r.context["form"].initial["case_file"]), str(f.pk))

    def test_status_cannot_be_forged_through_form(self):
        self.client.post(reverse("tasks:create"), self.data(status="done"))
        self.assertEqual(Task.objects.get().status, TaskStatus.NEW)

    def test_status_workflow_and_completed_at(self):
        t = make_task(self.lead)
        url = lambda a: reverse("tasks:status", args=[t.pk, a])  # noqa: E731
        self.client.post(url("start"))
        t.refresh_from_db()
        self.assertEqual(t.status, TaskStatus.IN_PROGRESS)
        self.client.post(url("done"))
        t.refresh_from_db()
        self.assertEqual(t.status, TaskStatus.DONE)
        self.assertIsNotNone(t.completed_at)
        self.client.post(url("start"))  # غير مسموح بعد الإنجاز
        t.refresh_from_db()
        self.assertEqual(t.status, TaskStatus.DONE)
        self.client.post(url("reopen"))
        t.refresh_from_db()
        self.assertEqual((t.status, t.completed_at), (TaskStatus.NEW, None))
        self.assertEqual(AuditLog.objects.filter(action="update", object_id=str(t.pk)).count(), 3)

    def test_unknown_action_rejected(self):
        t = make_task(self.lead)
        self.assertEqual(self.client.post(reverse("tasks:status", args=[t.pk, "explode"])).status_code, 400)

    def test_open_redirect_blocked(self):
        t = make_task(self.lead)
        r = self.client.post(reverse("tasks:status", args=[t.pk, "start"]), {"next": "https://evil.example/"})
        self.assertEqual(r.url, reverse("tasks:list"))

    def test_list_filters(self):
        other = make_user("sec", "secretary")
        make_task(self.lead, "أ", days=-1)
        make_task(self.lead, "ب", days=5, priority="urgent")
        make_task(other, "ج", days=1)
        done = make_task(self.lead, "د")
        Task.objects.filter(pk=done.pk).update(status=TaskStatus.DONE)
        url = reverse("tasks:list")
        titles = lambda qs: sorted(t.title for t in qs)  # noqa: E731
        self.assertEqual(titles(self.client.get(url).context["object_list"]), ["أ", "ب", "ج"])
        self.assertEqual(titles(self.client.get(url + "?status=overdue").context["object_list"]), ["أ"])
        self.assertEqual(titles(self.client.get(url + "?mine=1").context["object_list"]), ["أ", "ب"])
        self.assertEqual(titles(self.client.get(url + f"?assignee={other.pk}").context["object_list"]), ["ج"])
        self.assertEqual(titles(self.client.get(url + "?priority=urgent").context["object_list"]), ["ب"])
        self.assertEqual(titles(self.client.get(url + "?status=done").context["object_list"]), ["د"])
        self.assertEqual(titles(self.client.get(url + "?status=all").context["object_list"]), ["أ", "ب", "ج", "د"])

    def test_archive_toggle(self):
        t = make_task(self.lead)
        self.client.post(reverse("tasks:archive", args=[t.pk]))
        t.refresh_from_db()
        self.assertTrue(t.is_archived)
        self.assertEqual(visible_tasks(self.lead).count(), 0)


class TaskScopeTests(TestCase):
    def setUp(self):
        self.col = make_user("col", "collaborator")
        self.lead = make_user("lead", "lead_lawyer")
        self.mine = make_case_file(lead_lawyer=self.col)
        self.other = make_case_file()

    def test_scoped_user_sees_own_and_assigned_file_tasks_only(self):
        a = make_task(self.col, "مسندة لي", case_file=self.other, created_by=self.lead)
        b = make_task(self.lead, "ملف لي", case_file=self.mine)
        make_task(self.lead, "ملف غيري", case_file=self.other)
        make_task(self.lead, "عامة للمكتب")
        self.assertEqual({t.pk for t in visible_tasks(self.col)}, {a.pk, b.pk})

    def test_non_scoped_user_sees_office_tasks(self):
        make_task(self.lead, "عامة")
        self.assertEqual(visible_tasks(self.lead).count(), 1)

    def test_confidential_file_tasks_hidden_unless_assigned_to_you(self):
        secret = make_case_file(is_confidential=True)
        sec = make_user("sec", "secretary")
        make_task(self.lead, "سرية", case_file=secret)
        self.assertEqual(visible_tasks(sec).count(), 0)
        make_task(self.lead, "مسندة للسكرتير", case_file=secret, created_by=self.lead).assignee = sec
        Task.objects.filter(title="مسندة للسكرتير").update(assignee=sec)
        self.assertEqual(visible_tasks(sec).count(), 1)

    def test_accountant_has_no_task_access(self):
        self.client.force_login(make_user("acc", "accountant"))
        self.assertEqual(self.client.get(reverse("tasks:list")).status_code, 403)

    def test_cannot_change_status_of_invisible_task(self):
        t = make_task(self.lead, "x", case_file=self.other)
        self.client.force_login(self.col)
        self.assertEqual(self.client.post(reverse("tasks:status", args=[t.pk, "done"])).status_code, 404)
        t.refresh_from_db()
        self.assertEqual(t.status, TaskStatus.NEW)

    def test_collaborator_cannot_link_unassigned_file(self):
        self.client.force_login(self.col)
        r = self.client.post(reverse("tasks:create"), {
            "title": "x", "assignee": self.col.pk, "case_file": self.other.pk, "priority": "normal"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Task.objects.count(), 0)

    def test_dashboard_selectors(self):
        make_task(self.lead, "متأخرة", days=-3)
        make_task(self.lead, "عادية", days=3)
        self.assertEqual(my_open_tasks(self.lead).count(), 2)
        self.assertEqual(overdue_tasks(self.lead).count(), 1)
        self.client.force_login(self.lead)
        r = self.client.get(reverse("core:home"))
        self.assertEqual(dict(r.context["stats"])["مهامي المفتوحة"], 2)
        self.assertEqual(r.context["overdue_tasks_count"], 1)
