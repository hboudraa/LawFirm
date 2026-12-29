from django.test import TestCase
from django.urls import reverse

from apps.audit.models import Action, AuditError, AuditLog
from apps.audit.services import record
from apps.core.testing import PASSWORD, make_user


class AppendOnlyTests(TestCase):
    def setUp(self):
        self.user = make_user("u", "manager")
        self.entry = record(None, Action.CREATE, self.user, {"a": ["", "1"]}, user=self.user)

    def test_cannot_update_instance(self):
        self.entry.object_repr = "x"
        with self.assertRaises(AuditError):
            self.entry.save()

    def test_cannot_delete_instance(self):
        with self.assertRaises(AuditError):
            self.entry.delete()

    def test_cannot_bulk_update_or_delete(self):
        with self.assertRaises(AuditError):
            AuditLog.objects.update(username="x")
        with self.assertRaises(AuditError):
            AuditLog.objects.all().delete()


class LoginAuditTests(TestCase):
    def setUp(self):
        make_user("ali", "secretary")

    def test_login_logout_logged(self):
        self.client.post(reverse("accounts:login"), {"username": "ali", "password": PASSWORD})
        self.assertTrue(AuditLog.objects.filter(action="login", username="ali").exists())
        self.client.post(reverse("accounts:logout"))
        self.assertTrue(AuditLog.objects.filter(action="logout", username="ali").exists())

    def test_failed_login_logged_without_password(self):
        self.client.post(reverse("accounts:login"), {"username": "ali", "password": "bad-secret"})
        entry = AuditLog.objects.get(action="login_failed")
        self.assertEqual(entry.username, "ali")
        self.assertNotIn("bad-secret", str(entry.changes) + entry.object_repr)

    def test_ip_recorded(self):
        self.client.post(reverse("accounts:login"), {"username": "ali", "password": PASSWORD}, REMOTE_ADDR="10.1.2.3")
        self.assertEqual(AuditLog.objects.get(action="login").ip_address, "10.1.2.3")


class AuditViewTests(TestCase):
    def test_only_authorized_see_log(self):
        self.client.force_login(make_user("sec", "secretary"))
        self.assertEqual(self.client.get(reverse("audit:list")).status_code, 403)
        self.client.force_login(make_user("boss", "manager"))
        self.assertEqual(self.client.get(reverse("audit:list")).status_code, 200)
