"""Tes fungsi keamanan yang tidak bergantung pada FastAPI."""

import unittest

from backend.security import buat_token_login, hash_password, hash_token, verifikasi_password


class SecurityTests(unittest.TestCase):
    def test_password_dihash_dengan_pbkdf2_dan_diverifikasi(self):
        encoded = hash_password("kata-sandi-uji")

        self.assertTrue(encoded.startswith("pbkdf2_sha256$"))
        self.assertNotIn("kata-sandi-uji", encoded)
        self.assertTrue(verifikasi_password("kata-sandi-uji", encoded))
        self.assertFalse(verifikasi_password("kata-sandi-salah", encoded))

    def test_token_login_random_dan_hashnya_berbeda_dari_token(self):
        token = buat_token_login()

        self.assertNotEqual(token, hash_token(token))
        self.assertNotEqual(token, buat_token_login())


if __name__ == "__main__":
    unittest.main()
