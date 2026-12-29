import tempfile
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings

from apps.lawyers.models import OfficeSettings


class PrivateStorageIsolationTests(TestCase):
    def test_uploads_in_tests_never_touch_the_real_media_folder(self):
        real = Path(settings.PRIVATE_MEDIA_ROOT)
        before = {p for p in real.rglob("*") if p.is_file()} if real.exists() else set()
        with tempfile.TemporaryDirectory() as tmp, override_settings(PRIVATE_MEDIA_ROOT=Path(tmp)):
            cfg = OfficeSettings.load()
            cfg.logo.save("isolation.png", ContentFile(b"\x89PNG\r\n\x1a\n" + b"0" * 20), save=True)
            self.assertTrue(Path(cfg.logo.path).resolve().is_relative_to(Path(tmp).resolve()))
        after = {p for p in real.rglob("*") if p.is_file()} if real.exists() else set()
        self.assertEqual(before, after)
