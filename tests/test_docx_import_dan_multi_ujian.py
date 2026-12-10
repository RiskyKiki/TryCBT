from __future__ import annotations

import io
import re
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import bcrypt
import mysql.connector
from PIL import Image

from model.admin import Admin
from model.guru import Guru
from model.hasil_ujian import HasilUjian
from model.jadwal_ujian import JadwalUjian
from model.mata_pelajaran import MataPelajaran
from model.opsi_jawaban import OpsiJawaban
from model.siswa import Siswa
from model.soal import Soal
from model.user import User
from service.docx_import_service import DocxImportService
from service.exceptions import ValidationError
from service.jadwal_service import JadwalService
from service.master_data_service import MasterDataService
from service.soal_service import SoalService
from service.ujian_service import UjianService
from util.docx_io import build_docx_document, read_docx_tables
from util.media_storage import MediaStorage
from web import create_app


def _hash_pw(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _make_png_bytes(color: tuple[int, int, int] = (37, 99, 235)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (24, 24), color=color).save(buf, format="PNG")
    return buf.getvalue()


class _FakeUserRepo:
    def __init__(self) -> None:
        self._next_id = 10
        pw = _hash_pw("pass123")
        self._users: dict[int, User] = {
            1: Admin(
                id_user=1,
                username="admin",
                password_hash=pw,
                nama="Admin TryCBT",
                role="Admin",
                is_active=True,
                level_akses="superadmin",
            ),
            2: Guru(
                id_user=2,
                username="guru_pbo",
                password_hash=pw,
                nama="Budi Santoso, S.Kom",
                role="Guru",
                is_active=True,
                nip="198501012010011001",
                id_mapel=1,
            ),
            3: Guru(
                id_user=3,
                username="guru_bd",
                password_hash=pw,
                nama="Siti Aminah, M.Kom",
                role="Guru",
                is_active=True,
                nip="198803152012022002",
                id_mapel=2,
            ),
            4: Siswa(
                id_user=4,
                username="2026001",
                password_hash=pw,
                nama="Andi Pratama",
                role="Siswa",
                is_active=True,
                nis="2026001",
                kelas="5A",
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
    def __init__(self, repo: _FakeUserRepo) -> None:
        self._repo = repo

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


class _FakeGuruDAO:
    def __init__(self, repo: _FakeUserRepo) -> None:
        self._repo = repo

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


class _FakeMapelDAO:
    def __init__(self) -> None:
        self._mapel = {
            1: MataPelajaran(1, "PBO-11", "Pemrograman Berorientasi Objek", 75.0),
            2: MataPelajaran(2, "BD-11", "Basis Data", 75.0),
        }

    def find_all(self) -> list[MataPelajaran]:
        return list(self._mapel.values())

    def find_by_id(self, id_mapel: int) -> MataPelajaran | None:
        return self._mapel.get(id_mapel)


class _FakeJadwalDAO:
    def __init__(self) -> None:
        now = datetime.now()
        self._next_id = 3
        self._jadwal: dict[int, JadwalUjian] = {
            1: JadwalUjian(1, 1, "UTS PBO", now - timedelta(hours=1), now + timedelta(hours=3), 60, "PBO111"),
            2: JadwalUjian(2, 1, "UAS PBO", now - timedelta(hours=1), now + timedelta(hours=3), 90, "PBO222"),
        }

    def find_all(self) -> list[JadwalUjian]:
        return list(self._jadwal.values())

    def find_active(self) -> list[JadwalUjian]:
        return [j for j in self._jadwal.values() if j.is_aktif()]

    def find_by_id(self, id_jadwal: int) -> JadwalUjian | None:
        return self._jadwal.get(id_jadwal)

    def insert(self, j: JadwalUjian) -> int:
        if not j.token:
            j.generate_token()
        j.id_jadwal = self._next_id
        self._next_id += 1
        self._jadwal[j.id_jadwal] = j
        return j.id_jadwal


class _FakeSoalDAO:
    def __init__(self) -> None:
        self._next_id = 1
        self._soal: dict[int, Soal] = {}

    def insert(self, s: Soal) -> int:
        s.id_soal = self._next_id
        self._next_id += 1
        for o in s.opsi_jawaban:
            o.id_soal = s.id_soal
        self._soal[s.id_soal] = s
        return s.id_soal

    def update(self, s: Soal) -> bool:
        if s.id_soal not in self._soal:
            return False
        self._soal[s.id_soal] = s
        return True

    def delete(self, id_soal: int) -> bool:
        return self._soal.pop(id_soal, None) is not None

    def find_by_mapel(self, id_mapel: int) -> list[Soal]:
        return [s for s in self._soal.values() if s.id_mapel == id_mapel]

    def find_by_jadwal(self, id_jadwal: int) -> list[Soal]:
        return [s for s in self._soal.values() if s.id_jadwal == id_jadwal]

    def find_by_mapel_unassigned(self, id_mapel: int) -> list[Soal]:
        return [s for s in self._soal.values() if s.id_mapel == id_mapel and s.id_jadwal is None]

    def find_by_id(self, id_soal: int) -> Soal | None:
        return self._soal.get(id_soal)


class _FakeHasilDAO:
    def __init__(self) -> None:
        self._next_id = 1
        self._hasil: dict[int, HasilUjian] = {}

    def sudah_mengerjakan(self, id_jadwal: int, id_siswa: int) -> bool:
        return any(h.id_jadwal == id_jadwal and h.id_siswa == id_siswa for h in self._hasil.values())

    def insert(self, h: HasilUjian) -> int:
        h.id_hasil = self._next_id
        self._next_id += 1
        self._hasil[h.id_hasil] = h
        return h.id_hasil

    def find_by_id(self, id_hasil: int) -> HasilUjian | None:
        return self._hasil.get(id_hasil)

    def find_by_siswa(self, id_siswa: int) -> list[HasilUjian]:
        return [h for h in self._hasil.values() if h.id_siswa == id_siswa]


class DocxImportDanMultiUjianTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.media_storage = MediaStorage(base_dir=Path(self._tmpdir.name))
        self.user_repo = _FakeUserRepo()
        self.siswa_dao = _FakeSiswaDAO(self.user_repo)
        self.guru_dao = _FakeGuruDAO(self.user_repo)
        self.mapel_dao = _FakeMapelDAO()
        self.jadwal_dao = _FakeJadwalDAO()
        self.soal_dao = _FakeSoalDAO()
        self.hasil_dao = _FakeHasilDAO()

        self.soal_service = SoalService(
            soal_dao=self.soal_dao,
            mapel_dao=self.mapel_dao,
            media_storage=self.media_storage,
            jadwal_dao=self.jadwal_dao,
        )
        self.jadwal_service = JadwalService(
            jadwal_dao=self.jadwal_dao,
            mapel_dao=self.mapel_dao,
        )
        self.master_service = MasterDataService(
            siswa_dao=self.siswa_dao,
            guru_dao=self.guru_dao,
            mapel_dao=self.mapel_dao,
        )
        self.ujian_service = UjianService(
            jadwal_dao=self.jadwal_dao,
            mapel_dao=self.mapel_dao,
            soal_dao=self.soal_dao,
            hasil_dao=self.hasil_dao,
            siswa_dao=self.siswa_dao,
        )
        self.import_service = DocxImportService(media_storage=self.media_storage)

        self.app = create_app(
            user_dao=self.user_repo,
            ujian_service=self.ujian_service,
            soal_service=self.soal_service,
            jadwal_service=self.jadwal_service,
            master_data_service=self.master_service,
            media_storage=self.media_storage,
            docx_import_service=self.import_service,
            secret_key="test-docx-multi",
        )
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _login(self, username: str, role: str) -> None:
        if role == "Siswa":
            self.client.post("/login/siswa", data={"username": username, "password": "pass123"})
        else:
            self.client.post(
                "/login/staf",
                data={"username": username, "password": "pass123", "selected_role": role.lower()},
            )

    def test_docx_io_round_trip_teks_dan_gambar(self) -> None:
        img_soal = _make_png_bytes((220, 38, 38))
        img_opsi = _make_png_bytes((16, 185, 129))
        docx_bytes = build_docx_document(
            title="Uji Gambar",
            intro_lines=["Baris petunjuk"],
            tables=[
                [
                    ["Field", "Isi"],
                    ["Jenis", "PG"],
                    ["Pertanyaan", "Perhatikan gambar berikut"],
                    ["Opsi A", ""],
                    ["Opsi B", "Pilihan Teks"],
                    ["Kunci", "A"],
                ]
            ],
            cell_images={
                (0, 2, 1): [("soal.png", img_soal)],
                (0, 3, 1): [("opsi_a.png", img_opsi)],
            },
        )
        tables = read_docx_tables(docx_bytes)
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0].rows[2][1].text, "Perhatikan gambar berikut")
        self.assertEqual(len(tables[0].rows[2][1].images), 1)
        self.assertEqual(tables[0].rows[2][1].images[0].data, img_soal)
        self.assertEqual(len(tables[0].rows[3][1].images), 1)
        self.assertEqual(tables[0].rows[3][1].images[0].data, img_opsi)

    def test_multi_ujian_dalam_satu_mapel_terisolasi_dan_pgk_minimal_dua_kunci(self) -> None:
        guru_pbo = self.user_repo.find_by_id(2)
        assert isinstance(guru_pbo, Guru)

        # PGK dengan 1 kunci harus ditolak
        with self.assertRaises(ValidationError):
            self.soal_service.tambah_soal(
                id_mapel=1,
                id_jadwal=1,
                jenis_soal="PG_KOMPLEKS",
                pertanyaan="PGK tidak valid",
                bobot=50.0,
                opsi_list=[
                    OpsiJawaban(label_opsi="A", teks_opsi="Satu", is_kunci=True),
                    OpsiJawaban(label_opsi="B", teks_opsi="Dua", is_kunci=False),
                ],
                guru=guru_pbo,
            )

        # Soal khusus Jadwal 1 (UTS PBO) dan Soal khusus Jadwal 2 (UAS PBO) + 1 soal umum
        s1 = self.soal_service.tambah_soal(
            id_mapel=1,
            id_jadwal=1,
            jenis_soal="PG",
            pertanyaan="Soal khusus UTS PBO",
            bobot=100.0,
            opsi_list=[
                OpsiJawaban(label_opsi="A", teks_opsi="Salah", is_kunci=False),
                OpsiJawaban(label_opsi="B", teks_opsi="Benar UTS", is_kunci=True),
            ],
            guru=guru_pbo,
        )
        s2 = self.soal_service.tambah_soal(
            id_mapel=1,
            id_jadwal=2,
            jenis_soal="PG",
            pertanyaan="Soal khusus UAS PBO",
            bobot=100.0,
            opsi_list=[
                OpsiJawaban(label_opsi="A", teks_opsi="Benar UAS", is_kunci=True),
                OpsiJawaban(label_opsi="B", teks_opsi="Salah", is_kunci=False),
            ],
            guru=guru_pbo,
        )
        self.soal_service.tambah_soal(
            id_mapel=1,
            id_jadwal=None,
            jenis_soal="PG",
            pertanyaan="Soal umum cadangan",
            bobot=100.0,
            opsi_list=[
                OpsiJawaban(label_opsi="A", teks_opsi="Benar Umum", is_kunci=True),
                OpsiJawaban(label_opsi="B", teks_opsi="Salah", is_kunci=False),
            ],
            guru=guru_pbo,
        )

        # Siswa mulai Ujian 1 hanya mendapat s1, Ujian 2 hanya mendapat s2
        sesi_1 = self.ujian_service.mulai_ujian(id_jadwal=1, id_siswa=4, token_input="PBO111")
        sesi_2 = self.ujian_service.mulai_ujian(id_jadwal=2, id_siswa=4, token_input="PBO222")
        self.assertEqual([s.id_soal for s in sesi_1["daftar_soal"]], [s1.id_soal])
        self.assertEqual([s.id_soal for s in sesi_2["daftar_soal"]], [s2.id_soal])

        # Guru membuat Ujian ke-3 langsung dari panel Guru; karena belum punya soal khusus, jatuh ke soal umum
        self._login("guru_pbo", "Guru")
        now = datetime.now()
        resp = self.client.post(
            "/guru/ujian/tambah",
            data={
                "nama_ujian": "Ujian Harian 3 PBO",
                "waktu_mulai": (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
                "waktu_selesai": (now + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"),
                "durasi_menit": "30",
                "token": "UH3PBO",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Ujian Harian 3 PBO", resp.get_data(as_text=True))

        sesi_3 = self.ujian_service.mulai_ujian(id_jadwal=3, id_siswa=4, token_input="UH3PBO")
        self.assertEqual([s.pertanyaan for s in sesi_3["daftar_soal"]], ["Soal umum cadangan"])

    def test_guru_import_soal_docx_preview_gambar_dan_simpan_ke_ujian(self) -> None:
        self._login("guru_pbo", "Guru")

        # 1. Unduh template soal
        tpl_resp = self.client.get("/guru/soal/template-docx")
        self.assertEqual(tpl_resp.status_code, 200)
        self.assertIn("wordprocessingml.document", tpl_resp.content_type)
        tpl_tables = read_docx_tables(tpl_resp.data)
        self.assertEqual(len(tpl_tables), 3)
        tpl_resp.close()

        # 2. Buat dokumen .docx berisi:
        #    - Soal 1 (PG): pertanyaan gambar-only + opsi A berupa gambar + opsi B teks
        #    - Soal 2 (PGK valid): 2 kunci (A, C)
        #    - Soal 3 (BENAR_SALAH): kunci B
        #    - Soal 4 (PGK invalid): hanya 1 kunci -> harus tertandai error di preview dan dilewati saat confirm
        img_q = _make_png_bytes((37, 99, 235))
        img_o = _make_png_bytes((234, 88, 12))
        docx_bytes = build_docx_document(
            title="Paket Soal Ujian 2",
            intro_lines=[],
            tables=[
                [
                    ["Field", "Isi"],
                    ["Jenis", "PG"],
                    ["Bobot", "30"],
                    ["Pertanyaan", ""],
                    ["Opsi A", ""],
                    ["Opsi B", "Gambar bukan persegi"],
                    ["Kunci", "A"],
                    ["Pembahasan", "Gambar A benar."],
                ],
                [
                    ["Field", "Isi"],
                    ["Jenis", "PGK"],
                    ["Bobot", "40"],
                    ["Pertanyaan", "Pilih dua pilar PBO!"],
                    ["Opsi A", "Inheritance"],
                    ["Opsi B", "Normalisasi"],
                    ["Opsi C", "Polymorphism"],
                    ["Kunci", "A, C"],
                ],
                [
                    ["Field", "Isi"],
                    ["Jenis", "BS"],
                    ["Bobot", "30"],
                    ["Pertanyaan", "Python mendukung multiple inheritance."],
                    ["Opsi A", "Benar"],
                    ["Opsi B", "Salah"],
                    ["Kunci", "A"],
                ],
                [
                    ["Field", "Isi"],
                    ["Jenis", "PGK"],
                    ["Bobot", "10"],
                    ["Pertanyaan", "Soal PGK invalid 1 kunci"],
                    ["Opsi A", "Pilihan 1"],
                    ["Opsi B", "Pilihan 2"],
                    ["Kunci", "A"],
                ],
            ],
            cell_images={
                (0, 3, 1): [("gambar_soal.png", img_q)],
                (0, 4, 1): [("gambar_opsi_a.png", img_o)],
            },
        )

        # 3. Upload untuk preview ke Jadwal 2 (UAS PBO)
        upload_resp = self.client.post(
            "/guru/soal/import",
            data={
                "id_jadwal": "2",
                "file_docx": (io.BytesIO(docx_bytes), "soal_uas.docx"),
            },
            content_type="multipart/form-data",
            follow_redirects=False,
        )
        self.assertEqual(upload_resp.status_code, 302)
        preview_url = upload_resp.headers["Location"]
        m = re.search(r"/guru/soal/import/preview/([0-9a-f]{32})", preview_url)
        self.assertIsNotNone(m)
        assert m is not None
        token = m.group(1)

        # Pastikan database BELUM berubah sebelum konfirmasi simpan
        self.assertEqual(len(self.soal_dao.find_by_mapel(1)), 0)

        # Buka halaman preview & verifikasi gambar staging dapat diakses
        prev_resp = self.client.get(preview_url)
        self.assertEqual(prev_resp.status_code, 200)
        prev_html = prev_resp.get_data(as_text=True)
        self.assertIn("UAS PBO", prev_html)
        self.assertIn("3 Soal", prev_html)
        self.assertIn("1 Soal", prev_html)
        self.assertIn("wajib memiliki minimal 2 kunci jawaban", prev_html)
        self.assertIn('id="scroll-to-top-btn"', prev_html)
        self.assertIn("Kembali ke Atas", prev_html)

        img_match = re.search(
            rf"/guru/soal/import/preview/{token}/media/([a-zA-Z0-9_.-]+)",
            prev_html,
        )
        self.assertIsNotNone(img_match)
        assert img_match is not None
        media_resp = self.client.get(
            f"/guru/soal/import/preview/{token}/media/{img_match.group(1)}"
        )
        self.assertEqual(media_resp.status_code, 200)
        media_resp.close()

        # Guru lain (guru_bd) tidak boleh mengakses preview milik guru_pbo
        self._login("guru_bd", "Guru")
        self.assertEqual(self.client.get(preview_url).status_code, 403)

        # Kembali login guru_pbo lalu konfirmasi simpan
        self._login("guru_pbo", "Guru")
        confirm_resp = self.client.post(
            f"/guru/soal/import/confirm/{token}",
            follow_redirects=True,
        )
        self.assertEqual(confirm_resp.status_code, 200)
        confirm_html = confirm_resp.get_data(as_text=True)
        self.assertIn("3 butir soal berhasil diimpor", confirm_html)

        soal_uas = self.soal_dao.find_by_jadwal(2)
        self.assertEqual(len(soal_uas), 3)
        self.assertTrue(soal_uas[0].gambar_soal and soal_uas[0].gambar_soal.startswith("uploads/soal/"))
        self.assertTrue(
            soal_uas[0].opsi_jawaban[0].gambar_opsi
            and soal_uas[0].opsi_jawaban[0].gambar_opsi.startswith("uploads/opsi/")
        )

        # Staging directory harus sudah dibersihkan
        staging_dir = self.media_storage.upload_root / "_import_staging" / token
        self.assertFalse(staging_dir.exists())

    def test_guru_import_cancel_membersihkan_staging(self) -> None:
        self._login("guru_pbo", "Guru")
        docx_bytes = self.import_service.generate_template_soal()
        upload_resp = self.client.post(
            "/guru/soal/import",
            data={"id_jadwal": "1", "file_docx": (io.BytesIO(docx_bytes), "batal.docx")},
            content_type="multipart/form-data",
            follow_redirects=False,
        )
        token = upload_resp.headers["Location"].rsplit("/", 1)[-1]
        staging_dir = self.media_storage.upload_root / "_import_staging" / token
        self.assertTrue(staging_dir.is_dir())

        cancel_resp = self.client.post(
            f"/guru/soal/import/cancel/{token}",
            follow_redirects=True,
        )
        self.assertEqual(cancel_resp.status_code, 200)
        self.assertIn("dibatalkan", cancel_resp.get_data(as_text=True))
        self.assertFalse(staging_dir.exists())
        self.assertEqual(len(self.soal_dao.find_by_mapel(1)), 0)

    def test_admin_import_siswa_dan_guru_docx_dengan_preview(self) -> None:
        self._login("admin", "Admin")

        # 1. Unduh template siswa & guru
        tpl_s = self.client.get("/admin/siswa/template-docx")
        self.assertEqual(tpl_s.status_code, 200)
        tpl_s.close()

        tpl_g = self.client.get("/admin/guru/template-docx")
        self.assertEqual(tpl_g.status_code, 200)
        tpl_g.close()

        # 2. Upload siswa (.docx): 2 valid + 1 duplikat NIS (2026001)
        siswa_docx = build_docx_document(
            title="Data Siswa Baru",
            intro_lines=[],
            tables=[
                [
                    ["No", "Nama Lengkap", "NIS", "Kelas", "Username", "Password", "Status"],
                    ["1", "Bima Sakti", "2026101", "5A", "", "siswa123", "Aktif"],
                    ["2", "Citra Kirana", "2026102", "5B", "citra5b", "siswa456", "Nonaktif"],
                    ["3", "Duplikat NIS", "2026001", "5A", "dup1", "siswa789", "Aktif"],
                ]
            ],
        )
        up_s = self.client.post(
            "/admin/siswa/import",
            data={"file_docx": (io.BytesIO(siswa_docx), "siswa.docx")},
            content_type="multipart/form-data",
            follow_redirects=False,
        )
        self.assertEqual(up_s.status_code, 302)
        prev_s_url = up_s.headers["Location"]
        token_s = prev_s_url.rsplit("/", 1)[-1]

        # DB siswa belum berubah sebelum confirm
        self.assertEqual(len(self.siswa_dao.find_all()), 1)

        prev_s = self.client.get(prev_s_url)
        self.assertEqual(prev_s.status_code, 200)
        prev_s_html = prev_s.get_data(as_text=True)
        self.assertIn("Bima Sakti", prev_s_html)
        self.assertIn("2026001", prev_s_html)
        self.assertIn("sudah terdaftar di database", prev_s_html)
        self.assertIn('id="scroll-to-top-btn"', prev_s_html)
        self.assertIn("Kembali ke Atas", prev_s_html)

        conf_s = self.client.post(f"/admin/siswa/import/confirm/{token_s}", follow_redirects=True)
        self.assertEqual(conf_s.status_code, 200)
        self.assertIn("2 akun siswa berhasil diimpor", conf_s.get_data(as_text=True))
        self.assertEqual(len(self.siswa_dao.find_all()), 3)

        # 3. Upload guru (.docx): 1 valid (kode mapel BD-11) + 1 kode mapel tidak dikenal
        guru_docx = build_docx_document(
            title="Data Guru Baru",
            intro_lines=[],
            tables=[
                [
                    ["No", "Nama Lengkap", "NIP", "Kode Mapel", "Username", "Password", "Status"],
                    ["1", "Rina Kartika, S.Pd", "199001012015012001", "BD-11", "guru_rina", "guru123", "Aktif"],
                    ["2", "Guru Mapel Salah", "199101012015012002", "TIDAK-ADA", "", "guru123", "Aktif"],
                ]
            ],
        )
        up_g = self.client.post(
            "/admin/guru/import",
            data={"file_docx": (io.BytesIO(guru_docx), "guru.docx")},
            content_type="multipart/form-data",
            follow_redirects=False,
        )
        self.assertEqual(up_g.status_code, 302)
        prev_g_url = up_g.headers["Location"]
        token_g = prev_g_url.rsplit("/", 1)[-1]

        # DB guru masih 2 sebelum confirm
        self.assertEqual(len(self.guru_dao.find_all()), 2)

        prev_g = self.client.get(prev_g_url)
        self.assertEqual(prev_g.status_code, 200)
        prev_g_html = prev_g.get_data(as_text=True)
        self.assertIn("BD-11 — Basis Data", prev_g_html)
        self.assertIn("tidak ditemukan di Data Master", prev_g_html)

        conf_g = self.client.post(f"/admin/guru/import/confirm/{token_g}", follow_redirects=True)
        self.assertEqual(conf_g.status_code, 200)
        self.assertIn("1 akun guru berhasil diimpor", conf_g.get_data(as_text=True))
        self.assertEqual(len(self.guru_dao.find_all()), 3)

    def test_rbac_blokir_siswa_dan_cross_role_pada_rute_import(self) -> None:
        self._login("2026001", "Siswa")
        self.assertEqual(self.client.get("/guru/soal/import").status_code, 403)
        self.assertEqual(self.client.get("/guru/soal/template-docx").status_code, 403)
        self.assertEqual(self.client.get("/admin/siswa/template-docx").status_code, 403)
        self.assertEqual(self.client.get("/admin/guru/template-docx").status_code, 403)

        self._login("guru_pbo", "Guru")
        self.assertEqual(self.client.get("/admin/siswa/template-docx").status_code, 403)
        self.assertEqual(self.client.get("/admin/guru/template-docx").status_code, 403)


if __name__ == "__main__":
    unittest.main()
