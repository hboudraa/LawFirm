import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class UserModelTests(TestCase):
    def test_primary_key_is_uuid(self):
        user = User.objects.create_user("ali", password="Str0ng-pass-123")
        self.assertIsInstance(user.pk, uuid.UUID)

    def test_two_users_get_distinct_pks(self):
        a = User.objects.create_user("a", password="Str0ng-pass-123")
        b = User.objects.create_user("b", password="Str0ng-pass-123")
        self.assertNotEqual(a.pk, b.pk)


class AuthFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("ali", password="Str0ng-pass-123", first_name="علي")

    def test_home_requires_login(self):
        response = self.client.get(reverse("core:home"))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next=/")

    def test_login_page_is_arabic_rtl(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'dir="rtl"')
        self.assertContains(response, 'lang="ar"')
        self.assertContains(response, "تسجيل الدخول")

    def test_login_success_redirects_home(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "ali", "password": "Str0ng-pass-123"}
        )
        self.assertRedirects(response, reverse("core:home"))

    def test_login_wrong_password_shows_arabic_error(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "ali", "password": "wrong"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "alert-danger")
        self.assertNotContains(response, "Please enter a correct")

    def test_inactive_user_cannot_login(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        response = self.client.post(
            reverse("accounts:login"), {"username": "ali", "password": "Str0ng-pass-123"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_logout_post_ends_session(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_home_shows_user_name_when_logged_in(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "علي")
        self.assertContains(response, "تسجيل الخروج")
