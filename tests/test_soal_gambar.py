from __future__ import annotations

import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image

from dao.soal_dao import SoalDAO
from model.guru import Guru
from model.hasil_ujian import HasilUjian
from model.jadwal_ujian import JadwalUjian
from model.jawaban_siswa import JawabanSiswa
from model.mata_pelajaran import MataPelajaran
from model.opsi_jawaban import OpsiJawaban
from model.siswa import Siswa
from model.soal import Soal
from service.exceptions import AuthorizationError, ValidationError
from service.soal_service import SoalService
from service.ujian_service import UjianService
from util.media_storage import MediaStorage


def _make_png_bytes(color: tuple[int, int, int] = (37, 99, 235)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (24, 24), color=color)
    img.save(buf, format="PNG")
    return buf.getvalue()


class _FakeCursor:
    def __init__(self, rows: list[dict] | None = None, lastrowid: int = 1, rowcount: int = 1):
        self.executed: list[tuple[str, object]] = []
        self.executemany_calls: list[tuple[str, list]] = []
        self._rows = rows or []
        self.lastrowid = lastrowid
        self.rowcount = rowcount

    def execute(self, sql: str, params=None):
        self.executed.append((sql, params))

    def executemany(self, sql: str, params_list: list):
        self.executemany_calls.append((sql, params_list))

    def fetchall(self):
        return self._rows


class _FakeSoalDAO(SoalDAO):
    def __init__(self, fake_cursor: _FakeCursor):
        self._fake_cursor = fake_cursor

    @contextmanager
    def _get_cursor(self, dictionary: bool = True, commit: bool = False):
        yield self._fake_cursor


class _InMemorySoalRepo:
    def __init__(self):
        self.store: dict[int, Soal] = {}
        self.next_id = 1

    def insert(self, s: Soal) -> int:
        s.id_soal = self.next_id
        self.next_id += 1
        for o in s.opsi_jawaban:
            o.id_soal = s.id_soal
        self.store[s.id_soal] = s
        return s.id_soal

    def update(self, s: Soal) -> bool:
        if s.id_soal not in self.store:
            return False
        self.store[s.id_soal] = s
        return True

    def delete(self, id_soal: int) -> bool:
        return self.store.pop(id_soal, None) is not None

    def find_by_id(self, id_soal: int):
        return self.store.get(id_soal)

    def find_by_mapel(self, id_mapel: int):
        return [s for s in self.store.values() if s.id_mapel == id_mapel]


class _FakeMapelDAO:
    def __init__(self):
        self.mapel = MataPelajaran(id_mapel=1, kode_mapel="MTK-5", nama_mapel="Matematika", kkm=75.0)

    def find_by_id(self, id_mapel: int):
        return self.mapel if id_mapel == 1 else None


class TestMediaStorageAndSoalImages(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.storage = MediaStorage(base_dir=self.tmp.name, max_bytes=1024 * 1024)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_upload_dari_bytes_stream_dan_path_serta_hapus(self) -> None:
        png = _make_png_bytes()

        # 1. Upload via bytes
        rel_soal = self.storage.simpan_gambar(png, kategori="soal", filename="denah.png")
        self.assertTrue(rel_soal.startswith("uploads/soal/"))
        self.assertTrue(self.storage.resolve_path(rel_soal).is_file())

        # 2. Upload via stream
        stream = io.BytesIO(png)
        rel_opsi = self.storage.simpan_gambar(stream, kategori="opsi", filename="opsi_a.png")
        self.assertTrue(rel_opsi.startswith("uploads/opsi/"))
        self.assertTrue(self.storage.resolve_path(rel_opsi).is_file())

        # 3. Upload via file path lokal
        src_file = Path(self.tmp.name) / "sumber.png"
        src_file.write_bytes(png)
        rel_path = self.storage.simpan_gambar(src_file, kategori="soal")
        self.assertTrue(self.storage.resolve_path(rel_path).is_file())

        # 4. Hapus file terkelola
        self.assertTrue(self.storage.hapus_gambar(rel_soal))
        self.assertFalse(self.storage.resolve_path(rel_soal).exists())
        self.assertFalse(self.storage.hapus_gambar(rel_soal))

    def test_tolak_file_rusak_ekstensi_salah_ukuran_besar_dan_traversal(self) -> None:
        with self.assertRaises(ValueError):
            self.storage.simpan_gambar(b"bukan gambar", kategori="soal", filename="evil.png")

        with self.assertRaises(ValueError):
            self.storage.simpan_gambar(_make_png_bytes(), kategori="soal", filename="script.exe")

        small_storage = MediaStorage(base_dir=self.tmp.name, max_bytes=10)
        with self.assertRaises(ValueError):
            small_storage.simpan_gambar(_make_png_bytes(), kategori="soal", filename="big.png")

        with self.assertRaises(ValueError):
            self.storage.resolve_path("../../etc/passwd")

        self.assertFalse(self.storage.hapus_gambar("../outside.png"))

    def test_model_dan_soal_dao_sertakan_gambar(self) -> None:
        cursor = _FakeCursor(lastrowid=10)
        dao = _FakeSoalDAO(cursor)

        soal = Soal(
            id_mapel=1,
            jenis_soal="PG",
            pertanyaan="Perhatikan gambar berikut!",
            gambar_soal="uploads/soal/denah.png",
            bobot=20.0,
            opsi_jawaban=[
                OpsiJawaban(label_opsi="A", teks_opsi="", gambar_opsi="uploads/opsi/a.png", is_kunci=True),
                OpsiJawaban(label_opsi="B", teks_opsi="Pilihan B", is_kunci=False),
            ],
        )
        self.assertTrue(soal.has_gambar())
        self.assertTrue(soal.opsi_jawaban[0].has_gambar())
        self.assertFalse(soal.opsi_jawaban[1].has_gambar())
        self.assertTrue(soal.cek_jawaban("A"))
        self.assertEqual(soal.hitung_bobot_perolehan("A"), 20.0)

        new_id = dao.insert(soal)
        self.assertEqual(new_id, 10)
        insert_sql, insert_params = cursor.executed[0]
        self.assertIn("gambar_soal", insert_sql)
        self.assertIn("uploads/soal/denah.png", insert_params)

        opsi_sql, opsi_params = cursor.executemany_calls[0]
        self.assertIn("gambar_opsi", opsi_sql)
        self.assertEqual(opsi_params[0][3], "uploads/opsi/a.png")
        self.assertIsNone(opsi_params[1][3])

        # Row hydration test
        rows = [
            {
                "id_soal": 10,
                "id_mapel": 1,
                "jenis_soal": "PG",
                "pertanyaan": "Perhatikan gambar berikut!",
                "gambar_soal": "uploads/soal/denah.png",
                "bobot": 20.0,
                "pembahasan": None,
                "id_opsi": 101,
                "label_opsi": "A",
                "teks_opsi": "",
                "gambar_opsi": "uploads/opsi/a.png",
                "is_kunci": 1,
            }
        ]
        loaded = SoalDAO._rows_to_soal_list(rows)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].gambar_soal, "uploads/soal/denah.png")
        self.assertEqual(loaded[0].opsi_jawaban[0].gambar_opsi, "uploads/opsi/a.png")

    def test_soal_service_crud_upload_dan_cleanup_gambar(self) -> None:
        repo = _InMemorySoalRepo()
        service = SoalService(
            soal_dao=repo,
            mapel_dao=_FakeMapelDAO(),
            media_storage=self.storage,
        )
        guru_mtk = Guru(id_user=2, username="guru_mtk", nama="Pak Budi", nip="123", id_mapel=1)
        guru_lain = Guru(id_user=3, username="guru_ips", nama="Bu Ani", nip="456", id_mapel=2)

        with self.assertRaises(AuthorizationError):
            service.upload_gambar_soal(_make_png_bytes(), filename="a.png", guru=guru_lain, id_mapel=1)

        with self.assertRaises(ValidationError):
            service.upload_gambar_soal(b"not an image", filename="bad.png", guru=guru_mtk, id_mapel=1)

        # Upload gambar opsi & tambah soal dengan file_gambar_soal (pertanyaan kosong diizinkan jika ada gambar)
        path_opsi_a = service.upload_gambar_opsi(_make_png_bytes((16, 185, 129)), filename="opsi_a.png", guru=guru_mtk, id_mapel=1)
        soal = service.tambah_soal(
            id_mapel=1,
            jenis_soal="PG",
            pertanyaan="",
            bobot=25.0,
            opsi_list=[
                OpsiJawaban(label_opsi="A", teks_opsi="", gambar_opsi=path_opsi_a, is_kunci=True),
                OpsiJawaban(label_opsi="B", teks_opsi="Opsi Teks", is_kunci=False),
            ],
            guru=guru_mtk,
            file_gambar_soal=_make_png_bytes((37, 99, 235)),
            nama_file_gambar="soal1.png",
        )
        self.assertIsNotNone(soal.gambar_soal)
        path_gambar_awal = soal.gambar_soal
        self.assertTrue(self.storage.resolve_path(path_gambar_awal).is_file())

        # Validasi: jika teks pertanyaan DAN gambar kosong harus gagal
        with self.assertRaises(ValidationError):
            service.tambah_soal(
                id_mapel=1,
                jenis_soal="PG",
                pertanyaan="   ",
                bobot=10.0,
                opsi_list=[
                    OpsiJawaban(label_opsi="A", teks_opsi="Satu", is_kunci=True),
                    OpsiJawaban(label_opsi="B", teks_opsi="Dua", is_kunci=False),
                ],
                guru=guru_mtk,
            )

        # Validasi: opsi tanpa teks dan tanpa gambar harus gagal
        with self.assertRaises(ValidationError):
            service.tambah_soal(
                id_mapel=1,
                jenis_soal="PG",
                pertanyaan="Pilih gambar",
                bobot=10.0,
                opsi_list=[
                    OpsiJawaban(label_opsi="A", teks_opsi=" ", gambar_opsi=None, is_kunci=True),
                    OpsiJawaban(label_opsi="B", teks_opsi="Dua", is_kunci=False),
                ],
                guru=guru_mtk,
            )

        # Ubah soal dengan gambar baru -> gambar lama terhapus otomatis
        soal_updated = service.ubah_soal(
            id_soal=soal.id_soal,
            id_mapel=1,
            jenis_soal="PG",
            pertanyaan="Perhatikan gambar terbaru!",
            bobot=25.0,
            opsi_list=soal.opsi_jawaban,
            guru=guru_mtk,
            file_gambar_soal=_make_png_bytes((245, 158, 11)),
            nama_file_gambar="soal_baru.png",
        )
        self.assertNotEqual(soal_updated.gambar_soal, path_gambar_awal)
        self.assertFalse(self.storage.resolve_path(path_gambar_awal).exists())
        self.assertTrue(self.storage.resolve_path(soal_updated.gambar_soal).is_file())

        # Hapus soal -> gambar soal & gambar opsi ikut terhapus
        path_gambar_kedua = soal_updated.gambar_soal
        service.hapus_soal(soal_updated.id_soal, guru=guru_mtk)
        self.assertFalse(self.storage.resolve_path(path_gambar_kedua).exists())
        self.assertFalse(self.storage.resolve_path(path_opsi_a).exists())

    def test_ujian_service_detail_hasil_menyertakan_gambar_soal(self) -> None:
        repo = _InMemorySoalRepo()
        s = Soal(
            id_mapel=1,
            jenis_soal="PG",
            pertanyaan="Lihat denah berikut.",
            gambar_soal="uploads/soal/denah.png",
            bobot=100.0,
            opsi_jawaban=[
                OpsiJawaban(label_opsi="A", teks_opsi="15 m2", is_kunci=True),
                OpsiJawaban(label_opsi="B", teks_opsi="12 m2", is_kunci=False),
            ],
        )
        repo.insert(s)

        now = datetime.now()
        jadwal = JadwalUjian(
            id_jadwal=1,
            id_mapel=1,
            nama_ujian="Tryout 1",
            waktu_mulai=now - timedelta(hours=1),
            waktu_selesai=now + timedelta(hours=1),
            durasi_menit=60,
            token="TOK123",
        )
        hasil = HasilUjian(
            id_hasil=9,
            id_jadwal=1,
            id_siswa=4,
            nilai_akhir=100.0,
            total_benar=1,
            total_salah=0,
            status_kelulusan="LULUS",
            daftar_jawaban=[
                JawabanSiswa(id_soal=s.id_soal, jawaban_siswa="A", is_benar=True, skor_diperoleh=100.0)
            ],
        )

        class _Stub:
            def __init__(self, val):
                self.val = val
            def find_by_id(self, _):
                return self.val
            def find_by_siswa(self, _):
                return [self.val]

        ujian_svc = UjianService(
            jadwal_dao=_Stub(jadwal),
            mapel_dao=_FakeMapelDAO(),
            soal_dao=repo,
            hasil_dao=_Stub(hasil),
            siswa_dao=_Stub(Siswa(id_user=4, nis="2026001", kelas="5A")),
        )
        detail = ujian_svc.lihat_detail_hasil(id_hasil=9, id_siswa_pemilik=4)
        self.assertEqual(detail["rincian_jawaban"][0]["gambar_soal"], "uploads/soal/denah.png")

    def test_drawio_xml_valid(self) -> None:
        for path in Path("draw.io").glob("*.drawio"):
            ET.parse(path)


if __name__ == "__main__":
    unittest.main()
