"""Hash password dan token sesi login."""

import base64
import hashlib
import hmac
import secrets


ITERASI_PBKDF2 = 600_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    hasil = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERASI_PBKDF2
    )
    salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
    hasil_b64 = base64.urlsafe_b64encode(hasil).decode("ascii").rstrip("=")
    return f"pbkdf2_sha256${ITERASI_PBKDF2}${salt_b64}${hasil_b64}"


def verifikasi_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations_text, salt_text, expected_text = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        if iterations < 1 or iterations > ITERASI_PBKDF2:
            return False
        salt = _decode_base64(salt_text)
        expected = _decode_base64(expected_text)
    except (AttributeError, TypeError, ValueError):
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def buat_token_login() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _decode_base64(value: str) -> bytes:
    padded = value + "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))
