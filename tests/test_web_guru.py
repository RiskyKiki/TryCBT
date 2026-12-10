from __future__ import annotations

import io
import re
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import bcrypt
from PIL import Image
from pypdf import PdfReader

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


def _make_png_bytes(color: tuple[int, int, int] = (37, 99, 235)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (24, 24), color=color).save(buf, format="PNG")
    return buf.getvalue()


class _FakeUserMasterDAO:
    def __init__(self) -> None:
        pw_guru = _hash_pw("guru123")
        pw_siswa = _hash_pw("siswa123")
        self._users: dict[int, User] = {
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
            3: Guru(
                id_user=3,
                username="guru_bd",
                password_hash=pw_guru,
                nama="Siti Aminah, M.Kom",
                role="Guru",
                is_active=True,
                nip="198803152012022002",
                id_mapel=2,
            ),
            4: Siswa(
                id_user=4,
                username="2026001",
                password_hash=pw_siswa,
                nama="Andi Pratama",
                role="Siswa",
                is_active=True,
                nis="2026001",
                kelas="XI RPL 1",
            ),
        }

    def login(self, username: str, plain_password: str) -> User | None:
        for u in self._users.values():
            if u.username == username.strip() and u.login(plain_password):
                return u
        return None

    def find_by_id(self, id_user: int) -> User | None:
        return self._users.get(id_user)

    def find_all(self) -> list[Siswa]:
        return [u for u in self._users.values() if isinstance(u, Siswa)]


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
        self._jadwal = {
            1: JadwalUjian(1, 1, "UTS PBO", now - timedelta(hours=1), now + timedelta(hours=2), 60, "PBO123"),
            2: JadwalUjian(2, 2, "UTS Basis Data", now - timedelta(hours=1), now + timedelta(hours=2), 60, "BD2026"),
        }

    def find_all(self) -> list[JadwalUjian]:
        return list(self._jadwal.values())

    def find_active(self) -> list[JadwalUjian]:
        return [j for j in self._jadwal.values() if j.is_aktif()]

    def find_by_id(self, id_jadwal: int) -> JadwalUjian | None:
        return self._jadwal.get(id_jadwal)


class _FakeSoalDAO:
    def __init__(self) -> None:
        self._next_id = 3
        self._soal: dict[int, Soal] = {
            1: Soal(
                id_soal=1,
                id_mapel=1,
                jenis_soal="PG",
                pertanyaan="Apa itu Encapsulation?",
                bobot=50.0,
                pembahasan="Pembungkusan data dan method.",
                opsi_jawaban=[
                    OpsiJawaban(1, 1, "A", "Pewarisan", False),
                    OpsiJawaban(2, 1, "B", "Pembungkusan", True),
                    OpsiJawaban(3, 1, "C", "Polimorfisme", False),
                    OpsiJawaban(4, 1, "D", "Abstraksi", False),
                ],
            ),
            2: Soal(
                id_soal=2,
                id_mapel=2,
                jenis_soal="PG",
                pertanyaan="Perintah SQL membaca data adalah?",
                bobot=100.0,
                opsi_jawaban=[
                    OpsiJawaban(5, 2, "A", "SELECT", True),
                    OpsiJawaban(6, 2, "B", "DELETE", False),
                ],
            ),
        }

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

    def find_by_id(self, id_soal: int) -> Soal | None:
        return self._soal.get(id_soal)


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
                daftar_jawaban=[JawabanSiswa(1, 1, 1, "B", True, 50.0)],
            ),
            HasilUjian(
                id_hasil=2,
                id_jadwal=2,
                id_siswa=4,
                nilai_akhir=40.0,
                total_benar=0,
                total_salah=1,
                status_kelulusan="TIDAK LULUS",
                status_ujian="SELESAI",
                daftar_jawaban=[JawabanSiswa(2, 2, 2, "B", False, 0.0)],
            ),
        ]

    def find_all(self) -> list[HasilUjian]:
        return list(self._hasil)

    def find_by_jadwal(self, id_jadwal: int) -> list[HasilUjian]:
        return [h for h in self._hasil if h.id_jadwal == id_jadwal]

    def find_by_siswa(self, id_siswa: int) -> list[HasilUjian]:
        return [h for h in self._hasil if h.id_siswa == id_siswa]


class WebGuruTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.media_storage = MediaStorage(base_dir=Path(self._tmpdir.name))
        self.user_dao = _FakeUserMasterDAO()
        self.mapel_dao = _FakeMapelDAO()
        self.jadwal_dao = _FakeJadwalDAO()
        self.soal_dao = _FakeSoalDAO()
        self.hasil_dao = _FakeHasilDAO()

        self.app = create_app(
            user_dao=self.user_dao,
            ujian_service=UjianService(
                jadwal_dao=self.jadwal_dao,
                mapel_dao=self.mapel_dao,
                soal_dao=self.soal_dao,
                hasil_dao=self.hasil_dao,
                siswa_dao=self.user_dao,
            ),
            soal_service=SoalService(
                soal_dao=self.soal_dao,
                mapel_dao=self.mapel_dao,
                media_storage=self.media_storage,
            ),
            jadwal_service=JadwalService(jadwal_dao=self.jadwal_dao, mapel_dao=self.mapel_dao),
            master_data_service=MasterDataService(
                siswa_dao=self.user_dao,
                guru_dao=self.user_dao,
                mapel_dao=self.mapel_dao,
            ),
            laporan_service=LaporanService(
                hasil_dao=self.hasil_dao,
                siswa_dao=self.user_dao,
                jadwal_dao=self.jadwal_dao,
                mapel_dao=self.mapel_dao,
            ),
            media_storage=self.media_storage,
            secret_key="test-secret-guru",
        )
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _login_guru_pbo(self) -> None:
        resp = self.client.post(
            "/login/staf",
            data={"username": "guru_pbo", "password": "guru123", "selected_role": "guru"},
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)

    def test_bank_soal_dan_daftar_soal_menampilkan_mapel_guru(self) -> None:
        self._login_guru_pbo()

        bank = self.client.get("/guru/bank-soal")
        self.assertEqual(bank.status_code, 200)
        bank_html = bank.get_data(as_text=True)
        self.assertIn("Pemrograman Berorientasi Objek", bank_html)
        self.assertIn("UTS PBO", bank_html)
        self.assertIn("PBO123", bank_html)

        daftar = self.client.get("/guru/soal")
        self.assertEqual(daftar.status_code, 200)
        daftar_html = daftar.get_data(as_text=True)
        self.assertIn("Apa itu Encapsulation?", daftar_html)
        self.assertNotIn("Perintah SQL membaca data adalah?", daftar_html)

    def test_crud_soal_dengan_upload_gambar_dan_proteksi_mapel(self) -> None:
        self._login_guru_pbo()

        # Tambah soal PG_KOMPLEKS dengan gambar soal & gambar opsi
        create_resp = self.client.post(
            "/guru/soal/baru",
            data={
                "jenis_soal": "PG_KOMPLEKS",
                "pertanyaan": "Pilih dua konsep PBO!",
                "bobot": "25",
                "pembahasan": "Inheritance dan Polymorphism.",
                "opsi_teks_A": "Inheritance",
                "opsi_teks_B": "Polymorphism",
                "opsi_teks_C": "SQL Join",
                "opsi_teks_D": "Normalization",
                "kunci_opsi": ["A", "B"],
                "file_gambar_soal": (io.BytesIO(_make_png_bytes()), "soal_pbo.png"),
                "opsi_gambar_file_A": (io.BytesIO(_make_png_bytes((16, 185, 129))), "opsi_a.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(create_resp.status_code, 200)
        body = create_resp.get_data(as_text=True)
        self.assertIn("Butir soal baru berhasil ditambahkan", body)
        self.assertIn("Pilih dua konsep PBO!", body)

        soal_baru = self.soal_dao.find_by_id(3)
        self.assertIsNotNone(soal_baru)
        assert soal_baru is not None
        self.assertTrue(soal_baru.gambar_soal and soal_baru.gambar_soal.startswith("uploads/soal/"))
        self.assertTrue(soal_baru.opsi_jawaban[0].gambar_opsi.startswith("uploads/opsi/"))

        # Edit soal (ubah teks & hapus gambar soal)
        edit_resp = self.client.post(
            "/guru/soal/3/edit",
            data={
                "jenis_soal": "BENAR_SALAH",
                "pertanyaan": "PBO hanya memiliki 1 pilar.",
                "bobot": "20",
                "pembahasan": "Salah, ada 4 pilar.",
                "hapus_gambar_soal": "1",
                "opsi_teks_A": "Benar",
                "opsi_teks_B": "Salah",
                "kunci_opsi": "B",
            },
            follow_redirects=True,
        )
        self.assertEqual(edit_resp.status_code, 200)
        self.assertIn("Butir soal berhasil diperbarui", edit_resp.get_data(as_text=True))
        soal_edited = self.soal_dao.find_by_id(3)
        self.assertIsNotNone(soal_edited)
        assert soal_edited is not None
        self.assertIsNone(soal_edited.gambar_soal)
        self.assertEqual(soal_edited.jenis_soal, "BENAR_SALAH")

        # Tidak boleh edit atau hapus soal milik mapel lain (id_soal=2 milik mapel 2)
        self.assertEqual(self.client.get("/guru/soal/2/edit").status_code, 403)
        self.assertEqual(self.client.post("/guru/soal/2/hapus").status_code, 403)

        # Hapus soal sendiri (id_soal=3)
        del_resp = self.client.post("/guru/soal/3/hapus", follow_redirects=True)
        self.assertEqual(del_resp.status_code, 200)
        self.assertIn("Butir soal berhasil dihapus", del_resp.get_data(as_text=True))
        self.assertIsNone(self.soal_dao.find_by_id(3))

    def test_validasi_gagal_membersihkan_gambar_opsi_terupload(self) -> None:
        self._login_guru_pbo()
        resp = self.client.post(
            "/guru/soal/baru",
            data={
                "jenis_soal": "PG",
                "pertanyaan": "Soal tanpa kunci jawaban",
                "bobot": "10",
                "opsi_teks_A": "Opsi A",
                "opsi_teks_B": "Opsi B",
                # Sengaja tidak memilih kunci_opsi agar ValidationError terpicu
                "opsi_gambar_file_A": (io.BytesIO(_make_png_bytes()), "temp_opsi.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("wajib memiliki tepat 1 kunci jawaban", resp.get_data(as_text=True))
        opsi_files = list((Path(self._tmpdir.name) / "uploads" / "opsi").glob("*"))
        self.assertEqual(opsi_files, [])

    def test_rekap_nilai_ekspor_pdf_dan_detail_hasil(self) -> None:
        self._login_guru_pbo()

        # Rekap nilai hanya menampilkan hasil mapel PBO (Andi Pratama pada UTS PBO), bukan UTS Basis Data
        rekap = self.client.get("/guru/rekap-nilai")
        self.assertEqual(rekap.status_code, 200)
        rekap_html = rekap.get_data(as_text=True)
        self.assertIn("Andi Pratama", rekap_html)
        self.assertIn("UTS PBO", rekap_html)
        self.assertNotIn("UTS Basis Data", rekap_html)

        # Ekspor PDF menghasilkan berkas PDF valid (beserta filter nama ujian & kelas)
        pdf_resp = self.client.get("/guru/rekap-nilai/pdf?id_jadwal=1&kelas=XI+RPL+1")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp.mimetype, "application/pdf")
        self.assertTrue(pdf_resp.data.startswith(b"%PDF-"))
        cd_header = pdf_resp.headers.get("Content-Disposition", "")
        self.assertIn("UTS_PBO", cd_header)
        self.assertIn("kelas_XI_RPL_1", cd_header)
        pdf_text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf_resp.data)).pages)
        self.assertIn("UTS PBO", pdf_text)
        self.assertIn("Kelas XI RPL 1", pdf_text)
        pdf_resp.close()

        pdf_empty_kelas = self.client.get("/guru/rekap-nilai/pdf?id_jadwal=1&kelas=XII+RPL+9")
        self.assertEqual(pdf_empty_kelas.status_code, 200)
        self.assertTrue(pdf_empty_kelas.data.startswith(b"%PDF-"))
        pdf_empty_kelas.close()

        # Detail hasil mapel sendiri diizinkan, menampilkan kunci & pembahasan; mapel lain ditolak 403
        ok_detail = self.client.get("/guru/hasil/1")
        self.assertEqual(ok_detail.status_code, 200)
        detail_html = ok_detail.get_data(as_text=True)
        self.assertIn("Andi Pratama", detail_html)
        self.assertIn("Pilihan Ganda", detail_html)
        self.assertIn("Kunci:", detail_html)
        self.assertIn("Pembungkusan data dan method.", detail_html)
        self.assertEqual(self.client.get("/guru/hasil/2").status_code, 403)
        self.assertEqual(self.client.get("/guru/rekap-nilai/pdf?id_jadwal=2").status_code, 403)

    def test_benar_salah_abaikan_opsi_selain_ab_dan_proteksi_csrf(self) -> None:
        self._login_guru_pbo()
        # Kirim field tersembunyi opsi C & kunci C pada mode BENAR_SALAH -> harus diabaikan
        resp_bs = self.client.post(
            "/guru/soal/baru",
            data={
                "jenis_soal": "BENAR_SALAH",
                "pertanyaan": "Java dan Python mendukung OOP.",
                "bobot": "10",
                "opsi_teks_A": "Benar",
                "opsi_teks_B": "Salah",
                "opsi_teks_C": "Ragu",
                "kunci_opsi": ["A", "C"],
            },
            follow_redirects=True,
        )
        self.assertEqual(resp_bs.status_code, 200)
        self.assertIn("Butir soal baru berhasil ditambahkan", resp_bs.get_data(as_text=True))
        soal_bs = self.soal_dao.find_by_id(3)
        self.assertIsNotNone(soal_bs)
        assert soal_bs is not None
        self.assertEqual([o.label_opsi for o in soal_bs.opsi_jawaban], ["A", "B"])

        # Aktifkan CSRF dan uji POST tanpa token vs dengan token
        self.app.config["CSRF_ENABLED"] = True
        no_csrf = self.client.post("/guru/soal/3/hapus")
        self.assertEqual(no_csrf.status_code, 400)

        daftar_html = self.client.get("/guru/soal").get_data(as_text=True)
        match = re.search(r'name="csrf_token"\s+value="([^"]+)"', daftar_html)
        self.assertIsNotNone(match)
        assert match is not None
        with_csrf = self.client.post(
            "/guru/soal/3/hapus",
            data={"csrf_token": match.group(1)},
            follow_redirects=True,
        )
        self.assertEqual(with_csrf.status_code, 200)
        self.assertIn("Butir soal berhasil dihapus", with_csrf.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
