from django.conf import settings
from django.test import SimpleTestCase


class SettingsTests(SimpleTestCase):
    def test_language_and_timezone(self):
        self.assertEqual(settings.LANGUAGE_CODE, "ar")
        self.assertEqual(settings.TIME_ZONE, "Africa/Algiers")
        self.assertTrue(settings.USE_TZ)

    def test_custom_user_model(self):
        self.assertEqual(settings.AUTH_USER_MODEL, "accounts.User")

    def test_atomic_requests_enabled(self):
        self.assertTrue(settings.DATABASES["default"]["ATOMIC_REQUESTS"])

    def test_private_media_is_not_under_static_or_public_paths(self):
        self.assertNotIn(str(settings.STATIC_ROOT), str(settings.PRIVATE_MEDIA_ROOT))
