from __future__ import annotations

import io
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import bcrypt
import mysql.connector
from PIL import Image

from model.hasil_ujian import HasilUjian
from model.jadwal_ujian import JadwalUjian
from model.mata_pelajaran import MataPelajaran
from model.opsi_jawaban import OpsiJawaban
from model.siswa import Siswa
from model.soal import Soal
from model.user import User
from service.exceptions import ExamSessionError
from service.ujian_service import UjianService
from util.media_storage import MediaStorage
from web import create_app


def _hash_pw(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(37, 99, 235)).save(buf, format="PNG")
    return buf.getvalue()


class _FakeUserAndSiswaDAO:
    """In-memory DAO untuk user siswa dan lookup siswa pada UjianService."""

    def __init__(self) -> None:
        pw = _hash_pw("siswa123")
        self._siswa: dict[int, Siswa] = {
            4: Siswa(
                id_user=4,
                username="2026001",
                password_hash=pw,
                nama="Andi Pratama",
                role="Siswa",
                is_active=True,
                nis="2026001",
                kelas="XI RPL 1",
            ),
            5: Siswa(
                id_user=5,
                username="2026002",
                password_hash=pw,
                nama="Dewi Lestari",
                role="Siswa",
                is_active=True,
                nis="2026002",
                kelas="XI RPL 1",
            ),
        }

    def login(self, username: str, plain_password: str) -> User | None:
        for s in self._siswa.values():
            if s.username == username.strip() and s.login(plain_password):
                return s
        return None

    def find_by_id(self, id_user: int) -> Siswa | None:
        return self._siswa.get(id_user)


class _FakeMapelDAO:
    def __init__(self) -> None:
        self._mapel = {
            1: MataPelajaran(
                id_mapel=1,
                kode_mapel="PBO-11",
                nama_mapel="Pemrograman Berorientasi Objek",
                kkm=75.0,
            )
        }

    def find_all(self) -> list[MataPelajaran]:
        return list(self._mapel.values())

    def find_by_id(self, id_mapel: int) -> MataPelajaran | None:
        return self._mapel.get(id_mapel)


class _FakeJadwalDAO:
    def __init__(self) -> None:
        now = datetime.now()
        self._jadwal = {
            1: JadwalUjian(
                id_jadwal=1,
                id_mapel=1,
                nama_ujian="Ujian Tengah Semester PBO",
                waktu_mulai=now - timedelta(hours=1),
                waktu_selesai=now + timedelta(hours=4),
                durasi_menit=60,
                token="PBO123",
            )
        }

    def find_active(self) -> list[JadwalUjian]:
        return [j for j in self._jadwal.values() if j.is_aktif()]

    def find_all(self) -> list[JadwalUjian]:
        return list(self._jadwal.values())

    def find_by_id(self, id_jadwal: int) -> JadwalUjian | None:
        return self._jadwal.get(id_jadwal)


class _FakeSoalDAO:
    def __init__(self, img_soal_path: str, img_opsi_path: str) -> None:
        self._soal = [
            Soal(
                id_soal=1,
                id_mapel=1,
                jenis_soal="PG",
                pertanyaan="Konsep menyembunyikan detail implementasi disebut?",
                gambar_soal=img_soal_path,
                bobot=25.0,
                pembahasan="Encapsulation membungkus data dan method.",
                opsi_jawaban=[
                    OpsiJawaban(1, 1, "A", "Inheritance", False),
                    OpsiJawaban(2, 1, "B", "Encapsulation", True, gambar_opsi=img_opsi_path),
                ],
            ),
            Soal(
                id_soal=2,
                id_mapel=1,
                jenis_soal="PG_KOMPLEKS",
                pertanyaan="Pilih pilar utama PBO!",
                bobot=50.0,
                pembahasan="Pilar PBO meliputi Inheritance dan Polymorphism.",
                opsi_jawaban=[
                    OpsiJawaban(3, 2, "A", "Inheritance", True),
                    OpsiJawaban(4, 2, "B", "Polymorphism", True),
                    OpsiJawaban(5, 2, "C", "Normalization", False),
                ],
            ),
            Soal(
                id_soal=3,
                id_mapel=1,
                jenis_soal="BENAR_SALAH",
                pertanyaan="Abstract class Python dapat langsung diinstansiasi.",
                bobot=25.0,
                pembahasan="Abstract class tidak bisa diinstansiasi langsung.",
                opsi_jawaban=[
                    OpsiJawaban(6, 3, "A", "Benar", False),
                    OpsiJawaban(7, 3, "B", "Salah", True),
                ],
            ),
        ]

    def find_by_mapel(self, id_mapel: int) -> list[Soal]:
        return [s for s in self._soal if s.id_mapel == id_mapel]


class _FakeHasilUjianDAO:
    def __init__(self) -> None:
        self._next_id = 1
        self._hasil: list[HasilUjian] = []

    def sudah_mengerjakan(self, id_jadwal: int, id_siswa: int) -> bool:
        return any(
            h.id_jadwal == id_jadwal and h.id_siswa == id_siswa and h.status_ujian == "SELESAI"
            for h in self._hasil
        )

    def insert(self, h: HasilUjian) -> int:
        h.id_hasil = self._next_id
        self._next_id += 1
        for item in h.daftar_jawaban:
            item.id_hasil = h.id_hasil
        self._hasil.append(h)
        return h.id_hasil

    def find_by_siswa(self, id_siswa: int) -> list[HasilUjian]:
        return [h for h in self._hasil if h.id_siswa == id_siswa]

    def find_all(self) -> list[HasilUjian]:
        return list(self._hasil)


class _BrokenUjianService:
    def daftar_ujian_aktif(self, id_siswa: int | None = None) -> list[dict]:
        raise mysql.connector.Error("Connection refused")

    def lihat_riwayat_nilai(self, id_siswa: int) -> list[dict]:
        raise mysql.connector.Error("Connection refused")


class WebSiswaTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.media_storage = MediaStorage(base_dir=Path(self._tmpdir.name))
        img_soal = self.media_storage.simpan_gambar(_make_png_bytes(), kategori="soal", filename="s1.png")
        img_opsi = self.media_storage.simpan_gambar(_make_png_bytes(), kategori="opsi", filename="o1.png")

        self.user_dao = _FakeUserAndSiswaDAO()
        self.hasil_dao = _FakeHasilUjianDAO()
        self.ujian_service = UjianService(
            jadwal_dao=_FakeJadwalDAO(),
            mapel_dao=_FakeMapelDAO(),
            soal_dao=_FakeSoalDAO(img_soal, img_opsi),
            hasil_dao=self.hasil_dao,
            siswa_dao=self.user_dao,
        )
        self.img_soal_rel = img_soal[len("uploads/") :]
        self.img_opsi_rel = img_opsi[len("uploads/") :]

        self.app = create_app(
            user_dao=self.user_dao,
            ujian_service=self.ujian_service,
            media_storage=self.media_storage,
            secret_key="test-secret-siswa",
        )
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _login_siswa(self, username: str = "2026001") -> None:
        resp = self.client.post(
            "/login/siswa",
            data={"username": username, "password": "siswa123"},
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)

    def test_dashboard_renders_active_exam_and_requires_token_to_enter_room(self) -> None:
        self._login_siswa("2026001")

        dash = self.client.get("/siswa/dashboard")
        self.assertEqual(dash.status_code, 200)
        body = dash.get_data(as_text=True)
        self.assertIn("Ujian Tengah Semester PBO", body)
        self.assertIn("PBO-11", body)

        # Akses ruang ujian langsung tanpa verifikasi token ditolak ke dashboard
        direct = self.client.get("/siswa/ujian/1", follow_redirects=True)
        self.assertEqual(direct.status_code, 200)
        self.assertIn("masukkan token ujian terlebih dahulu", direct.get_data(as_text=True))

        # Token salah ditolak
        bad_token = self.client.post(
            "/siswa/mulai-ujian",
            data={"id_jadwal": "1", "token": "SALAH9"},
            follow_redirects=True,
        )
        self.assertEqual(bad_token.status_code, 200)
        self.assertIn("Token ujian yang Anda masukkan salah", bad_token.get_data(as_text=True))

    def test_full_exam_flow_pg_pgk_bs_and_media_serving(self) -> None:
        # Unauthenticated request ke /uploads ditolak
        unauth_media = self.client.get(f"/uploads/{self.img_soal_rel}")
        self.assertEqual(unauth_media.status_code, 403)
        unauth_media.close()

        self._login_siswa("2026001")

        # Token benar membuka ruang ujian
        start = self.client.post(
            "/siswa/mulai-ujian",
            data={"id_jadwal": "1", "token": "pbo123"},
            follow_redirects=False,
        )
        self.assertEqual(start.status_code, 302)
        self.assertTrue(start.headers["Location"].endswith("/siswa/ujian/1"))

        room = self.client.get("/siswa/ujian/1")
        self.assertEqual(room.status_code, 200)
        room_html = room.get_data(as_text=True)
        self.assertIn("Konsep menyembunyikan detail implementasi disebut?", room_html)
        self.assertIn("Pilih pilar utama PBO!", room_html)
        self.assertIn("Abstract class Python dapat langsung diinstansiasi.", room_html)
        self.assertIn(f"/uploads/{self.img_soal_rel}", room_html)
        self.assertIn(f"/uploads/{self.img_opsi_rel}", room_html)
        self.assertIn('id="sidebar-finish-btn" class="hidden ', room_html)
        self.assertIn('id="sidebar-finish-hint"', room_html)
        self.assertIn("function isAllQuestionsAnswered()", room_html)

        # File upload dapat dimuat oleh user terautentikasi, dan traversal/gitkeep ditolak
        ok_img = self.client.get(f"/uploads/{self.img_soal_rel}")
        self.assertEqual(ok_img.status_code, 200)
        ok_img.close()
        self.assertEqual(self.client.get("/uploads/soal/.gitkeep").status_code, 404)
        self.assertEqual(self.client.get("/uploads/lain/rahasia.png").status_code, 404)

        # Submit jawaban lengkap (PG=B, PG_KOMPLEKS=[B, A, B] dideduplikasi/urut menjadi A,B, BENAR_SALAH=B -> skor 100.00 LULUS)
        submit = self.client.post(
            "/siswa/ujian/1/submit",
            data={
                "jawaban_1": "B",
                "jawaban_2": ["B", "A", "B"],
                "jawaban_3": "B",
            },
            follow_redirects=False,
        )
        self.assertEqual(submit.status_code, 302)
        self.assertTrue(submit.headers["Location"].endswith("/siswa/hasil/1"))

        hasil_page = self.client.get("/siswa/hasil/1")
        self.assertEqual(hasil_page.status_code, 200)
        hasil_html = hasil_page.get_data(as_text=True)
        self.assertIn("100.00", hasil_html)
        self.assertIn("LULUS", hasil_html)
        self.assertIn("Encapsulation membungkus data dan method.", hasil_html)
        self.assertIn("Pilihan Ganda", hasil_html)
        self.assertIn("PG Kompleks", hasil_html)
        self.assertIn("Benar / Salah", hasil_html)
        self.assertIn("Kunci:", hasil_html)
        self.assertIn("A, B", hasil_html)

        # Dashboard kini menampilkan status selesai & riwayat nilai
        dash_after = self.client.get("/siswa/dashboard")
        dash_html = dash_after.get_data(as_text=True)
        self.assertIn("Sudah Selesai Dikerjakan", dash_html)
        self.assertIn("100.00", dash_html)

        # Tidak dapat mengerjakan ulang jadwal yang sudah selesai
        retry = self.client.post(
            "/siswa/mulai-ujian",
            data={"id_jadwal": "1", "token": "PBO123"},
            follow_redirects=True,
        )
        self.assertIn("sudah menyelesaikan ujian", retry.get_data(as_text=True))

    def test_hasil_authorization_and_not_found(self) -> None:
        # Siswa 4 mengerjakan ujian -> id_hasil = 1
        self._login_siswa("2026001")
        self.client.post("/siswa/mulai-ujian", data={"id_jadwal": "1", "token": "PBO123"})
        self.client.post("/siswa/ujian/1/submit", data={"jawaban_1": "B"})
        self.client.get("/logout")

        # Siswa 5 login tidak boleh melihat hasil milik Siswa 4
        self._login_siswa("2026002")
        forbidden = self.client.get("/siswa/hasil/1")
        self.assertEqual(forbidden.status_code, 403)

        not_found = self.client.get("/siswa/hasil/999")
        self.assertEqual(not_found.status_code, 404)

    def test_submit_melewati_batas_waktu_jadwal_ditolak(self) -> None:
        self._login_siswa("2026001")
        self.client.post("/siswa/mulai-ujian", data={"id_jadwal": "1", "token": "PBO123"})

        # Simulasi waktu_selesai melewati batas akhir jadwal + grace period
        with self.assertRaises(ExamSessionError):
            self.ujian_service.submit_ujian(
                id_jadwal=1,
                id_siswa=4,
                jawaban_map={1: "B"},
                waktu_selesai=datetime.now() + timedelta(days=2),
            )

        # Simulasi jadwal berakhir tepat saat siswa mencoba submit lewat endpoint web
        jadwal_1 = self.ujian_service._jadwal_dao.find_by_id(1)
        assert jadwal_1 is not None
        jadwal_1.waktu_selesai = datetime.now() - timedelta(minutes=10)
        resp = self.client.post(
            "/siswa/ujian/1/submit",
            data={"jawaban_1": "B"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Waktu jadwal ujian telah berakhir", resp.get_data(as_text=True))

    def test_dashboard_handles_mysql_error_gracefully(self) -> None:
        broken_app = create_app(
            user_dao=self.user_dao,
            ujian_service=_BrokenUjianService(),
            media_storage=self.media_storage,
            secret_key="test-broken-db",
        )
        broken_app.config["TESTING"] = True
        client = broken_app.test_client()
        client.post("/login/siswa", data={"username": "2026001", "password": "siswa123"})
        resp = client.get("/siswa/dashboard")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("MySQL", resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
