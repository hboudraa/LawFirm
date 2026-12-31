import io
import json
import tarfile
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import skipUnless

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.backups import service
from apps.backups.crypto import encrypt_stream
from apps.backups.models import BackupRecord
from apps.clients.models import Client
from apps.core.testing import make_client, make_user

PW = "عبارة-اختبار-قوية-987"


def settings_for(tmp, **extra):
    base = Path(tmp)
    return override_settings(BACKUP_DIR=base / "backups", PRIVATE_MEDIA_ROOT=base / "media",
                             BACKUP_PASSPHRASE=PW, BACKUP_COPY_DIR="", **extra)


class _TmpMixin:
    def setUp(self):
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "media" / "documents").mkdir(parents=True)
        (self.root / "media" / "documents" / "عقد.pdf").write_bytes(b"%PDF-1.4 secret-contract-body")
        ov = settings_for(self._tmp.name)
        ov.enable()
        self.addCleanup(ov.disable)


class CreateVerifyTests(_TmpMixin, TestCase):
    def test_create_is_encrypted_and_verifiable(self):
        make_client("سمير", "الاختبار")
        rec = service.create_backup(user=None)
        path = service.backup_dir() / rec.filename
        self.assertTrue(path.is_file())
        self.assertEqual((rec.status, rec.size_bytes), ("ok", path.stat().st_size))
        raw = path.read_bytes()
        self.assertTrue(raw.startswith(b"ANIEBK01"))
        self.assertNotIn(b"secret-contract-body", raw)
        self.assertNotIn("سمير".encode(), raw)
        manifest = service.verify_backup(path)
        self.assertIn("media/documents/عقد.pdf", manifest["files"])
        self.assertEqual(manifest["db_vendor"], connection.vendor)
        self.assertTrue(manifest["migrations"])

    def test_verify_record_updates_status(self):
        rec = service.create_backup()
        service.verify_record(rec)
        rec.refresh_from_db()
        self.assertEqual(rec.status, "verified")
        self.assertIsNotNone(rec.verified_at)

    def test_tampered_file_is_corrupt(self):
        rec = service.create_backup()
        path = service.backup_dir() / rec.filename
        data = bytearray(path.read_bytes())
        data[len(data) // 2] ^= 0xFF
        path.write_bytes(bytes(data))
        with self.assertRaises(service.BackupError):
            service.verify_record(rec)
        rec.refresh_from_db()
        self.assertEqual(rec.status, "corrupt")

    def test_missing_file(self):
        rec = service.create_backup()
        (service.backup_dir() / rec.filename).unlink()
        with self.assertRaises(service.BackupError):
            service.verify_record(rec)

    def test_wrong_passphrase(self):
        rec = service.create_backup()
        with self.assertRaises(service.BackupError):
            service.verify_backup(service.backup_dir() / rec.filename, passphrase="خطأ")

    def test_no_passphrase_refuses_and_leaves_no_file(self):
        with override_settings(BACKUP_PASSPHRASE=""):
            with self.assertRaises(service.BackupError):
                service.create_backup()
        self.assertFalse(list(service.backup_dir().glob("*.anbk")))

    def test_failed_backup_cleans_partial_and_records_error(self):
        from unittest import mock

        with mock.patch.object(service, "_dump_database", side_effect=service.BackupError("pg_dump فشل")):
            with self.assertRaises(service.BackupError):
                service.create_backup()
        self.assertFalse(list(service.backup_dir().glob("*.partial")))
        rec = BackupRecord.objects.get()
        self.assertEqual(rec.status, "failed")
        self.assertIn("pg_dump", rec.error)
        self.assertFalse(list(service.backup_dir().glob(".work-*")))

    def test_secondary_copy_and_failure_handling(self):
        copy_dir = self.root / "usb"
        with override_settings(BACKUP_COPY_DIR=str(copy_dir)):
            rec = service.create_backup()
        self.assertEqual(rec.copy_status, "ok")
        self.assertEqual(service.sha256_file(copy_dir / rec.filename), rec.sha256)
        blocker = self.root / "file-not-dir"
        blocker.write_text("x")
        with override_settings(BACKUP_COPY_DIR=str(blocker / "sub")):
            rec2 = service.create_backup()
        self.assertEqual((rec2.status, rec2.copy_status), ("ok", "failed"))

    def test_malicious_archive_rejected(self):
        def craft(member_name, content=b"x"):
            payload = io.BytesIO()
            with tarfile.open(fileobj=payload, mode="w:gz") as tar:
                mf = json.dumps({"app": "anie-law-office", "format": 1, "db_vendor": connection.vendor,
                                 "db_file": "db/x", "files": {member_name: "0" * 64}, "migrations": []}).encode()
                info = tarfile.TarInfo("manifest.json"); info.size = len(mf); tar.addfile(info, io.BytesIO(mf))
                info = tarfile.TarInfo(member_name); info.size = len(content); tar.addfile(info, io.BytesIO(content))
            payload.seek(0)
            out = service.backup_dir() / "evil.anbk"
            with open(out, "wb") as fh:
                encrypt_stream(payload, fh, PW)
            return out

        for name in ("../escape.txt", "/etc/passwd", "other/thing"):
            with self.assertRaises(service.BackupError, msg=name):
                service.verify_backup(craft(name))

    def test_prune_keeps_minimum_and_recent(self):
        recs = []
        for i in range(8):
            r = service.create_backup()
            BackupRecord.objects.filter(pk=r.pk).update(created_at=timezone.now() - timedelta(days=60 - i))
            recs.append(r)
        with override_settings(BACKUP_KEEP_DAYS=30, BACKUP_MIN_KEEP=5):
            removed = service.prune_backups()
        self.assertEqual(len(removed), 3)  # 8 قديمة، تُبقى أحدث 5
        self.assertEqual(BackupRecord.objects.filter(status="pruned").count(), 3)
        for r in recs[:3]:
            self.assertFalse((service.backup_dir() / r.filename).exists())
        for r in recs[3:]:
            self.assertTrue((service.backup_dir() / r.filename).exists())

    def test_prune_never_removes_recent_backups(self):
        for _ in range(3):
            service.create_backup()
        with override_settings(BACKUP_KEEP_DAYS=30, BACKUP_MIN_KEEP=0):
            self.assertEqual(service.prune_backups(), [])

    def test_health(self):
        h = service.health()
        self.assertTrue(h["passphrase_set"] and h["stale"])
        service.create_backup()
        self.assertFalse(service.health()["stale"])


class CommandTests(_TmpMixin, TestCase):
    def test_backup_now_and_verify_commands(self):
        out = io.StringIO()
        call_command("backup_now", stdout=out)
        self.assertIn("تم التحقق", out.getvalue())
        rec = BackupRecord.objects.get()
        self.assertEqual((rec.kind, rec.status), ("scheduled", "verified"))
        call_command("verify_backup", str(service.backup_dir() / rec.filename), stdout=out)
        self.assertTrue(AuditLog.objects.filter(action="backup").exists())

    def test_backup_now_fails_loudly_without_passphrase(self):
        with override_settings(BACKUP_PASSPHRASE=""):
            with self.assertRaises(CommandError):
                call_command("backup_now")

    def test_restore_requires_explicit_yes(self):
        rec = service.create_backup()
        with self.assertRaises(CommandError):
            call_command("restore_backup", str(service.backup_dir() / rec.filename))

    def test_verify_command_reports_corruption(self):
        rec = service.create_backup()
        p = service.backup_dir() / rec.filename
        p.write_bytes(p.read_bytes()[:-5])
        with self.assertRaises(CommandError):
            call_command("verify_backup", str(p))


class ViewTests(_TmpMixin, TestCase):
    def test_manager_creates_verifies_downloads(self):
        self.client.force_login(make_user("boss", "manager"))
        self.assertContains(self.client.get(reverse("backups:list")), "إنشاء نسخة الآن")
        r = self.client.post(reverse("backups:create"), {"note": "يدوية"})
        self.assertEqual(r.status_code, 302)
        rec = BackupRecord.objects.get()
        self.assertEqual((rec.status, rec.created_by.username, rec.note), ("verified", "boss", "يدوية"))
        r = self.client.get(reverse("backups:download", args=[rec.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertTrue(b"".join(r.streaming_content).startswith(b"ANIEBK01"))
        self.assertEqual(self.client.post(reverse("backups:verify", args=[rec.pk])).status_code, 302)
        self.assertTrue(AuditLog.objects.filter(action="export", object_id=str(rec.pk)).exists())
        self.assertTrue(AuditLog.objects.filter(action="backup").exists())

    def test_other_roles_forbidden(self):
        for role in ("lead_lawyer", "secretary", "accountant", "collaborator"):
            self.client.force_login(make_user(f"u-{role}", role))
            self.assertEqual(self.client.get(reverse("backups:list")).status_code, 403, role)
            self.assertEqual(self.client.post(reverse("backups:create")).status_code, 403, role)

    def test_download_denied_without_export_permission_and_for_missing(self):
        from apps.accounts import services as acc

        rec = service.create_backup()
        viewer = make_user("viewer", "custom")
        acc.set_user_permissions(viewer, {"backups.view", "backups.add"})
        viewer = type(viewer).objects.get(pk=viewer.pk)
        self.client.force_login(viewer)
        self.assertEqual(self.client.get(reverse("backups:download", args=[rec.pk])).status_code, 403)
        self.client.force_login(make_user("boss", "manager"))
        (service.backup_dir() / rec.filename).unlink()
        self.assertEqual(self.client.get(reverse("backups:download", args=[rec.pk])).status_code, 404)

    def test_anonymous_redirected(self):
        self.assertEqual(self.client.get(reverse("backups:list")).status_code, 302)

    def test_create_without_passphrase_shows_error(self):
        self.client.force_login(make_user("boss", "manager"))
        with override_settings(BACKUP_PASSPHRASE=""):
            r = self.client.post(reverse("backups:create"), follow=True)
        self.assertContains(r, "غير مضبوطة")
        self.assertEqual(BackupRecord.objects.count(), 0)  # الرفض قبل أي كتابة


@skipUnless(connection.vendor == "postgresql", "الاستعادة الحقيقية تُختبر على PostgreSQL فقط")
class PostgresRestoreTests(TransactionTestCase):
    serialized_rollback = True

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "media").mkdir()
        (self.root / "media" / "a.txt").write_text("original attachment")
        ov = settings_for(self._tmp.name)
        ov.enable()
        self.addCleanup(ov.disable)

    def test_full_cycle_backup_mutate_restore(self):
        keep = make_client("باقٍ", "في النسخة")
        rec = service.create_backup()
        path = service.backup_dir() / rec.filename
        # تغييرات بعد النسخة: حذف الموكل الأصلي (عبر SQL)، إضافة موكل جديد، وتعديل مرفق
        Client.objects.all().delete()
        later = make_client("جديد", "بعد النسخة")
        (self.root / "media" / "a.txt").write_text("changed later")
        (self.root / "media" / "b.txt").write_text("added later")

        result = service.restore_backup(path)

        names = set(Client.objects.values_list("last_name", flat=True))
        self.assertEqual(names, {"في النسخة"})
        self.assertTrue(Client.objects.filter(pk=keep.pk).exists())
        self.assertFalse(Client.objects.filter(pk=later.pk).exists())
        self.assertEqual((self.root / "media" / "a.txt").read_text(), "original attachment")
        self.assertFalse((self.root / "media" / "b.txt").exists())
        self.assertTrue(Path(result["old_media_dir"]).joinpath("b.txt").exists())  # لا شيء يُحذف
        self.assertIsNotNone(result["safety_backup"])
        # نسخة الأمان تحوي الحالة التي سبقت الاستعادة (الموكل الجديد)
        self.assertTrue(BackupRecord.objects.filter(kind="pre_restore", filename=result["safety_backup"]).exists())
        # كل ملفات النسخ على القرص لها سجل بعد الاستعادة (الجدول رجع إلى حالة وقت النسخة)
        on_disk = {p.name for p in service.backup_dir().glob("*.anbk")}
        self.assertEqual(on_disk, set(BackupRecord.objects.values_list("filename", flat=True)))

    def test_adopt_orphans_registers_unknown_files_only(self):
        rec = service.create_backup()
        BackupRecord.objects.all().delete()
        self.assertEqual(service.adopt_orphans(), [rec.filename])
        self.assertEqual(service.adopt_orphans(), [])
        self.assertEqual(BackupRecord.objects.get().status, "ok")

    def test_disaster_recovery_into_an_empty_database(self):
        """خادم جديد فارغ تماماً (بلا جداول): تعمل الاستعادة وتعيد كل شيء."""
        client = make_client("نجا", "من الكارثة")
        rec = service.create_backup()
        path = service.backup_dir() / rec.filename
        (self.root / "media" / "a.txt").unlink()
        with connection.cursor() as cur:
            cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        connection.close()
        self.assertNotIn("django_migrations", connection.introspection.table_names())
        result = service.restore_backup(path)
        self.assertIsNone(result["safety_backup"])
        self.assertTrue(Client.objects.filter(pk=client.pk).exists())
        self.assertEqual((self.root / "media" / "a.txt").read_text(), "original attachment")
        from apps.accounts.models import Role
        self.assertTrue(Role.objects.filter(code="manager").exists())

    def test_restore_refuses_corrupt_file_without_touching_data(self):
        make_client("لن", "يتغير")
        rec = service.create_backup()
        path = service.backup_dir() / rec.filename
        path.write_bytes(path.read_bytes()[:-9])
        with self.assertRaises(service.BackupError):
            service.restore_backup(path)
        self.assertEqual(Client.objects.count(), 1)
        self.assertEqual((self.root / "media" / "a.txt").read_text(), "original attachment")

    def test_restore_refuses_backup_from_newer_code(self):
        from unittest import mock

        rec = service.create_backup()
        with mock.patch.object(service, "_code_migrations", return_value=set()):
            with self.assertRaises(service.BackupError):
                service.restore_backup(service.backup_dir() / rec.filename)


class SchedulerTests(TestCase):
    def test_next_run_today_or_tomorrow(self):
        from datetime import datetime

        from apps.backups.management.commands.backup_scheduler import next_run

        self.assertEqual(next_run(datetime(2026, 1, 10, 1, 0), "02:30"), datetime(2026, 1, 10, 2, 30))
        self.assertEqual(next_run(datetime(2026, 1, 10, 2, 30), "02:30"), datetime(2026, 1, 11, 2, 30))
        self.assertEqual(next_run(datetime(2026, 12, 31, 23, 59), "00:05"), datetime(2027, 1, 1, 0, 5))

    def test_bad_time_and_once_mode(self):
        with self.assertRaises(CommandError):
            call_command("backup_scheduler", "--at", "25:99x")
        with tempfile.TemporaryDirectory() as tmp, settings_for(tmp):
            (Path(tmp) / "media").mkdir()
            call_command("backup_scheduler", "--once", stdout=io.StringIO())
            self.assertEqual(BackupRecord.objects.get().status, "verified")
