from __future__ import annotations

import re
import unittest

import bcrypt
import mysql.connector

from model.admin import Admin
from model.guru import Guru
from model.siswa import Siswa
from model.user import User
from web import create_app


def _hash_pw(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


class _FakeUserDAO:
    """In-memory UserDAO untuk menguji alur login, otorisasi, dan redirect web."""

    def __init__(self) -> None:
        self._users: dict[str, User] = {
            "2026001": Siswa(
                id_user=4,
                username="2026001",
                password_hash=_hash_pw("siswa123"),
                nama="Andi Pratama",
                role="Siswa",
                is_active=True,
                nis="2026001",
                kelas="XI RPL 1",
            ),
            "guru_pbo": Guru(
                id_user=2,
                username="guru_pbo",
                password_hash=_hash_pw("guru123"),
                nama="Budi Santoso, S.Kom",
                role="Guru",
                is_active=True,
                nip="198501012010011001",
                id_mapel=1,
            ),
            "admin": Admin(
                id_user=1,
                username="admin",
                password_hash=_hash_pw("admin123"),
                nama="Administrator TryCBT",
                role="Admin",
                is_active=True,
                level_akses="superadmin",
            ),
            "nonaktif": Siswa(
                id_user=99,
                username="nonaktif",
                password_hash=_hash_pw("siswa123"),
                nama="Akun Nonaktif",
                role="Siswa",
                is_active=False,
                nis="2026099",
                kelas="XI RPL 2",
            ),
        }

    def login(self, username: str, plain_password: str) -> User | None:
        user = self._users.get(username.strip())
        if user is None or not user.login(plain_password):
            return None
        return user

    def find_by_id(self, id_user: int) -> User | None:
        for user in self._users.values():
            if user.id_user == id_user:
                return user
        return None


class _BrokenDBUserDAO:
    """Simulasi UserDAO ketika koneksi MySQL tidak tersedia."""

    def login(self, username: str, plain_password: str) -> User | None:
        raise mysql.connector.Error("Connection refused")

    def find_by_id(self, id_user: int) -> User | None:
        raise mysql.connector.Error("Connection refused")


class WebAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(user_dao=_FakeUserDAO(), secret_key="test-secret")
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_root_and_protected_pages_redirect_to_login_when_unauthenticated(self) -> None:
        resp_root = self.client.get("/")
        self.assertEqual(resp_root.status_code, 302)
        self.assertTrue(resp_root.headers["Location"].endswith("/login/siswa"))

        resp_siswa = self.client.get("/siswa/dashboard")
        self.assertEqual(resp_siswa.status_code, 302)
        self.assertTrue(resp_siswa.headers["Location"].endswith("/login/siswa"))

        resp_guru = self.client.get("/guru/bank-soal")
        self.assertEqual(resp_guru.status_code, 302)
        self.assertTrue(resp_guru.headers["Location"].endswith("/login/staf"))

        resp_admin = self.client.get("/admin/dashboard")
        self.assertEqual(resp_admin.status_code, 302)
        self.assertTrue(resp_admin.headers["Location"].endswith("/login/staf"))

    def test_siswa_login_redirects_to_siswa_dashboard_and_blocks_other_roles(self) -> None:
        resp = self.client.post(
            "/login/siswa",
            data={"username": "2026001", "password": "siswa123"},
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers["Location"].endswith("/siswa/dashboard"))

        dash = self.client.get("/siswa/dashboard")
        self.assertEqual(dash.status_code, 200)
        body = dash.get_data(as_text=True)
        self.assertIn("Andi Pratama", body)
        self.assertIn("XI RPL 1", body)

        # Siswa tidak boleh mengakses halaman Guru atau Admin
        self.assertEqual(self.client.get("/guru/bank-soal").status_code, 403)
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 403)

    def test_guru_login_redirects_to_guru_bank_soal_and_blocks_admin(self) -> None:
        resp = self.client.post(
            "/login/staf",
            data={"username": "guru_pbo", "password": "guru123", "selected_role": "guru"},
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers["Location"].endswith("/guru/bank-soal"))

        page = self.client.get("/guru/bank-soal")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Budi Santoso, S.Kom", page.get_data(as_text=True))

        # Guru tidak boleh mengakses halaman Siswa atau Admin
        self.assertEqual(self.client.get("/siswa/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 403)

    def test_admin_login_redirects_to_admin_dashboard_and_blocks_guru(self) -> None:
        resp = self.client.post(
            "/login/staf",
            data={"username": "admin", "password": "admin123", "selected_role": "admin"},
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers["Location"].endswith("/admin/dashboard"))

        page = self.client.get("/admin/dashboard")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Administrator TryCBT", page.get_data(as_text=True))

        # Admin tidak boleh mengakses halaman Siswa atau Guru
        self.assertEqual(self.client.get("/siswa/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/guru/bank-soal").status_code, 403)

    def test_portal_mismatch_is_rejected_with_clear_message(self) -> None:
        # Guru mencoba login di portal siswa
        resp_guru_on_siswa = self.client.post(
            "/login/siswa",
            data={"username": "guru_pbo", "password": "guru123"},
        )
        self.assertEqual(resp_guru_on_siswa.status_code, 200)
        self.assertIn("Portal Guru &amp; Admin", resp_guru_on_siswa.get_data(as_text=True))

        # Siswa mencoba login di portal staf
        resp_siswa_on_staf = self.client.post(
            "/login/staf",
            data={"username": "2026001", "password": "siswa123", "selected_role": "guru"},
        )
        self.assertEqual(resp_siswa_on_staf.status_code, 200)
        self.assertIn("Portal Siswa", resp_siswa_on_staf.get_data(as_text=True))

    def test_invalid_password_and_inactive_user_fail(self) -> None:
        bad_pw = self.client.post(
            "/login/siswa",
            data={"username": "2026001", "password": "salah"},
        )
        self.assertEqual(bad_pw.status_code, 200)
        self.assertIn("Username atau password salah", bad_pw.get_data(as_text=True))

        inactive = self.client.post(
            "/login/siswa",
            data={"username": "nonaktif", "password": "siswa123"},
        )
        self.assertEqual(inactive.status_code, 200)
        self.assertIn("Username atau password salah", inactive.get_data(as_text=True))

    def test_logout_clears_session_and_redirects_by_previous_role(self) -> None:
        self.client.post("/login/staf", data={"username": "admin", "password": "admin123"})
        logout_resp = self.client.get("/logout", follow_redirects=False)
        self.assertEqual(logout_resp.status_code, 302)
        self.assertTrue(logout_resp.headers["Location"].endswith("/login/staf"))
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 302)

    def test_static_assets_served_properly(self) -> None:
        for path in (
            "/static/palette.css",
            "/static/tailwind-config.js",
            "/static/images/login-siswa-ilustrasi.png",
            "/static/images/login-staf-ilustrasi.png",
        ):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"Gagal memuat {path}")
            resp.close()

    def test_mysql_connection_error_shows_friendly_alert(self) -> None:
        broken_app = create_app(user_dao=_BrokenDBUserDAO(), secret_key="test-secret")
        broken_app.config["TESTING"] = True
        client = broken_app.test_client()
        resp = client.post("/login/siswa", data={"username": "2026001", "password": "siswa123"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("MySQL", resp.get_data(as_text=True))

    def test_login_pages_title_and_no_tka_references(self) -> None:
        for path in ("/login/siswa", "/login/staf"):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200)
            body = resp.get_data(as_text=True)
            self.assertIn("Computer Based Test (CBT)", body)
            self.assertNotIn("Tes Kemampuan Akademik", body)
            self.assertIsNone(re.search(r"\btka\b", body, re.IGNORECASE))


if __name__ == "__main__":
    unittest.main()
