import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

import tempfile

from apps.core.testing import make_client, make_user
from apps.lawyers.models import LawyerProfile, OfficeSettings

TMP = tempfile.mkdtemp()


def png_bytes(size=(20, 20)):
    buf = io.BytesIO()
    Image.new("RGB", size, "navy").save(buf, "PNG")
    return buf.getvalue()


OFFICE_DATA = {"name": "مكتب الاختبار", "subtitle": "", "address": "", "phone_1": "", "phone_2": "",
               "email": "", "footer_text": "", "client_prefix": "C", "file_prefix": "F",
               "hearing_alert_days": 7, "stale_case_days": 30, "document_hold_days": 30, "receipt_prefix": "F", "tax_id": ""}


@override_settings(PRIVATE_MEDIA_ROOT=TMP)
class OfficeSettingsTests(TestCase):
    def setUp(self):
        self.manager = make_user("boss", "manager")

    def test_load_creates_singleton(self):
        a, b = OfficeSettings.load(), OfficeSettings.load()
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(OfficeSettings.objects.count(), 1)

    def test_secretary_forbidden(self):
        self.client.force_login(make_user("sec", "secretary"))
        self.assertEqual(self.client.get(reverse("lawyers:office")).status_code, 403)
        self.assertEqual(self.client.post(reverse("lawyers:office"), OFFICE_DATA).status_code, 403)

    def test_manager_updates_and_prefix_applies_to_new_clients(self):
        self.client.force_login(self.manager)
        r = self.client.post(reverse("lawyers:office"), OFFICE_DATA)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(OfficeSettings.load().name, "مكتب الاختبار")
        self.assertTrue(make_client().number.startswith("C-"))

    def test_logo_upload_and_protected_serving(self):
        self.client.force_login(self.manager)
        logo = SimpleUploadedFile("logo.png", png_bytes(), content_type="image/png")
        self.client.post(reverse("lawyers:office"), {**OFFICE_DATA, "logo": logo})
        self.assertTrue(OfficeSettings.load().logo)
        page = self.client.get(reverse("lawyers:office"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, reverse("lawyers:logo"))
        r = self.client.get(reverse("lawyers:logo"))
        self.assertEqual(r.status_code, 200)
        r.close()
        self.client.logout()
        self.assertEqual(self.client.get(reverse("lawyers:logo")).status_code, 302)

    def test_non_image_rejected(self):
        self.client.force_login(self.manager)
        bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        r = self.client.post(reverse("lawyers:office"), {**OFFICE_DATA, "logo": bad})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(OfficeSettings.load().logo)

    def test_oversize_image_rejected(self):
        self.client.force_login(self.manager)
        big = SimpleUploadedFile("big.png", png_bytes() + b"0" * (2 * 1024 * 1024), content_type="image/png")
        r = self.client.post(reverse("lawyers:office"), {**OFFICE_DATA, "logo": big})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(OfficeSettings.load().logo)

    def test_lawyer_profile_save(self):
        self.client.force_login(self.manager)
        data = {"full_name": "المحامي", "national_number": "", "jurisdiction": "", "bar_council": "بجاية",
                "address": "", "phone_1": "", "extra_phones": "", "email": "", "extra_info": ""}
        self.assertEqual(self.client.post(reverse("lawyers:lawyer"), data).status_code, 302)
        self.assertEqual(LawyerProfile.load().bar_council, "بجاية")

    def test_private_storage_has_no_url(self):
        with self.assertRaises(ValueError):
            OfficeSettings.load().logo.storage.url("x.png")
