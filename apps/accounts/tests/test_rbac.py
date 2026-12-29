from django.test import TestCase
from django.urls import reverse

from apps.accounts import services
from apps.accounts.models import Role, User, UserPermissionOverride
from apps.audit.models import AuditLog
from apps.core.testing import PASSWORD, make_user


class RoleSeedTests(TestCase):
    def test_seven_roles_seeded(self):
        self.assertEqual(Role.objects.count(), 7)

    def test_manager_has_everything(self):
        u = make_user("m", "manager")
        self.assertTrue(u.has_app_perm("users.delete"))
        self.assertTrue(u.has_app_perm("finance.export"))

    def test_secretary_can_view_but_not_add_finance(self):
        u = make_user("s", "secretary")
        self.assertTrue(u.has_app_perm("finance.view"))
        self.assertFalse(u.has_app_perm("finance.add"))
        self.assertFalse(u.has_app_perm("users.view"))
        self.assertFalse(u.has_app_perm("cases.confidential"))

    def test_accountant_cannot_see_documents(self):
        u = make_user("a", "accountant")
        self.assertFalse(u.has_app_perm("documents.view"))
        self.assertTrue(u.has_app_perm("finance.add"))

    def test_collaborator_is_scoped(self):
        self.assertTrue(make_user("c", "collaborator").scope_assigned_only)
        self.assertFalse(make_user("m", "manager").scope_assigned_only)

    def test_inactive_user_has_no_perms(self):
        u = make_user("x", "manager")
        u.is_active = False
        u.save()
        self.assertEqual(u.get_app_perms(), set())

    def test_user_without_role_has_no_perms(self):
        self.assertEqual(make_user("n").get_app_perms(), set())


class OverrideTests(TestCase):
    def test_grant_and_revoke_overrides(self):
        u = make_user("s", "secretary")
        services.set_user_permissions(u, (u.role_codenames() - {"clients.add"}) | {"finance.add"})
        u = User.objects.get(pk=u.pk)
        self.assertTrue(u.has_app_perm("finance.add"))
        self.assertFalse(u.has_app_perm("clients.add"))
        self.assertEqual(UserPermissionOverride.objects.filter(user=u).count(), 2)

    def test_unknown_codenames_are_ignored(self):
        u = make_user("s", "secretary")
        services.set_user_permissions(u, u.role_codenames() | {"evil.everything"})
        self.assertFalse(User.objects.get(pk=u.pk).has_app_perm("evil.everything"))


class UserManagementViewTests(TestCase):
    def setUp(self):
        self.manager = make_user("boss", "manager")
        self.secretary = make_user("sec", "secretary")

    def test_secretary_gets_403_on_user_list(self):
        self.client.force_login(self.secretary)
        self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 403)

    def test_secretary_cannot_post_create_user(self):
        self.client.force_login(self.secretary)
        r = self.client.post(reverse("accounts:user_create"), {"username": "hack"})
        self.assertEqual(r.status_code, 403)
        self.assertFalse(User.objects.filter(username="hack").exists())

    def test_anonymous_redirected(self):
        r = self.client.get(reverse("accounts:user_list"))
        self.assertEqual(r.status_code, 302)

    def test_manager_creates_user(self):
        self.client.force_login(self.manager)
        role = Role.objects.get(code="secretary")
        r = self.client.post(reverse("accounts:user_create"), {
            "username": "newbie", "first_name": "نادية", "last_name": "س", "email": "",
            "phone": "", "role": role.pk, "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertEqual(r.status_code, 302)
        u = User.objects.get(username="newbie")
        self.assertTrue(u.check_password(PASSWORD))
        self.assertTrue(AuditLog.objects.filter(action="create", object_id=str(u.pk)).exists())

    def test_weak_password_rejected(self):
        self.client.force_login(self.manager)
        r = self.client.post(reverse("accounts:user_create"), {
            "username": "weak", "password1": "12345678", "password2": "12345678",
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="weak").exists())

    def test_password_reset_by_manager(self):
        self.client.force_login(self.manager)
        new = "An0ther-Str0ng-pw"
        r = self.client.post(reverse("accounts:user_password", args=[self.secretary.pk]),
                             {"new_password1": new, "new_password2": new})
        self.assertEqual(r.status_code, 302)
        self.secretary.refresh_from_db()
        self.assertTrue(self.secretary.check_password(new))
        self.assertTrue(AuditLog.objects.filter(action="password_reset").exists())

    def test_cannot_deactivate_self(self):
        self.client.force_login(self.manager)
        self.client.post(reverse("accounts:user_toggle", args=[self.manager.pk]))
        self.manager.refresh_from_db()
        self.assertTrue(self.manager.is_active)

    def test_cannot_deactivate_last_admin(self):
        other = make_user("boss2", "manager")
        self.client.force_login(self.manager)
        self.client.post(reverse("accounts:user_toggle", args=[other.pk]))  # يوجد مديران: مسموح
        other.refresh_from_db()
        self.assertFalse(other.is_active)
        # الآن manager هو الوحيد الفعّال؛ مدير ثانٍ معطّل لا يُفعَّل تلقائياً
        self.assertTrue(services.would_remove_last_admin(self.manager, deactivate=True))

    def test_cannot_demote_last_admin(self):
        self.client.force_login(self.manager)
        sec_role = Role.objects.get(code="secretary")
        r = self.client.post(reverse("accounts:user_edit", args=[self.manager.pk]), {
            "username": "boss", "first_name": "", "last_name": "", "email": "", "phone": "", "role": sec_role.pk,
        })
        self.assertEqual(r.status_code, 200)
        self.manager.refresh_from_db()
        self.assertEqual(self.manager.role.code, "manager")

    def test_user_permissions_page_saves_overrides(self):
        self.client.force_login(self.manager)
        wanted = list(self.secretary.role_codenames() | {"finance.add"})
        self.client.post(reverse("accounts:user_permissions", args=[self.secretary.pk]), {"perms": wanted})
        u = User.objects.get(pk=self.secretary.pk)
        self.assertTrue(u.has_app_perm("finance.add"))
        self.assertTrue(AuditLog.objects.filter(action="permissions").exists())

    def test_cannot_edit_permissions_of_full_access_user(self):
        self.client.force_login(self.manager)
        r = self.client.post(reverse("accounts:user_permissions", args=[self.manager.pk]), {"perms": []})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(UserPermissionOverride.objects.count(), 0)

    def test_role_permissions_save(self):
        role = Role.objects.create(code="x1", name="دور تجريبي")
        self.client.force_login(self.manager)
        self.client.post(reverse("accounts:role_permissions", args=[role.pk]), {"perms": ["clients.view", "bogus.x"]})
        self.assertEqual(role.codenames(), {"clients.view"})

    def test_manager_role_not_editable(self):
        role = Role.objects.get(code="manager")
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse("accounts:role_edit", args=[role.pk])).status_code, 404)
