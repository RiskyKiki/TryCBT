from __future__ import annotations

import argparse

from service import LaporanService
from util.database_connection import DatabaseConnection


def uji_koneksi() -> bool:
    """Memeriksa koneksi ke database MySQL menggunakan DatabaseConnection."""
    conn = DatabaseConnection.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT DATABASE() AS db, VERSION() AS versi")
            info = cursor.fetchone()
            print(f"[OK] Terkoneksi ke database '{info['db']}' (versi server: {info['versi']})")
            return True
        finally:
            cursor.close()
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Uji koneksi database dan cetak laporan PDF nilai hasil ujian berdasarkan siswa."
    )
    parser.add_argument(
        "--id-siswa",
        type=int,
        default=None,
        help="Filter laporan untuk id_siswa tertentu (opsional).",
    )
    parser.add_argument(
        "--id-jadwal",
        type=int,
        default=None,
        help="Filter laporan untuk id_jadwal tertentu (opsional).",
    )
    parser.add_argument(
        "--output",
        default="output/laporan_nilai_siswa.pdf",
        help="Path file PDF output (default: output/laporan_nilai_siswa.pdf).",
    )
    args = parser.parse_args()

    try:
        uji_koneksi()
        laporan_service = LaporanService()
        data = laporan_service.ambil_data_nilai(
            id_jadwal=args.id_jadwal,
            id_siswa=args.id_siswa,
        )
        print(f"[OK] Jumlah data hasil ujian ditemukan: {len(data)}")

        path_hasil = laporan_service.cetak_laporan_pdf(
            path=args.output,
            id_jadwal=args.id_jadwal,
            id_siswa=args.id_siswa,
        )
        print(f"[OK] Laporan PDF berhasil dibuat di: {path_hasil}")
        return 0
    except Exception as exc:
        print(f"[ERROR] {type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
