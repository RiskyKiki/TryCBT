from __future__ import annotations

from dao.base_dao import BaseDAO
from model.hasil_ujian import HasilUjian
from model.jawaban_siswa import JawabanSiswa


class HasilUjianDAO(BaseDAO):
    """DAO untuk penyimpanan dan pembacaan HasilUjian beserta JawabanSiswa."""

    _BASE_JOIN_SELECT = """
        SELECT hu.*,
               js.id_jawaban,
               js.id_soal,
               js.jawaban_siswa,
               js.is_benar,
               js.skor_diperoleh,
               js.waktu_dijawab
        FROM hasil_ujian hu
        LEFT JOIN jawaban_siswa js ON hu.id_hasil = js.id_hasil
    """

    @staticmethod
    def _insert_jawaban_batch(cursor, list_jawaban: list[JawabanSiswa]) -> int:
        if not list_jawaban:
            return 0
        params = [
            (
                j.id_hasil,
                j.id_soal,
                j.jawaban_siswa,
                int(bool(j.is_benar)),
                float(j.skor_diperoleh),
                j.waktu_dijawab,
            )
            for j in list_jawaban
        ]
        cursor.executemany(
            """
            INSERT INTO jawaban_siswa (
                id_hasil, id_soal, jawaban_siswa, is_benar, skor_diperoleh, waktu_dijawab
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            params,
        )
        return cursor.rowcount

    @staticmethod
    def _rows_to_hasil_list(rows: list[dict]) -> list[HasilUjian]:
        hasil_map: dict[int, HasilUjian] = {}
        for row in rows:
            id_hasil = row["id_hasil"]
            if id_hasil not in hasil_map:
                hasil_map[id_hasil] = HasilUjian(
                    id_hasil=id_hasil,
                    id_jadwal=row["id_jadwal"],
                    id_siswa=row["id_siswa"],
                    nilai_akhir=float(row["nilai_akhir"]),
                    total_benar=row["total_benar"],
                    total_salah=row["total_salah"],
                    status_kelulusan=row["status_kelulusan"],
                    status_ujian=row["status_ujian"],
                    waktu_selesai=row["waktu_selesai"],
                )

            if row.get("id_jawaban") is not None:
                hasil_map[id_hasil].simpan_jawaban(
                    JawabanSiswa(
                        id_jawaban=row["id_jawaban"],
                        id_hasil=id_hasil,
                        id_soal=row["id_soal"],
                        jawaban_siswa=row["jawaban_siswa"],
                        is_benar=bool(row["is_benar"]),
                        skor_diperoleh=float(row["skor_diperoleh"]),
                        waktu_dijawab=row["waktu_dijawab"],
                    )
                )
        return list(hasil_map.values())

    def insert(self, h: HasilUjian) -> int:
        """Menyimpan rekap hasil ujian beserta seluruh detail jawabannya."""
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                """
                INSERT INTO hasil_ujian (
                    id_jadwal, id_siswa, nilai_akhir, total_benar, total_salah,
                    status_kelulusan, status_ujian, waktu_selesai
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    h.id_jadwal,
                    h.id_siswa,
                    float(h.nilai_akhir),
                    h.total_benar,
                    h.total_salah,
                    h.status_kelulusan,
                    h.status_ujian,
                    h.waktu_selesai,
                ),
            )
            id_hasil = cursor.lastrowid
            h.id_hasil = id_hasil

            for j in h.daftar_jawaban:
                j.id_hasil = id_hasil
            self._insert_jawaban_batch(cursor, h.daftar_jawaban)
            return id_hasil

    def insert_jawaban(self, list_jawaban: list[JawabanSiswa]) -> int:
        """Menyimpan batch detail jawaban siswa secara terpisah."""
        if not list_jawaban:
            return 0
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            return self._insert_jawaban_batch(cursor, list_jawaban)

    def sudah_mengerjakan(self, id_jadwal: int, id_siswa: int) -> bool:
        """Memeriksa apakah siswa sudah menyelesaikan jadwal ujian tertentu."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT 1
                FROM hasil_ujian
                WHERE id_jadwal = %s AND id_siswa = %s AND status_ujian = 'SELESAI'
                LIMIT 1
                """,
                (id_jadwal, id_siswa),
            )
            return cursor.fetchone() is not None

    def find_by_siswa(self, id_siswa: int) -> list[HasilUjian]:
        """Mengambil seluruh riwayat hasil ujian milik seorang siswa."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                f"""
                {self._BASE_JOIN_SELECT}
                WHERE hu.id_siswa = %s
                ORDER BY hu.waktu_selesai DESC, js.id_jawaban ASC
                """,
                (id_siswa,),
            )
            return self._rows_to_hasil_list(cursor.fetchall())

    def find_by_jadwal(self, id_jadwal: int) -> list[HasilUjian]:
        """Mengambil seluruh hasil ujian peserta pada suatu jadwal ujian."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                f"""
                {self._BASE_JOIN_SELECT}
                WHERE hu.id_jadwal = %s
                ORDER BY hu.nilai_akhir DESC, hu.id_hasil ASC, js.id_jawaban ASC
                """,
                (id_jadwal,),
            )
            return self._rows_to_hasil_list(cursor.fetchall())

    def find_all(self) -> list[HasilUjian]:
        """Mengambil seluruh hasil ujian dari database."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                f"""
                {self._BASE_JOIN_SELECT}
                ORDER BY hu.waktu_selesai DESC, js.id_jawaban ASC
                """
            )
            return self._rows_to_hasil_list(cursor.fetchall())
