from __future__ import annotations

from typing import Optional

from dao.base_dao import BaseDAO
from model.mata_pelajaran import MataPelajaran


class MapelDAO(BaseDAO):
    """DAO untuk operasi CRUD entitas MataPelajaran (tabel mapel)."""

    @staticmethod
    def _row_to_mapel(row: dict) -> MataPelajaran:
        return MataPelajaran(
            id_mapel=row["id_mapel"],
            kode_mapel=row["kode_mapel"],
            nama_mapel=row["nama_mapel"],
            kkm=float(row["kkm"]),
        )

    def insert(self, m: MataPelajaran) -> int:
        """Menambahkan mata pelajaran baru ke database."""
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                """
                INSERT INTO mapel (kode_mapel, nama_mapel, kkm)
                VALUES (%s, %s, %s)
                """,
                (m.kode_mapel.strip(), m.nama_mapel.strip(), float(m.kkm)),
            )
            m.id_mapel = cursor.lastrowid
            return m.id_mapel

    def update(self, m: MataPelajaran) -> bool:
        """Memperbarui data mata pelajaran berdasarkan id_mapel."""
        if m.id_mapel is None:
            raise ValueError("id_mapel wajib diisi untuk operasi update.")

        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                """
                UPDATE mapel
                SET kode_mapel = %s, nama_mapel = %s, kkm = %s
                WHERE id_mapel = %s
                """,
                (m.kode_mapel.strip(), m.nama_mapel.strip(), float(m.kkm), m.id_mapel),
            )
            return cursor.rowcount > 0

    def delete(self, id_mapel: int) -> bool:
        """Menghapus mata pelajaran berdasarkan id_mapel."""
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute("DELETE FROM mapel WHERE id_mapel = %s", (id_mapel,))
            return cursor.rowcount > 0

    def find_all(self) -> list[MataPelajaran]:
        """Mengambil seluruh mata pelajaran terurut berdasarkan nama_mapel."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute("SELECT * FROM mapel ORDER BY nama_mapel ASC")
            return [self._row_to_mapel(row) for row in cursor.fetchall()]

    def find_by_id(self, id_mapel: int) -> Optional[MataPelajaran]:
        """Mengambil satu mata pelajaran berdasarkan id_mapel."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                "SELECT * FROM mapel WHERE id_mapel = %s LIMIT 1",
                (id_mapel,),
            )
            row = cursor.fetchone()
            return self._row_to_mapel(row) if row else None
