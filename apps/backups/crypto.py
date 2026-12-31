"""تشفير النسخ الاحتياطية: AES-256-GCM على دفعات (STREAM) مع مفتاح مشتق من عبارة المرور بـ scrypt.

كل دفعة تُوثَّق بعدّادها وعلامة «الأخيرة» ضمن البيانات الموثَّقة، فيُكتشف أي تعديل أو حذف أو إعادة ترتيب
أو بتر لنهاية الملف. العبارة الخاطئة وأي عبث يعطيان الخطأ نفسه عمداً.
"""
import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"ANIEBK01"
CHUNK = 1024 * 1024
SALT_LEN, PREFIX_LEN = 16, 8
HEADER_LEN = len(MAGIC) + SALT_LEN + PREFIX_LEN + 4
SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1}


class BackupCryptoError(Exception):
    pass


def derive_key(passphrase, salt):
    if not passphrase:
        raise BackupCryptoError("عبارة مرور النسخ الاحتياطي غير مضبوطة.")
    return hashlib.scrypt(passphrase.encode("utf-8"), salt=salt, dklen=32, maxmem=2 ** 28, **SCRYPT)


def _aad(header, counter, final):
    return header + counter.to_bytes(4, "big") + (b"\x01" if final else b"\x00")


def encrypt_stream(src, dst, passphrase, chunk_size=CHUNK):
    salt, prefix = os.urandom(SALT_LEN), os.urandom(PREFIX_LEN)
    header = MAGIC + salt + prefix + chunk_size.to_bytes(4, "big")
    aes = AESGCM(derive_key(passphrase, salt))
    dst.write(header)
    counter, chunk = 0, src.read(chunk_size)
    while True:
        nxt = src.read(chunk_size)
        final = not nxt
        ct = aes.encrypt(prefix + counter.to_bytes(4, "big"), chunk, _aad(header, counter, final))
        dst.write(len(ct).to_bytes(4, "big") + ct)
        if final:
            return
        chunk, counter = nxt, counter + 1


def decrypt_stream(src, dst, passphrase):
    header = src.read(HEADER_LEN)
    if len(header) != HEADER_LEN or not header.startswith(MAGIC):
        raise BackupCryptoError("ملف غير صالح: ليس نسخة احتياطية مشفّرة من هذا النظام.")
    salt = header[len(MAGIC):len(MAGIC) + SALT_LEN]
    prefix = header[len(MAGIC) + SALT_LEN:len(MAGIC) + SALT_LEN + PREFIX_LEN]
    max_ct = int.from_bytes(header[-4:], "big") + 16
    aes = AESGCM(derive_key(passphrase, salt))
    counter = 0
    length = src.read(4)
    if len(length) != 4:
        raise BackupCryptoError("فشل فك التشفير: العبارة خاطئة أو الملف تالف.")
    while True:
        n = int.from_bytes(length, "big")
        if n < 16 or n > max_ct:
            raise BackupCryptoError("فشل فك التشفير: العبارة خاطئة أو الملف تالف.")
        ct = src.read(n)
        nxt = src.read(4)
        final = nxt == b""
        if len(ct) != n or (not final and len(nxt) != 4):
            raise BackupCryptoError("فشل فك التشفير: العبارة خاطئة أو الملف تالف.")
        try:
            dst.write(aes.decrypt(prefix + counter.to_bytes(4, "big"), ct, _aad(header, counter, final)))
        except InvalidTag:
            raise BackupCryptoError("فشل فك التشفير: العبارة خاطئة أو الملف تالف.") from None
        if final:
            return
        length, counter = nxt, counter + 1
