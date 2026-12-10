from __future__ import annotations

from datetime import datetime, timedelta
import io
import tempfile
import unittest
from pathlib import Path

import bcrypt
import mysql.connector
from pypdf import PdfReader

from model.admin import Admin
from model.guru import Guru
from model.hasil_ujian import HasilUjian
from model.jadwal_ujian import JadwalUjian
from model.jawaban_siswa import JawabanSiswa
from model.mata_pelajaran import MataPelajaran
from model.opsi_jawaban import OpsiJawaban
from model.siswa import Siswa
from model.soal import Soal
from model.user import User
from service.jadwal_service import JadwalService
from service.laporan_service import LaporanService
from service.master_data_service import MasterDataService
from service.soal_service import SoalService
from service.ujian_service import UjianService
from util.media_storage import MediaStorage
from web import create_app


def _hash_pw(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


class _FakeUserRepo:
    def __init__(self) -> None:
        self._next_id = 10
        pw_admin = _hash_pw("admin123")
        pw_guru = _hash_pw("guru123")
        pw_siswa = _hash_pw("siswa123")
        self._users: dict[int, User] = {
            1: Admin(
                id_user=1,
                username="admin",
                password_hash=pw_admin,
                nama="Administrator TryCBT",
                role="Admin",
                is_active=True,
                level_akses="superadmin",
            ),
            2: Guru(
                id_user=2,
                username="guru_pbo",
                password_hash=pw_guru,
                nama="Budi Santoso, S.Kom",
                role="Guru",
                is_active=True,
                nip="198501012010011001",
                id_mapel=1,
            ),
            4: Siswa(
                id_user=4,
                username="2026001",
                password_hash=pw_siswa,
                nama="Andi Pratama",
                role="Siswa",
                is_active=True,
                nis="2026001",
                kelas="5A",
            ),
            5: Siswa(
                id_user=5,
                username="2026002",
                password_hash=pw_siswa,
                nama="Dewi Lestari",
                role="Siswa",
                is_active=True,
                nis="2026002",
                kelas="5B",
            ),
        }

    def login(self, username: str, plain_password: str) -> User | None:
        for u in self._users.values():
            if u.username == username.strip() and u.login(plain_password):
                return u
        return None

    def find_by_id(self, id_user: int) -> User | None:
        return self._users.get(id_user)


class _FakeSiswaDAO:
    def __init__(self, user_repo: _FakeUserRepo) -> None:
        self._repo = user_repo

    def find_all(self) -> list[Siswa]:
        return [u for u in self._repo._users.values() if isinstance(u, Siswa)]

    def find_by_id(self, id_siswa: int) -> Siswa | None:
        u = self._repo._users.get(id_siswa)
        return u if isinstance(u, Siswa) else None

    def insert(self, s: Siswa, plain_password: str | None = None) -> int:
        if any(u.username == s.username for u in self._repo._users.values()):
            raise mysql.connector.IntegrityError("Duplicate username")
        if any(u.nis == s.nis for u in self.find_all()):
            raise mysql.connector.IntegrityError("Duplicate nis")
        s.id_user = self._repo._next_id
        self._repo._next_id += 1
        s.password_hash = _hash_pw(plain_password or "siswa123")
        s.role = "Siswa"
        self._repo._users[s.id_user] = s
        return s.id_user

    def update(self, s: Siswa, plain_password: str | None = None) -> bool:
        if s.id_user not in self._repo._users:
            return False
        if plain_password:
            s.password_hash = _hash_pw(plain_password)
        self._repo._users[s.id_user] = s
        return True

    def delete(self, id_siswa: int) -> bool:
        u = self._repo._users.get(id_siswa)
        if not isinstance(u, Siswa):
            return False
        del self._repo._users[id_siswa]
        return True


class _FakeGuruDAO:
    def __init__(self, user_repo: _FakeUserRepo) -> None:
        self._repo = user_repo

    def find_all(self) -> list[Guru]:
        return [u for u in self._repo._users.values() if isinstance(u, Guru)]

    def find_by_id(self, id_guru: int) -> Guru | None:
        u = self._repo._users.get(id_guru)
        return u if isinstance(u, Guru) else None

    def insert(self, g: Guru, plain_password: str | None = None) -> int:
        if any(u.username == g.username for u in self._repo._users.values()):
            raise mysql.connector.IntegrityError("Duplicate username")
        if any(u.nip == g.nip for u in self.find_all()):
            raise mysql.connector.IntegrityError("Duplicate nip")
        g.id_user = self._repo._next_id
        self._repo._next_id += 1
        g.password_hash = _hash_pw(plain_password or "guru123")
        g.role = "Guru"
        self._repo._users[g.id_user] = g
        return g.id_user

    def update(self, g: Guru, plain_password: str | None = None) -> bool:
        if g.id_user not in self._repo._users:
            return False
        if plain_password:
            g.password_hash = _hash_pw(plain_password)
        self._repo._users[g.id_user] = g
        return True

    def delete(self, id_guru: int) -> bool:
        u = self._repo._users.get(id_guru)
        if not isinstance(u, Guru):
            return False
        del self._repo._users[id_guru]
        return True


class _FakeMapelDAO:
    def __init__(self, guru_dao: _FakeGuruDAO, jadwal_dao: _FakeJadwalDAO) -> None:
        self._next_id = 3
        self._guru_dao = guru_dao
        self._jadwal_dao = jadwal_dao
        self._mapel: dict[int, MataPelajaran] = {
            1: MataPelajaran(1, "LIT-5", "Literasi Membaca", 75.0),
            2: MataPelajaran(2, "NUM-5", "Numerasi", 75.0),
        }

    def find_all(self) -> list[MataPelajaran]:
        return list(self._mapel.values())

    def find_by_id(self, id_mapel: int) -> MataPelajaran | None:
        return self._mapel.get(id_mapel)

    def insert(self, m: MataPelajaran) -> int:
        if any(item.kode_mapel.upper() == m.kode_mapel.upper() for item in self._mapel.values()):
            raise mysql.connector.IntegrityError("Duplicate kode_mapel")
        m.id_mapel = self._next_id
        self._next_id += 1
        self._mapel[m.id_mapel] = m
        return m.id_mapel

    def update(self, m: MataPelajaran) -> bool:
        if m.id_mapel not in self._mapel:
            return False
        self._mapel[m.id_mapel] = m
        return True

    def delete(self, id_mapel: int) -> bool:
        if id_mapel not in self._mapel:
            return False
        if any(g.id_mapel == id_mapel for g in self._guru_dao.find_all()):
            raise mysql.connector.IntegrityError(msg="Foreign key guru", errno=1451)
        if any(j.id_mapel == id_mapel for j in self._jadwal_dao.find_all()):
            raise mysql.connector.IntegrityError(msg="Foreign key jadwal", errno=1451)
        del self._mapel[id_mapel]
        return True


class _FakeJadwalDAO:
    def __init__(self) -> None:
        now = datetime.now()
        self._next_id = 2
        self._jadwal: dict[int, JadwalUjian] = {
            1: JadwalUjian(
                id_jadwal=1,
                id_mapel=1,
                nama_ujian="Tryout Literasi 1",
                waktu_mulai=now - timedelta(hours=1),
                waktu_selesai=now + timedelta(hours=3),
                durasi_menit=60,
                token="LIT123",
            )
        }

    def find_all(self) -> list[JadwalUjian]:
        return list(self._jadwal.values())

    def find_active(self) -> list[JadwalUjian]:
        return [j for j in self._jadwal.values() if j.is_aktif()]

    def find_by_id(self, id_jadwal: int) -> JadwalUjian | None:
        return self._jadwal.get(id_jadwal)

    def insert(self, j: JadwalUjian) -> int:
        j.id_jadwal = self._next_id
        self._next_id += 1
        if not j.token:
            j.generate_token()
        self._jadwal[j.id_jadwal] = j
        return j.id_jadwal

    def update(self, j: JadwalUjian) -> bool:
        if j.id_jadwal not in self._jadwal:
            return False
        self._jadwal[j.id_jadwal] = j
        return True

    def delete(self, id_jadwal: int) -> bool:
        return self._jadwal.pop(id_jadwal, None) is not None

    def generate_token(self, id_jadwal: int) -> str | None:
        j = self._jadwal.get(id_jadwal)
        if j is None:
            return None
        old_token = j.token
        while True:
            new_token = j.generate_token()
            if new_token != old_token:
                return new_token


class _FakeSoalDAO:
    def __init__(self) -> None:
        self._soal = [
            Soal(
                id_soal=1,
                id_mapel=1,
                jenis_soal="PG",
                pertanyaan="Ide pokok paragraf pertama adalah?",
                bobot=100.0,
                pembahasan="Ide pokok berada di kalimat utama.",
                opsi_jawaban=[
                    OpsiJawaban(1, 1, "A", "Ketahanan pangan", True),
                    OpsiJawaban(2, 1, "B", "Cuaca ekstrem", False),
                ],
            )
        ]

    def find_by_mapel(self, id_mapel: int) -> list[Soal]:
        return [s for s in self._soal if s.id_mapel == id_mapel]


class _FakeHasilDAO:
    def __init__(self) -> None:
        self._hasil = [
            HasilUjian(
                id_hasil=1,
                id_jadwal=1,
                id_siswa=4,
                nilai_akhir=100.0,
                total_benar=1,
                total_salah=0,
                status_kelulusan="LULUS",
                status_ujian="SELESAI",
                daftar_jawaban=[JawabanSiswa(1, 1, 1, "A", True, 100.0)],
            ),
            HasilUjian(
                id_hasil=2,
                id_jadwal=1,
                id_siswa=5,
                nilai_akhir=40.0,
                total_benar=0,
                total_salah=1,
                status_kelulusan="TIDAK LULUS",
                status_ujian="SELESAI",
                daftar_jawaban=[JawabanSiswa(2, 1, 1, "B", False, 0.0)],
            ),
        ]

    def find_all(self) -> list[HasilUjian]:
        return list(self._hasil)

    def find_by_jadwal(self, id_jadwal: int) -> list[HasilUjian]:
        return [h for h in self._hasil if h.id_jadwal == id_jadwal]

    def find_by_siswa(self, id_siswa: int) -> list[HasilUjian]:
        return [h for h in self._hasil if h.id_siswa == id_siswa]


class _BrokenMasterService:
    def daftar_siswa(self):
        raise mysql.connector.Error("Connection refused")


class WebAdminTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.media_storage = MediaStorage(base_dir=Path(self._tmpdir.name))
        self.user_repo = _FakeUserRepo()
        self.siswa_dao = _FakeSiswaDAO(self.user_repo)
        self.guru_dao = _FakeGuruDAO(self.user_repo)
        self.jadwal_dao = _FakeJadwalDAO()
        self.mapel_dao = _FakeMapelDAO(self.guru_dao, self.jadwal_dao)
        self.soal_dao = _FakeSoalDAO()
        self.hasil_dao = _FakeHasilDAO()

        self.app = create_app(
            user_dao=self.user_repo,
            ujian_service=UjianService(
                jadwal_dao=self.jadwal_dao,
                mapel_dao=self.mapel_dao,
                soal_dao=self.soal_dao,
                hasil_dao=self.hasil_dao,
                siswa_dao=self.siswa_dao,
            ),
            soal_service=SoalService(
                soal_dao=self.soal_dao,
                mapel_dao=self.mapel_dao,
                media_storage=self.media_storage,
            ),
            jadwal_service=JadwalService(
                jadwal_dao=self.jadwal_dao,
                mapel_dao=self.mapel_dao,
            ),
            master_data_service=MasterDataService(
                siswa_dao=self.siswa_dao,
                guru_dao=self.guru_dao,
                mapel_dao=self.mapel_dao,
            ),
            laporan_service=LaporanService(
                hasil_dao=self.hasil_dao,
                siswa_dao=self.siswa_dao,
                jadwal_dao=self.jadwal_dao,
                mapel_dao=self.mapel_dao,
            ),
            media_storage=self.media_storage,
            secret_key="test-secret-admin",
        )
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _login_admin(self) -> None:
        resp = self.client.post(
            "/login/staf",
            data={"username": "admin", "password": "admin123", "selected_role": "admin"},
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)

    def test_rbac_memblokir_siswa_dan_guru_pada_seluruh_rute_admin(self) -> None:
        admin_urls = (
            "/admin/dashboard",
            "/admin/jadwal",
            "/admin/siswa",
            "/admin/guru",
            "/admin/mapel",
            "/admin/rekap-nilai",
            "/admin/rekap-nilai/pdf",
            "/admin/hasil/1",
        )
        self.client.post("/login/siswa", data={"username": "2026001", "password": "siswa123"})
        for url in admin_urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.client.get("/logout")

        self.client.post(
            "/login/staf",
            data={"username": "guru_pbo", "password": "guru123", "selected_role": "guru"},
        )
        for url in admin_urls:
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_dashboard_dinamis_dan_mysql_error_graceful(self) -> None:
        self._login_admin()
        dash = self.client.get("/admin/dashboard")
        self.assertEqual(dash.status_code, 200)
        html = dash.get_data(as_text=True)
        self.assertIn("2 Siswa", html)
        self.assertIn("1 Akun", html)
        self.assertIn("2 Mapel", html)
        self.assertIn("Literasi Membaca", html)
        self.assertIn("Siap Ujian", html)
        self.assertIn("Soal Kosong", html)

        broken_app = create_app(
            user_dao=self.user_repo,
            master_data_service=_BrokenMasterService(),
            secret_key="test-broken-admin",
        )
        broken_app.config["TESTING"] = True
        broken_client = broken_app.test_client()
        broken_client.post(
            "/login/staf",
            data={"username": "admin", "password": "admin123", "selected_role": "admin"},
        )
        broken_resp = broken_client.get("/admin/dashboard")
        self.assertEqual(broken_resp.status_code, 200)
        self.assertIn("MySQL", broken_resp.get_data(as_text=True))

    def test_crud_mapel_dan_proteksi_hapus_terpakai(self) -> None:
        self._login_admin()
        # KKM > 100 ditolak
        bad_kkm = self.client.post(
            "/admin/mapel/tambah",
            data={"kode_mapel": "IPA-5", "nama_mapel": "IPAS", "kkm": "120"},
            follow_redirects=True,
        )
        self.assertIn("antara 0 hingga 100", bad_kkm.get_data(as_text=True))

        # Tambah mapel valid
        ok_add = self.client.post(
            "/admin/mapel/tambah",
            data={"kode_mapel": "IPA-5", "nama_mapel": "IPAS Terpadu", "kkm": "78"},
            follow_redirects=True,
        )
        self.assertIn("berhasil ditambahkan", ok_add.get_data(as_text=True))
        self.assertIn("IPAS Terpadu", ok_add.get_data(as_text=True))

        # Edit mapel baru (id=3)
        ok_edit = self.client.post(
            "/admin/mapel/3/edit",
            data={"kode_mapel": "IPAS-5", "nama_mapel": "Ilmu Pengetahuan Alam", "kkm": "80"},
            follow_redirects=True,
        )
        self.assertIn("Mata pelajaran berhasil diperbarui", ok_edit.get_data(as_text=True))
        self.assertIn("Ilmu Pengetahuan Alam", ok_edit.get_data(as_text=True))

        # Hapus mapel 1 gagal karena masih dipakai guru/jadwal
        fail_del = self.client.post("/admin/mapel/1/hapus", follow_redirects=True)
        self.assertIn("masih digunakan", fail_del.get_data(as_text=True))

        # Hapus mapel 3 berhasil
        ok_del = self.client.post("/admin/mapel/3/hapus", follow_redirects=True)
        self.assertIn("Mata pelajaran berhasil dihapus", ok_del.get_data(as_text=True))

    def test_crud_siswa_dan_guru(self) -> None:
        self._login_admin()

        # Tambah siswa baru
        add_s = self.client.post(
            "/admin/siswa/tambah",
            data={
                "nama": "Bima Sakti",
                "nis": "2026003",
                "kelas": "6A",
                "password": "rahasia",
                "is_active": "1",
            },
            follow_redirects=True,
        )
        self.assertIn("Bima Sakti", add_s.get_data(as_text=True))

        # Filter kelas 6A hanya menampilkan Bima Sakti (tidak menampilkan Andi Pratama / 2026001)
        filtered_s = self.client.get("/admin/siswa?kelas=6A").get_data(as_text=True)
        self.assertIn("Bima Sakti", filtered_s)
        self.assertIn("Menampilkan 1 siswa", filtered_s)
        self.assertNotIn("@2026001", filtered_s)

        # Edit siswa (id=10 -> nonaktifkan akun)
        edit_s = self.client.post(
            "/admin/siswa/10/edit",
            data={"nama": "Bima Sakti Putra", "nis": "2026003", "kelas": "6B"},
            follow_redirects=True,
        )
        self.assertIn("Data siswa berhasil diperbarui", edit_s.get_data(as_text=True))
        self.assertFalse(self.siswa_dao.find_by_id(10).is_active)

        # Hapus siswa
        del_s = self.client.post("/admin/siswa/10/hapus", follow_redirects=True)
        self.assertIn("Data siswa berhasil dihapus", del_s.get_data(as_text=True))
        self.assertIsNone(self.siswa_dao.find_by_id(10))

        # Tambah guru baru (id=11)
        add_g = self.client.post(
            "/admin/guru/tambah",
            data={
                "nama": "Rina Wijaya, S.Pd",
                "nip": "199001012015012001",
                "id_mapel": "2",
                "password": "guru123",
                "is_active": "1",
            },
            follow_redirects=True,
        )
        self.assertIn("Rina Wijaya, S.Pd", add_g.get_data(as_text=True))

        # Edit guru
        edit_g = self.client.post(
            "/admin/guru/11/edit",
            data={
                "nama": "Rina Wijaya, M.Pd",
                "nip": "199001012015012001",
                "id_mapel": "1",
                "is_active": "1",
            },
            follow_redirects=True,
        )
        self.assertIn("Data guru berhasil diperbarui", edit_g.get_data(as_text=True))

        # Hapus guru
        del_g = self.client.post("/admin/guru/11/hapus", follow_redirects=True)
        self.assertIn("Data guru berhasil dihapus", del_g.get_data(as_text=True))

    def test_crud_jadwal_dan_regenerate_token(self) -> None:
        self._login_admin()
        now = datetime.now()
        mulai_str = (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
        selesai_str = (now + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")

        # Validasi waktu terbalik ditolak
        bad_time = self.client.post(
            "/admin/jadwal/tambah",
            data={
                "id_mapel": "2",
                "nama_ujian": "Tryout Numerasi",
                "waktu_mulai": selesai_str,
                "waktu_selesai": mulai_str,
                "durasi_menit": "60",
            },
            follow_redirects=True,
        )
        self.assertIn("lebih akhir", bad_time.get_data(as_text=True))

        # Tambah jadwal valid dengan token otomatis
        ok_add = self.client.post(
            "/admin/jadwal/tambah",
            data={
                "id_mapel": "2",
                "nama_ujian": "Tryout Numerasi 1",
                "waktu_mulai": mulai_str,
                "waktu_selesai": selesai_str,
                "durasi_menit": "75",
            },
            follow_redirects=True,
        )
        self.assertIn("Tryout Numerasi 1", ok_add.get_data(as_text=True))
        jadwal_baru = self.jadwal_dao.find_by_id(2)
        self.assertIsNotNone(jadwal_baru)
        assert jadwal_baru is not None
        token_awal = jadwal_baru.token

        # Regenerate token
        regen = self.client.post("/admin/jadwal/2/token", follow_redirects=True)
        self.assertIn("Token baru untuk jadwal #2", regen.get_data(as_text=True))
        self.assertNotEqual(self.jadwal_dao.find_by_id(2).token, token_awal)

        # Edit jadwal
        edit_j = self.client.post(
            "/admin/jadwal/2/edit",
            data={
                "id_mapel": "2",
                "nama_ujian": "Tryout Numerasi Final",
                "waktu_mulai": mulai_str,
                "waktu_selesai": selesai_str,
                "durasi_menit": "90",
                "token": "NUM999",
            },
            follow_redirects=True,
        )
        self.assertIn("Jadwal ujian berhasil diperbarui", edit_j.get_data(as_text=True))
        self.assertEqual(self.jadwal_dao.find_by_id(2).token, "NUM999")

        # Hapus jadwal
        del_j = self.client.post("/admin/jadwal/2/hapus", follow_redirects=True)
        self.assertIn("Jadwal ujian berhasil dihapus", del_j.get_data(as_text=True))

    def test_rekap_nilai_filter_detail_dan_ekspor_pdf(self) -> None:
        self._login_admin()

        rekap_all = self.client.get("/admin/rekap-nilai")
        self.assertEqual(rekap_all.status_code, 200)
        html_all = rekap_all.get_data(as_text=True)
        self.assertIn("Andi Pratama", html_all)
        self.assertIn("Dewi Lestari", html_all)

        # Filter kelas 5A hanya tampilkan Andi Pratama
        rekap_5a = self.client.get("/admin/rekap-nilai?kelas=5A")
        html_5a = rekap_5a.get_data(as_text=True)
        self.assertIn("Andi Pratama", html_5a)
        self.assertNotIn("Dewi Lestari", html_5a)

        # Detail hasil siswa oleh Admin
        detail = self.client.get("/admin/hasil/1")
        self.assertEqual(detail.status_code, 200)
        detail_html = detail.get_data(as_text=True)
        self.assertIn("Andi Pratama", detail_html)
        self.assertIn("Ide pokok berada di kalimat utama.", detail_html)
        self.assertEqual(self.client.get("/admin/hasil/999").status_code, 404)

        # Ekspor PDF Admin (termasuk nama ujian & nama kelas saat difilter)
        pdf = self.client.get("/admin/rekap-nilai/pdf?id_mapel=1&id_jadwal=1&kelas=5A")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.mimetype, "application/pdf")
        self.assertTrue(pdf.data.startswith(b"%PDF-"))
        cd_header = pdf.headers.get("Content-Disposition", "")
        self.assertIn("Tryout_Literasi_1", cd_header)
        self.assertIn("kelas_5A", cd_header)
        pdf_text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf.data)).pages)
        self.assertIn("Tryout Literasi 1", pdf_text)
        self.assertIn("Kelas 5A", pdf_text)
        pdf.close()


if __name__ == "__main__":
    unittest.main()
