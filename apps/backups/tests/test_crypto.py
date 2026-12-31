import io
import os

from django.test import SimpleTestCase

from apps.backups.crypto import HEADER_LEN, BackupCryptoError, decrypt_stream, encrypt_stream

PW = "عبارة-مرور-طويلة-123"


def enc(data, pw=PW, chunk=1024):
    out = io.BytesIO()
    encrypt_stream(io.BytesIO(data), out, pw, chunk_size=chunk)
    return out.getvalue()


def dec(blob, pw=PW):
    out = io.BytesIO()
    decrypt_stream(io.BytesIO(blob), out, pw)
    return out.getvalue()


class CryptoTests(SimpleTestCase):
    def test_roundtrip_various_sizes(self):
        for size in (0, 1, 1023, 1024, 1025, 5000, 10 * 1024):
            data = os.urandom(size)
            self.assertEqual(dec(enc(data)), data, size)

    def test_ciphertext_hides_plaintext_and_is_randomised(self):
        data = "سري للغاية ".encode() * 500
        a, b = enc(data), enc(data)
        self.assertNotIn("سري".encode(), a)
        self.assertNotEqual(a, b)

    def test_wrong_passphrase(self):
        with self.assertRaises(BackupCryptoError):
            dec(enc(b"x" * 3000), "عبارة أخرى")

    def test_empty_passphrase_refused(self):
        with self.assertRaises(BackupCryptoError):
            enc(b"x", pw="")

    def test_bit_flip_detected_everywhere(self):
        blob = enc(os.urandom(4000))
        for pos in (0, HEADER_LEN - 1, HEADER_LEN + 2, HEADER_LEN + 100, len(blob) - 1):
            bad = bytearray(blob)
            bad[pos] ^= 0x01
            with self.assertRaises(BackupCryptoError, msg=f"pos {pos}"):
                dec(bytes(bad))

    def test_truncation_detected(self):
        data = os.urandom(5000)
        blob = enc(data)
        chunk_ct_len = 4 + 1024 + 16
        cut_at_boundary = blob[:HEADER_LEN + 2 * chunk_ct_len]  # بتر عند حدّ دفعة سليمة
        with self.assertRaises(BackupCryptoError):
            dec(cut_at_boundary)
        for cut in (len(blob) - 1, len(blob) - 20, HEADER_LEN + 3, HEADER_LEN):
            with self.assertRaises(BackupCryptoError):
                dec(blob[:cut])

    def test_reordered_or_duplicated_chunks_detected(self):
        blob = enc(os.urandom(4000))
        body = blob[HEADER_LEN:]
        step = 4 + 1024 + 16
        chunks = [body[i:i + step] for i in range(0, len(body), step)]
        swapped = blob[:HEADER_LEN] + chunks[1] + chunks[0] + b"".join(chunks[2:])
        with self.assertRaises(BackupCryptoError):
            dec(swapped)
        duplicated = blob[:HEADER_LEN] + chunks[0] + chunks[0] + b"".join(chunks[1:])
        with self.assertRaises(BackupCryptoError):
            dec(duplicated)

    def test_trailing_garbage_detected(self):
        with self.assertRaises(BackupCryptoError):
            dec(enc(b"abc" * 500) + b"junk")

    def test_not_a_backup_file(self):
        with self.assertRaises(BackupCryptoError):
            dec(b"PK\x03\x04 not ours" * 10)
