from __future__ import annotations

from typing import Optional

from dao.base_dao import BaseDAO
from model.jadwal_ujian import JadwalUjian


class JadwalDAO(BaseDAO):
    """DAO untuk operasi CRUD dan tokenisasi JadwalUjian."""

    @staticmethod
    def _row_to_jadwal(row: dict) -> JadwalUjian:
        return JadwalUjian(
            id_jadwal=row["id_jadwal"],
            id_mapel=row["id_mapel"],
            nama_ujian=row["nama_ujian"],
            waktu_mulai=row["waktu_mulai"],
            waktu_selesai=row["waktu_selesai"],
            durasi_menit=row["durasi_menit"],
            token=row["token"],
        )

    def insert(self, j: JadwalUjian) -> int:
        """Menambahkan jadwal ujian baru dan men-generate token bila belum diisi."""
        if not j.token:
            j.generate_token()

        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                """
                INSERT INTO jadwal_ujian (
                    id_mapel, nama_ujian, waktu_mulai, waktu_selesai, durasi_menit, token
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    j.id_mapel,
                    j.nama_ujian.strip(),
                    j.waktu_mulai,
                    j.waktu_selesai,
                    j.durasi_menit,
                    j.token.strip().upper(),
                ),
            )
            j.id_jadwal = cursor.lastrowid
            return j.id_jadwal

    def update(self, j: JadwalUjian) -> bool:
        """Memperbarui jadwal ujian berdasarkan id_jadwal."""
        if j.id_jadwal is None:
            raise ValueError("id_jadwal wajib diisi untuk operasi update.")

        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                """
                UPDATE jadwal_ujian
                SET id_mapel = %s,
                    nama_ujian = %s,
                    waktu_mulai = %s,
                    waktu_selesai = %s,
                    durasi_menit = %s,
                    token = %s
                WHERE id_jadwal = %s
                """,
                (
                    j.id_mapel,
                    j.nama_ujian.strip(),
                    j.waktu_mulai,
                    j.waktu_selesai,
                    j.durasi_menit,
                    j.token.strip().upper(),
                    j.id_jadwal,
                ),
            )
            return cursor.rowcount > 0

    def delete(self, id_jadwal: int) -> bool:
        """Menghapus jadwal ujian berdasarkan id_jadwal."""
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                "DELETE FROM jadwal_ujian WHERE id_jadwal = %s",
                (id_jadwal,),
            )
            return cursor.rowcount > 0

    def generate_token(self, id_jadwal: int) -> Optional[str]:
        """Menghasilkan dan menyimpan token acak baru (6 karakter) untuk jadwal ujian."""
        token_baru = JadwalUjian().generate_token()
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                "UPDATE jadwal_ujian SET token = %s WHERE id_jadwal = %s",
                (token_baru, id_jadwal),
            )
            if cursor.rowcount == 0:
                return None
            return token_baru

    def find_active(self) -> list[JadwalUjian]:
        """Mengambil daftar jadwal ujian yang sedang aktif pada waktu sekarang."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT *
                FROM jadwal_ujian
                WHERE waktu_mulai <= NOW() AND waktu_selesai >= NOW()
                ORDER BY waktu_mulai ASC
                """
            )
            return [self._row_to_jadwal(row) for row in cursor.fetchall()]

    def find_all(self) -> list[JadwalUjian]:
        """Mengambil seluruh jadwal ujian terurut dari waktu mulai terbaru."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute("SELECT * FROM jadwal_ujian ORDER BY waktu_mulai DESC")
            return [self._row_to_jadwal(row) for row in cursor.fetchall()]

    def find_by_id(self, id_jadwal: int) -> Optional[JadwalUjian]:
        """Mengambil satu jadwal ujian berdasarkan id_jadwal."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                "SELECT * FROM jadwal_ujian WHERE id_jadwal = %s LIMIT 1",
                (id_jadwal,),
            )
            row = cursor.fetchone()
            return self._row_to_jadwal(row) if row else None
