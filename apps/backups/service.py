"""النسخ الاحتياطي والتحقق والاستعادة والاحتفاظ.

الملف النهائي: `anie-YYYYMMDD-HHMMSS.anbk` = tar.gz مشفَّر (manifest.json + db/ + media/).
لا تُقدَّم النسخ مفكوكة التشفير عبر الويب أبداً. الاستعادة أمر إداري في الطرفية فقط.
"""
import hashlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from pathlib import Path, PurePosixPath

from django.conf import settings
from django.db import connection
from django.utils import timezone

from .crypto import BackupCryptoError, decrypt_stream, encrypt_stream
from .models import BackupRecord

FORMAT_VERSION = 1


class BackupError(Exception):
    pass


# ---------------- أدوات مساعدة ----------------
def _passphrase(passphrase=None):
    value = passphrase or settings.BACKUP_PASSPHRASE
    if not value:
        raise BackupError("عبارة مرور النسخ الاحتياطي (BACKUP_PASSPHRASE) غير مضبوطة في الإعدادات.")
    return value


def backup_dir():
    path = Path(settings.BACKUP_DIR)
    path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass
    return path


def sha256_file(path, bufsize=1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(bufsize), b""):
            h.update(block)
    return h.hexdigest()


def _db_settings():
    return connection.settings_dict


def _pg_cmd(tool, *args):
    s = _db_settings()
    cmd = [tool, "-h", s.get("HOST") or "localhost", "-p", str(s.get("PORT") or 5432), "-U", s.get("USER") or "postgres"]
    env = {**os.environ, "PGPASSWORD": s.get("PASSWORD") or ""}
    return cmd + list(args), env


def _run(cmd, env=None):
    try:
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=3600)
    except FileNotFoundError:
        raise BackupError(f"الأداة غير متوفرة على الخادم: {cmd[0]} (ثبّت postgresql-client بنفس إصدار الخادم).") from None
    if proc.returncode != 0:
        raise BackupError(f"فشل {Path(cmd[0]).name}: {(proc.stderr or proc.stdout).strip()[:500]}")
    return proc


def _sqlite_target():
    name = str(_db_settings()["NAME"])
    return name, name.startswith("file:")


def _dump_database(dest_dir):
    """يرجع (اسم الملف داخل الأرشيف، مسار الملف)."""
    if connection.vendor == "postgresql":
        out = Path(dest_dir) / "database.dump"
        cmd, env = _pg_cmd("pg_dump", "-Fc", "--no-owner", "--no-privileges", "-f", str(out), _db_settings()["NAME"])
        _run(cmd, env)
        return out.name, out
    if connection.vendor == "sqlite":
        out = Path(dest_dir) / "database.sqlite3"
        connection.ensure_connection()
        dst = sqlite3.connect(out)
        try:
            # iterdump على اتصال Django نفسه: لا أقفال ولا انتظار حتى داخل معاملة مفتوحة (SQLite للتطوير فقط)
            dst.executescript("\n".join(connection.connection.iterdump()))
            dst.commit()
        finally:
            dst.close()
        return out.name, out
    raise BackupError(f"قاعدة البيانات غير مدعومة للنسخ الاحتياطي: {connection.vendor}")


def _applied_migrations():
    from django.db.migrations.recorder import MigrationRecorder

    return sorted(f"{a}.{n}" for a, n in MigrationRecorder(connection).migration_qs.values_list("app", "name"))


def _code_migrations():
    from django.db.migrations.loader import MigrationLoader

    return {f"{a}.{n}" for a, n in MigrationLoader(connection, ignore_no_migrations=True).disk_migrations}


def _media_files():
    root = Path(settings.PRIVATE_MEDIA_ROOT)
    if not root.is_dir():
        return []
    return sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink())


# ---------------- الإنشاء ----------------
def create_backup(kind=BackupRecord.Kind.MANUAL, user=None, note=""):
    passphrase = _passphrase()
    bdir = backup_dir()
    stamp = timezone.localtime().strftime("%Y%m%d-%H%M%S")
    final = bdir / f"anie-{stamp}.anbk"
    n = 1
    while final.exists():
        final = bdir / f"anie-{stamp}-{n}.anbk"
        n += 1
    record = BackupRecord.objects.create(kind=kind, filename=final.name, created_by=user, note=note)
    partial = final.with_suffix(".partial")
    try:
        with tempfile.TemporaryDirectory(dir=bdir, prefix=".work-") as tmp:
            db_name, db_path = _dump_database(tmp)
            payload = Path(tmp) / "payload.tar.gz"
            files = {f"db/{db_name}": sha256_file(db_path)}
            media_root = Path(settings.PRIVATE_MEDIA_ROOT)
            media = _media_files()
            for p in media:
                files[f"media/{p.relative_to(media_root).as_posix()}"] = sha256_file(p)
            manifest = {
                "app": "anie-law-office", "format": FORMAT_VERSION, "created_at": timezone.now().isoformat(),
                "db_vendor": connection.vendor, "db_file": f"db/{db_name}", "files": files,
                "migrations": _applied_migrations(),
            }
            with tarfile.open(payload, "w:gz") as tar:
                raw = json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8")
                info = tarfile.TarInfo("manifest.json")
                info.size = len(raw)
                tar.addfile(info, io.BytesIO(raw))
                tar.add(db_path, arcname=f"db/{db_name}", recursive=False)
                for p in media:
                    tar.add(p, arcname=f"media/{p.relative_to(media_root).as_posix()}", recursive=False)
            with open(payload, "rb") as src, open(partial, "wb") as dst:
                encrypt_stream(src, dst, passphrase)
        os.replace(partial, final)
        try:
            os.chmod(final, 0o600)
        except OSError:
            pass
        record.size_bytes, record.sha256, record.status = final.stat().st_size, sha256_file(final), BackupRecord.Status.OK
        record.copy_status = copy_to_secondary(final, record.sha256)
        record.save()
        return record
    except Exception as exc:  # noqa: BLE001
        partial.unlink(missing_ok=True)
        record.status, record.error = BackupRecord.Status.FAILED, str(exc)[:1000]
        record.save()
        if isinstance(exc, (BackupError, BackupCryptoError)):
            raise
        raise BackupError(str(exc)) from exc


def copy_to_secondary(path, expected_sha):
    target = settings.BACKUP_COPY_DIR
    if not target:
        return BackupRecord.CopyStatus.NONE
    try:
        dest_dir = Path(target)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / Path(path).name
        shutil.copy2(path, dest)
        return BackupRecord.CopyStatus.OK if sha256_file(dest) == expected_sha else BackupRecord.CopyStatus.FAILED
    except OSError:
        return BackupRecord.CopyStatus.FAILED


# ---------------- فك التشفير والتحقق ----------------
def _decrypt_to(path, dest, passphrase):
    with open(path, "rb") as src, open(dest, "wb") as dst:
        decrypt_stream(src, dst, passphrase)


def _safe_member(member):
    name = PurePosixPath(member.name)
    if not member.isfile() or name.is_absolute() or ".." in name.parts:
        return False
    return member.name == "manifest.json" or name.parts[0] in ("db", "media")


def _read_archive(tar_path):
    """يقرأ الأرشيف ويتحقق من صلاحية أسماء الملفات وبصمات المحتوى. يرجع manifest."""
    with tarfile.open(tar_path, "r:gz") as tar:
        members = tar.getmembers()
        for m in members:
            if not _safe_member(m):
                raise BackupError(f"عنصر غير مسموح داخل النسخة: {m.name!r}")
        names = {m.name for m in members}
        if "manifest.json" not in names:
            raise BackupError("النسخة بلا manifest.")
        manifest = json.loads(tar.extractfile("manifest.json").read().decode("utf-8"))
        if manifest.get("app") != "anie-law-office" or manifest.get("format") != FORMAT_VERSION:
            raise BackupError("صيغة النسخة غير معروفة.")
        expected = manifest["files"]
        if names - {"manifest.json"} != set(expected):
            raise BackupError("محتويات النسخة لا تطابق القائمة المسجَّلة.")
        for name, digest in expected.items():
            h = hashlib.sha256()
            with tar.extractfile(name) as fh:
                for block in iter(lambda: fh.read(1024 * 1024), b""):
                    h.update(block)
            if h.hexdigest() != digest:
                raise BackupError(f"بصمة الملف لا تطابق: {name}")
    return manifest


def _check_database_file(tar_path, manifest, workdir):
    db_member = manifest["db_file"]
    with tarfile.open(tar_path, "r:gz") as tar:
        out = Path(workdir) / Path(db_member).name
        with tar.extractfile(db_member) as src, open(out, "wb") as dst:
            shutil.copyfileobj(src, dst)
    if manifest["db_vendor"] == "postgresql":
        cmd, env = _pg_cmd("pg_restore", "--list", str(out))
        cmd = [cmd[0], "--list", str(out)]  # pg_restore --list لا يتصل بالخادم
        _run(cmd, env)
    else:
        con = sqlite3.connect(out)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError("فحص سلامة قاعدة SQLite فشل.")
        finally:
            con.close()
    return out


def verify_backup(path, passphrase=None):
    """يفك التشفير ويفحص البصمات وسلامة قاعدة البيانات دون أي تعديل على النظام. يرجع manifest."""
    passphrase = _passphrase(passphrase)
    with tempfile.TemporaryDirectory(dir=backup_dir(), prefix=".verify-") as tmp:
        tar_path = Path(tmp) / "payload.tar.gz"
        try:
            _decrypt_to(path, tar_path, passphrase)
        except BackupCryptoError as exc:
            raise BackupError(str(exc)) from exc
        try:
            manifest = _read_archive(tar_path)
        except (tarfile.TarError, EOFError, ValueError, KeyError, json.JSONDecodeError) as exc:
            raise BackupError(f"أرشيف تالف: {exc}") from exc
        _check_database_file(tar_path, manifest, tmp)
    return manifest


def verify_record(record, passphrase=None):
    path = backup_dir() / record.filename
    try:
        if not path.is_file():
            raise BackupError("ملف النسخة غير موجود على الخادم.")
        if record.sha256 and sha256_file(path) != record.sha256:
            raise BackupError("بصمة الملف تغيّرت منذ إنشائه (الملف معدَّل أو تالف).")
        verify_backup(path, passphrase)
    except BackupError as exc:
        record.status, record.error = BackupRecord.Status.CORRUPT, str(exc)[:1000]
        record.save(update_fields=["status", "error"])
        raise
    record.status, record.error, record.verified_at = BackupRecord.Status.VERIFIED, "", timezone.now()
    record.save(update_fields=["status", "error", "verified_at"])
    return record


# ---------------- الاستعادة ----------------
def restore_backup(path, passphrase=None, pre_backup=True, user=None):
    """يستبدل قاعدة البيانات والمرفقات بمحتوى النسخة. أوقف التطبيق قبل التنفيذ."""
    from django.core.management import call_command

    passphrase = _passphrase(passphrase)
    bdir = backup_dir()
    with tempfile.TemporaryDirectory(dir=bdir, prefix=".restore-") as tmp:
        tar_path = Path(tmp) / "payload.tar.gz"
        try:
            _decrypt_to(path, tar_path, passphrase)
            manifest = _read_archive(tar_path)
        except (BackupCryptoError, tarfile.TarError, EOFError, ValueError, KeyError, json.JSONDecodeError) as exc:
            raise BackupError(str(exc)) from exc
        if manifest["db_vendor"] != connection.vendor:
            raise BackupError(f"نوع القاعدة في النسخة ({manifest['db_vendor']}) يختلف عن الحالي ({connection.vendor}).")
        unknown = set(manifest["migrations"]) - _code_migrations()
        if unknown:
            raise BackupError("النسخة أحدث من نسخة البرنامج الحالية (هجرات غير معروفة): " + ", ".join(sorted(unknown)[:5]))
        db_file = _check_database_file(tar_path, manifest, tmp)
        # على خادم جديد فارغ (استعادة كارثة) لا توجد جداول لننسخها احتياطياً
        has_data = "django_migrations" in connection.introspection.table_names() and "backups_backuprecord" in connection.introspection.table_names()
        safety = create_backup(BackupRecord.Kind.PRE_RESTORE, user, "نسخة أمان تلقائية قبل الاستعادة") if (pre_backup and has_data) else None

        connection.close()
        if connection.vendor == "postgresql":
            cmd, env = _pg_cmd("pg_restore", "--clean", "--if-exists", "--no-owner", "--no-privileges",
                               "--single-transaction", "-d", _db_settings()["NAME"], str(db_file))
            _run(cmd, env)
        else:
            name, uri = _sqlite_target()
            if uri:
                raise BackupError("استعادة قاعدة SQLite المؤقتة في الذاكرة غير مدعومة.")
            shutil.copyfile(db_file, name)

        media_root = Path(settings.PRIVATE_MEDIA_ROOT)
        moved = None
        if media_root.exists():
            moved = media_root.with_name(f"{media_root.name}.pre-restore-{timezone.localtime():%Y%m%d-%H%M%S}")
            media_root.rename(moved)
        media_root.mkdir(parents=True, exist_ok=True)
        with tarfile.open(tar_path, "r:gz") as tar:
            for m in tar.getmembers():
                if m.name.startswith("media/"):
                    target = media_root / PurePosixPath(m.name).relative_to("media")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with tar.extractfile(m) as src, open(target, "wb") as dst:
                        shutil.copyfileobj(src, dst)
    connection.close()
    call_command("migrate", interactive=False, verbosity=0)  # إن كان الكود أحدث من النسخة
    # الاستعادة أعادت جدول السجلات إلى حالته وقت النسخة: نعيد تسجيل نسخة الأمان وأي ملف نسخ على القرص
    if safety is not None and not BackupRecord.objects.filter(pk=safety.pk).exists():
        BackupRecord.objects.bulk_create([safety])
    adopt_orphans()
    return {"manifest": manifest, "safety_backup": safety.filename if safety else None,
            "old_media_dir": str(moved) if moved else None}


def adopt_orphans():
    """يسجّل ملفات .anbk الموجودة على القرص ولا سجل لها (بعد استعادة أو فقدان جدول)."""
    known = set(BackupRecord.objects.values_list("filename", flat=True))
    adopted = []
    for path in sorted(backup_dir().glob("*.anbk")):
        if path.name in known:
            continue
        rec = BackupRecord.objects.create(
            kind=BackupRecord.Kind.MANUAL, filename=path.name, size_bytes=path.stat().st_size, sha256=sha256_file(path),
            status=BackupRecord.Status.OK, note="أُعيد تسجيلها تلقائياً (لا سجل سابق لها)")
        BackupRecord.objects.filter(pk=rec.pk).update(created_at=datetime.fromtimestamp(path.stat().st_mtime, tz=dt_timezone.utc))
        adopted.append(path.name)
    return adopted


# ---------------- الاحتفاظ ----------------
def prune_backups(today=None):
    """يحذف النسخ الأقدم من BACKUP_KEEP_DAYS فقط، ويُبقي دائماً أحدث BACKUP_MIN_KEEP نسخة سليمة."""
    today = today or timezone.now()
    cutoff = today - timedelta(days=settings.BACKUP_KEEP_DAYS)
    good = BackupRecord.objects.filter(status__in=[BackupRecord.Status.OK, BackupRecord.Status.VERIFIED]).order_by("-created_at")
    protected = set(good.values_list("pk", flat=True)[:settings.BACKUP_MIN_KEEP])
    removed = []
    for rec in good.filter(created_at__lt=cutoff):
        if rec.pk in protected:
            continue
        for base in filter(None, [Path(settings.BACKUP_DIR), Path(settings.BACKUP_COPY_DIR) if settings.BACKUP_COPY_DIR else None]):
            (base / rec.filename).unlink(missing_ok=True)
        rec.status = BackupRecord.Status.PRUNED
        rec.save(update_fields=["status"])
        removed.append(rec.filename)
    return removed


def health():
    """حالة سريعة لصفحة النسخ الاحتياطي."""
    last_ok = BackupRecord.objects.filter(status__in=[BackupRecord.Status.OK, BackupRecord.Status.VERIFIED]).first()
    age = (timezone.now() - last_ok.created_at).days if last_ok else None
    return {
        "passphrase_set": bool(settings.BACKUP_PASSPHRASE),
        "copy_dir": settings.BACKUP_COPY_DIR or "",
        "last_ok": last_ok,
        "age_days": age,
        "stale": age is None or age >= 2,
        "pg_tools": bool(shutil.which("pg_dump")) if connection.vendor == "postgresql" else True,
        "vendor": connection.vendor,
    }
