import time
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts import throttle, totp
from apps.accounts.models import Role, User
from apps.audit.models import AuditLog
from apps.core.testing import PASSWORD, make_user

RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # = "12345678901234567890"


class TotpTests(TestCase):
    def test_rfc6238_vectors(self):
        self.assertEqual(totp.code_at(RFC_SECRET, 59, digits=8), "94287082")
        self.assertEqual(totp.code_at(RFC_SECRET, 1111111109, digits=8), "07081804")
        self.assertEqual(totp.code_at(RFC_SECRET, 1234567890, digits=8), "89005924")
        self.assertEqual(totp.code_at(RFC_SECRET, 59), "287082")

    def test_verify_window_and_replay(self):
        now = 1_700_000_000
        good = totp.code_at(RFC_SECRET, now)
        step = totp.verify(RFC_SECRET, good, now=now)
        self.assertEqual(step, now // 30)
        self.assertIsNone(totp.verify(RFC_SECRET, good, last_step=step, now=now))      # إعادة استعمال
        self.assertIsNotNone(totp.verify(RFC_SECRET, totp.code_at(RFC_SECRET, now - 30), now=now))  # خطوة سابقة
        self.assertIsNone(totp.verify(RFC_SECRET, totp.code_at(RFC_SECRET, now - 120), now=now))   # قديم
        self.assertIsNone(totp.verify(RFC_SECRET, "12345", now=now))
        self.assertIsNone(totp.verify(RFC_SECRET, "abcdef", now=now))

    def test_secret_uri_and_qr(self):
        s = totp.new_secret()
        self.assertEqual(len(s), 32)
        uri = totp.otpauth_uri(s, "علي", "ANIE LAW OFFICE")
        self.assertTrue(uri.startswith("otpauth://totp/ANIE%20LAW%20OFFICE:"))
        self.assertIn("<svg", totp.qr_svg(uri))

    def test_recovery_hash_depends_on_pepper_and_normalises(self):
        a = totp.hash_recovery("ab12cd-ef34ab", "pepper1")
        self.assertEqual(a, totp.hash_recovery(" AB12CD-EF34AB ", "pepper1"))
        self.assertNotEqual(a, totp.hash_recovery("ab12cd-ef34ab", "pepper2"))
        self.assertEqual(len(set(totp.generate_recovery_codes())), 8)


class ThrottleTests(TestCase):
    def setUp(self):
        make_user("ali", "secretary")
        self.url = reverse("accounts:login")

    def attempt(self, password, ip="10.0.0.1", username="ali"):
        return self.client.post(self.url, {"username": username, "password": password}, REMOTE_ADDR=ip)

    def test_lock_after_max_failures_even_with_correct_password(self):
        for _ in range(5):
            self.attempt("wrong")
        r = self.attempt(PASSWORD)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "تم تعليق محاولات الدخول")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(AuditLog.objects.filter(action="lockout", username="ali").exists())

    def test_blocked_attempts_do_not_extend_the_lock(self):
        for _ in range(5):
            self.attempt("wrong")
        before = AuditLog.objects.filter(action="login_failed").count()
        for _ in range(5):
            self.attempt("wrong")
        self.assertEqual(AuditLog.objects.filter(action="login_failed").count(), before)

    def test_other_ip_not_locked_by_single_ip_failures(self):
        for _ in range(5):
            self.attempt("wrong", ip="10.0.0.1")
        r = self.attempt(PASSWORD, ip="10.0.0.2")
        self.assertEqual(r.status_code, 302)

    def test_distributed_attack_on_one_user_eventually_locks(self):
        for i in range(20):
            self.attempt("wrong", ip=f"10.1.0.{i + 1}")
        r = self.attempt(PASSWORD, ip="10.9.9.9")
        self.assertContains(r, "تم تعليق")

    def test_failures_expire_after_window(self):
        for _ in range(5):
            self.attempt("wrong")
        AuditLog.objects.filter(action="login_failed").update  # الحذف ممنوع: نحاكي مرور الوقت بدل ذلك
        future = timezone.now() + timedelta(minutes=16)
        with mock.patch("apps.accounts.throttle.timezone.now", return_value=future):
            self.assertFalse(throttle.is_locked("ali", "10.0.0.1"))

    def test_successful_login_resets_counter(self):
        for _ in range(4):
            self.attempt("wrong")
        self.assertEqual(self.attempt(PASSWORD).status_code, 302)
        self.client.post(reverse("accounts:logout"))
        for _ in range(4):
            self.attempt("wrong")
        self.assertEqual(self.attempt(PASSWORD).status_code, 302)

    def test_unknown_user_gets_same_message_and_is_throttled(self):
        for _ in range(5):
            self.attempt("x", username="ghost")
        self.assertContains(self.attempt("x", username="ghost"), "تم تعليق")

    @override_settings(LOGIN_MAX_FAILURES=2)
    def test_limit_is_configurable(self):
        self.attempt("wrong")
        self.attempt("wrong")
        self.assertContains(self.attempt(PASSWORD), "تم تعليق")


class PasswordFlowTests(TestCase):
    def test_admin_created_user_must_change_then_can_work(self):
        boss = make_user("boss", "manager")
        self.client.force_login(boss)
        role = Role.objects.get(code="secretary")
        self.client.post(reverse("accounts:user_create"), {"username": "new", "first_name": "", "last_name": "", "email": "",
                                                            "phone": "", "role": role.pk, "password1": PASSWORD, "password2": PASSWORD})
        new = User.objects.get(username="new")
        self.assertTrue(new.must_change_password)
        self.client.force_login(new)
        r = self.client.get(reverse("clients:list"))
        self.assertRedirects(r, reverse("accounts:password_change"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("accounts:password_change")).status_code, 200)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)  # الخروج متاح (POST فقط)
        newpw = "Another-Str0ng-pw-1"
        r = self.client.post(reverse("accounts:password_change"),
                             {"old_password": PASSWORD, "new_password1": newpw, "new_password2": newpw})
        self.assertEqual(r.status_code, 302)
        new.refresh_from_db()
        self.assertFalse(new.must_change_password)
        self.assertTrue(new.check_password(newpw))
        self.assertEqual(self.client.get(reverse("clients:list")).status_code, 200)  # ما زال مسجَّلاً بعد التغيير
        self.assertTrue(AuditLog.objects.filter(action="password_change", object_id=str(new.pk)).exists())

    def test_admin_reset_forces_change(self):
        boss, sec = make_user("boss", "manager"), make_user("sec", "secretary")
        self.client.force_login(boss)
        pw = "Reset-Str0ng-pw-9"
        self.client.post(reverse("accounts:user_password", args=[sec.pk]), {"new_password1": pw, "new_password2": pw})
        sec.refresh_from_db()
        self.assertTrue(sec.must_change_password)

    def test_wrong_old_password_and_weak_new_rejected(self):
        u = make_user("u", "secretary")
        self.client.force_login(u)
        r = self.client.post(reverse("accounts:password_change"),
                             {"old_password": "bad", "new_password1": "Str0ng-pass-999", "new_password2": "Str0ng-pass-999"})
        self.assertEqual(r.status_code, 200)
        r = self.client.post(reverse("accounts:password_change"),
                             {"old_password": PASSWORD, "new_password1": "12345678", "new_password2": "12345678"})
        self.assertEqual(r.status_code, 200)
        u.refresh_from_db()
        self.assertTrue(u.check_password(PASSWORD))

    def test_login_required(self):
        self.assertEqual(self.client.get(reverse("accounts:password_change")).status_code, 302)


class IdleTimeoutTests(TestCase):
    def test_session_expires_after_idle_and_activity_refreshes(self):
        u = make_user("u", "secretary")
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("clients:list")).status_code, 200)
        session = self.client.session
        session["_last_seen"] = int(time.time()) - 61 * 60
        session.save()
        r = self.client.get(reverse("clients:list"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("accounts:login"), r["Location"])
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_recent_activity_keeps_session(self):
        self.client.force_login(make_user("u", "secretary"))
        self.client.get(reverse("clients:list"))
        session = self.client.session
        session["_last_seen"] = int(time.time()) - 30 * 60
        session.save()
        self.assertEqual(self.client.get(reverse("clients:list")).status_code, 200)

    @override_settings(IDLE_TIMEOUT_MINUTES=0)
    def test_zero_disables(self):
        self.client.force_login(make_user("u", "secretary"))
        self.client.get(reverse("clients:list"))
        session = self.client.session
        session["_last_seen"] = 1
        session.save()
        self.assertEqual(self.client.get(reverse("clients:list")).status_code, 200)


class TwoFactorFlowTests(TestCase):
    def enable(self, user):
        secret = totp.new_secret()
        codes = ["aaaaaa-bbbbbb", "cccccc-dddddd"]
        from django.conf import settings

        user.totp_secret, user.totp_enabled = secret, True
        user.recovery_codes = [totp.hash_recovery(c, settings.SECRET_KEY) for c in codes]
        user.save()
        return secret, codes

    def login_password(self, username="ali"):
        return self.client.post(reverse("accounts:login"), {"username": username, "password": PASSWORD})

    def test_setup_flow_enables_and_shows_recovery_codes_once(self):
        u = make_user("ali", "secretary")
        self.client.force_login(u)
        r = self.client.get(reverse("accounts:two_factor_setup"))
        self.assertContains(r, "<svg")
        secret = self.client.session["twofa_setup_secret"]
        r = self.client.post(reverse("accounts:two_factor_setup"), {"code": "000000"})
        self.assertContains(r, "الرمز غير صحيح")
        r = self.client.post(reverse("accounts:two_factor_setup"), {"code": totp.code_at(secret, time.time())})
        self.assertContains(r, "رموز الاسترداد")
        u.refresh_from_db()
        self.assertTrue(u.totp_enabled)
        self.assertEqual((u.totp_secret, len(u.recovery_codes)), (secret, 8))
        self.assertNotIn("twofa_setup_secret", self.client.session)
        self.assertTrue(AuditLog.objects.filter(action="twofa_enable").exists())

    def test_password_alone_does_not_log_in_when_2fa_enabled(self):
        u = make_user("ali", "secretary")
        secret, _ = self.enable(u)
        r = self.login_password()
        self.assertRedirects(r, reverse("accounts:two_factor"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get(reverse("clients:list")).status_code, 302)
        r = self.client.post(reverse("accounts:two_factor"), {"code": totp.code_at(secret, time.time())})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.session["_auth_user_id"], str(u.pk))
        self.assertTrue(AuditLog.objects.filter(action="login", username="ali").exists())

    def test_wrong_code_then_lockout_even_for_right_code(self):
        u = make_user("ali", "secretary")
        secret, _ = self.enable(u)
        self.login_password()
        for _ in range(5):
            r = self.client.post(reverse("accounts:two_factor"), {"code": "111111"}, REMOTE_ADDR="127.0.0.1")
            self.assertEqual(r.status_code, 200)
        r = self.client.post(reverse("accounts:two_factor"), {"code": totp.code_at(secret, time.time())}, REMOTE_ADDR="127.0.0.1")
        self.assertContains(r, "تم تعليق")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_replayed_code_rejected(self):
        u = make_user("ali", "secretary")
        secret, _ = self.enable(u)
        code = totp.code_at(secret, time.time())
        self.login_password()
        self.client.post(reverse("accounts:two_factor"), {"code": code})
        self.client.post(reverse("accounts:logout"))
        self.login_password()
        r = self.client.post(reverse("accounts:two_factor"), {"code": code})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_recovery_code_single_use(self):
        u = make_user("ali", "secretary")
        _, codes = self.enable(u)
        self.login_password()
        r = self.client.post(reverse("accounts:two_factor"), {"code": codes[0].upper()})
        self.assertEqual(r.status_code, 302)
        u.refresh_from_db()
        self.assertEqual(len(u.recovery_codes), 1)
        self.client.post(reverse("accounts:logout"))
        self.login_password()
        r = self.client.post(reverse("accounts:two_factor"), {"code": codes[0]})
        self.assertEqual(r.status_code, 200)

    def test_pending_expires_and_direct_access_blocked(self):
        self.assertRedirects(self.client.get(reverse("accounts:two_factor")), reverse("accounts:login"))
        u = make_user("ali", "secretary")
        self.enable(u)
        self.login_password()
        s = self.client.session
        s["pending_2fa"]["ts"] -= 600
        s.save()
        self.assertRedirects(self.client.get(reverse("accounts:two_factor")), reverse("accounts:login"))

    def test_next_redirect_preserved_and_safe(self):
        u = make_user("ali", "secretary")
        secret, _ = self.enable(u)
        self.client.post(reverse("accounts:login") + "?next=/cases/", {"username": "ali", "password": PASSWORD})
        r = self.client.post(reverse("accounts:two_factor"), {"code": totp.code_at(secret, time.time())})
        self.assertEqual(r["Location"], "/cases/")

    def test_disable_requires_password_and_code_unless_role_requires(self):
        u = make_user("ali", "secretary")
        secret, _ = self.enable(u)
        self.client.force_login(u)
        url = reverse("accounts:two_factor_disable")
        r = self.client.post(url, {"password": "bad", "code": totp.code_at(secret, time.time())})
        self.assertContains(r, "كلمة المرور غير صحيحة")
        r = self.client.post(url, {"password": PASSWORD, "code": "000000"})
        self.assertContains(r, "الرمز غير صحيح")
        r = self.client.post(url, {"password": PASSWORD, "code": totp.code_at(secret, time.time())})
        self.assertEqual(r.status_code, 302)
        u.refresh_from_db()
        self.assertEqual((u.totp_enabled, u.totp_secret, u.recovery_codes), (False, "", []))
        self.assertTrue(AuditLog.objects.filter(action="twofa_disable").exists())

    def test_role_requiring_2fa_forces_setup_and_blocks_disable(self):
        role = Role.objects.get(code="accountant")
        role.require_2fa = True
        role.save()
        u = make_user("acc", "accountant")
        self.client.force_login(u)
        self.assertRedirects(self.client.get(reverse("finance:agreements")), reverse("accounts:two_factor_setup"),
                             fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("accounts:account")).status_code, 200)  # الصفحات الأساسية متاحة
        secret = None
        self.client.get(reverse("accounts:two_factor_setup"))
        secret = self.client.session["twofa_setup_secret"]
        self.client.post(reverse("accounts:two_factor_setup"), {"code": totp.code_at(secret, time.time())})
        self.assertEqual(self.client.get(reverse("finance:agreements")).status_code, 200)
        r = self.client.get(reverse("accounts:two_factor_disable"))
        self.assertRedirects(r, reverse("accounts:account"), fetch_redirect_response=False)

    def test_admin_can_reset_a_users_2fa(self):
        u = make_user("ali", "secretary")
        self.enable(u)
        self.client.force_login(make_user("boss", "manager"))
        self.client.post(reverse("accounts:user_reset_2fa", args=[u.pk]))
        u.refresh_from_db()
        self.assertFalse(u.totp_enabled)
        self.assertTrue(AuditLog.objects.filter(action="twofa_reset").exists())
        self.client.force_login(make_user("sec", "secretary"))
        self.assertEqual(self.client.post(reverse("accounts:user_reset_2fa", args=[u.pk])).status_code, 403)

    def test_regenerate_recovery_codes_invalidates_old(self):
        u = make_user("ali", "secretary")
        _, old = self.enable(u)
        self.client.force_login(u)
        r = self.client.post(reverse("accounts:two_factor_recovery"))
        self.assertContains(r, "رموز الاسترداد")
        u.refresh_from_db()
        self.assertEqual(len(u.recovery_codes), 8)
        from django.conf import settings
        self.assertNotIn(totp.hash_recovery(old[0], settings.SECRET_KEY), u.recovery_codes)

    def test_secret_not_exposed_in_account_pages(self):
        u = make_user("ali", "secretary")
        secret, _ = self.enable(u)
        self.client.force_login(u)
        self.assertNotContains(self.client.get(reverse("accounts:account")), secret)
        self.assertNotContains(self.client.get(reverse("accounts:two_factor_setup")), secret)
