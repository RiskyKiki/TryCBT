from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from model.admin import Admin
from model.guru import Guru
from model.mata_pelajaran import MataPelajaran
from model.siswa import Siswa
from model.user import User
from report.laporan_generator import LaporanGenerator
from report.laporan_nilai_pdf import LaporanNilaiPDF
from util.database_connection import DatabaseConnection


class TestPboPilarDanKoneksi(unittest.TestCase):
    def test_polimorfisme_get_identitas_hierarki_user(self) -> None:
        daftar_user: list[User] = [
            Siswa(id_user=1, username="s1", nama="Andi", nis="2026001", kelas="5A"),
            Guru(id_user=2, username="g1", nama="Pak Budi", nip="198001", id_mapel=3),
            Admin(id_user=3, username="a1", nama="Bu Citra", level_akses="superadmin"),
            User(id_user=4, username="u1", nama="Umum", role="Tamu"),
        ]

        hasil = [u.get_identitas() for u in daftar_user]
        self.assertEqual(hasil[0], "Siswa: Andi | NIS: 2026001 | Kelas: 5A")
        self.assertEqual(hasil[1], "Guru: Pak Budi | NIP: 198001 | ID Mapel: 3")
        self.assertEqual(hasil[2], "Admin: Bu Citra | Akses: superadmin")
        self.assertEqual(hasil[3], "Umum (Tamu)")

    def test_enkapsulasi_property_kkm_mata_pelajaran(self) -> None:
        m_default = MataPelajaran(kode_mapel="PBO-11", nama_mapel="PBO")
        self.assertEqual(m_default.kkm, 75.0)
        self.assertEqual(m_default._kkm, 75.0)

        m_pos = MataPelajaran(1, "MTK-5", "Matematika", 80.0)
        self.assertEqual(m_pos.kkm, 80.0)
        self.assertEqual(m_pos.get_kkm(), 80.0)

        m_pos.kkm = 82.5
        self.assertEqual(m_pos.kkm, 82.5)
        self.assertEqual(m_pos._kkm, 82.5)

        m_pos.update_kkm(78.0)
        self.assertEqual(m_pos.kkm, 78.0)

        with self.assertRaises(ValueError):
            m_pos.kkm = -1.0

        with self.assertRaises(ValueError):
            m_pos.kkm = 101.0

        with self.assertRaises(ValueError):
            MataPelajaran(id_mapel=2, kode_mapel="BD-11", nama_mapel="Basis Data", kkm=150.0)

    def test_abstraksi_laporan_generator(self) -> None:
        with self.assertRaises(TypeError):
            LaporanGenerator()  # type: ignore[abstract]

        pdf_gen = LaporanNilaiPDF()
        self.assertEqual(pdf_gen.format_laporan, "PDF")

    def test_database_connection_env_fallback(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with patch("util.database_connection.mysql.connector.connect") as mock_connect:
                DatabaseConnection.get_connection()
                mock_connect.assert_called_once_with(
                    host=DatabaseConnection.HOST,
                    port=DatabaseConnection.PORT,
                    user=DatabaseConnection.USER,
                    password=DatabaseConnection.PASSWORD,
                    database=DatabaseConnection.DATABASE,
                )

        env_override = {
            "TRYCBT_DB_HOST": "127.0.0.2",
            "TRYCBT_DB_PORT": "3307",
            "TRYCBT_DB_USER": "cbt_user",
            "TRYCBT_DB_PASSWORD": "secret",
            "TRYCBT_DB_NAME": "db_trycbt_test",
        }
        with patch.dict(os.environ, env_override, clear=False):
            with patch("util.database_connection.mysql.connector.connect") as mock_connect:
                DatabaseConnection.get_connection()
                mock_connect.assert_called_once_with(
                    host="127.0.0.2",
                    port=3307,
                    user="cbt_user",
                    password="secret",
                    database="db_trycbt_test",
                )


if __name__ == "__main__":
    unittest.main()
