"""التحقق بخطوتين TOTP وفق RFC 6238 (HMAC-SHA1، 30 ثانية، 6 أرقام) دون اعتماد مكتبة خارجية."""
import base64
import hashlib
import hmac
import os
import secrets
import struct
import time
from urllib.parse import quote

STEP = 30
DIGITS = 6


def new_secret():
    return base64.b32encode(os.urandom(20)).decode().rstrip("=")


def _key(secret):
    return base64.b32decode(secret.upper() + "=" * (-len(secret) % 8))


def code_at(secret, timestamp, digits=DIGITS, step=STEP):
    counter = int(timestamp // step)
    digest = hmac.new(_key(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(value).zfill(digits)


def verify(secret, code, last_step=0, now=None, window=1):
    """يرجع رقم الخطوة المقبولة أو None. يرفض إعادة استعمال رمز استُعمل سابقاً (replay)."""
    code = "".join(ch for ch in (code or "") if ch.isdigit())
    if len(code) != DIGITS:
        return None
    now = time.time() if now is None else now
    current = int(now // STEP)
    for delta in range(-window, window + 1):
        step = current + delta
        if step <= last_step:
            continue
        if hmac.compare_digest(code_at(secret, step * STEP), code):
            return step
    return None


def otpauth_uri(secret, account, issuer):
    return f"otpauth://totp/{quote(issuer)}:{quote(account)}?secret={secret}&issuer={quote(issuer)}&digits={DIGITS}&period={STEP}"


def qr_svg(uri):
    import segno

    return segno.make(uri, error="m").svg_inline(scale=5, dark="#0f2a4a", light="#ffffff", border=2, omitsize=False)


# ---------- رموز الاسترداد ----------
def generate_recovery_codes(n=8):
    return [f"{secrets.token_hex(3)}-{secrets.token_hex(3)}" for _ in range(n)]


def hash_recovery(code, pepper):
    clean = (code or "").strip().lower().replace(" ", "")
    return hmac.new(pepper.encode(), clean.encode(), hashlib.sha256).hexdigest()
