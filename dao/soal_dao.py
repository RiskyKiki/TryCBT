from __future__ import annotations

from typing import Optional

from dao.base_dao import BaseDAO
from model.opsi_jawaban import OpsiJawaban
from model.soal import Soal


class SoalDAO(BaseDAO):
    """DAO untuk operasi CRUD bank soal beserta opsi jawabannya."""

    @staticmethod
    def _insert_opsi_batch(cursor, id_soal: int, opsi_list: list[OpsiJawaban]) -> None:
        if not opsi_list:
            return
        params = [
            (
                id_soal,
                opsi.label_opsi.strip().upper(),
                (opsi.teks_opsi or "").strip(),
                (opsi.gambar_opsi.strip() if opsi.gambar_opsi and opsi.gambar_opsi.strip() else None),
                int(bool(opsi.is_kunci)),
            )
            for opsi in opsi_list
        ]
        cursor.executemany(
            """
            INSERT INTO opsi_jawaban (id_soal, label_opsi, teks_opsi, gambar_opsi, is_kunci)
            VALUES (%s, %s, %s, %s, %s)
            """,
            params,
        )
        for opsi in opsi_list:
            opsi.id_soal = id_soal

    @staticmethod
    def _rows_to_soal_list(rows: list[dict]) -> list[Soal]:
        soal_map: dict[int, Soal] = {}
        for row in rows:
            id_soal = row["id_soal"]
            if id_soal not in soal_map:
                soal_map[id_soal] = Soal(
                    id_soal=id_soal,
                    id_mapel=row["id_mapel"],
                    jenis_soal=row["jenis_soal"],
                    pertanyaan=row["pertanyaan"],
                    bobot=float(row["bobot"]),
                    pembahasan=row.get("pembahasan"),
                    gambar_soal=row.get("gambar_soal"),
                    id_jadwal=row.get("id_jadwal"),
                )

            if row.get("id_opsi") is not None:
                soal_map[id_soal].tambah_opsi(
                    OpsiJawaban(
                        id_opsi=row["id_opsi"],
                        id_soal=id_soal,
                        label_opsi=row["label_opsi"],
                        teks_opsi=row["teks_opsi"],
                        is_kunci=bool(row["is_kunci"]),
                        gambar_opsi=row.get("gambar_opsi"),
                    )
                )
        return list(soal_map.values())

    def insert(self, s: Soal) -> int:
        """Menyimpan butir soal dan opsi jawabannya dalam satu transaksi."""
        gambar_soal = s.gambar_soal.strip() if s.gambar_soal and s.gambar_soal.strip() else None
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                """
                INSERT INTO soal (id_mapel, id_jadwal, jenis_soal, pertanyaan, gambar_soal, bobot, pembahasan)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    s.id_mapel,
                    s.id_jadwal,
                    s.jenis_soal,
                    (s.pertanyaan or "").strip(),
                    gambar_soal,
                    float(s.bobot),
                    s.pembahasan,
                ),
            )
            id_soal = cursor.lastrowid
            s.id_soal = id_soal
            self._insert_opsi_batch(cursor, id_soal, s.opsi_jawaban)
            return id_soal

    def update(self, s: Soal) -> bool:
        """Memperbarui butir soal dan menyinkronkan opsi jawabannya."""
        if s.id_soal is None:
            raise ValueError("id_soal wajib diisi untuk operasi update.")

        gambar_soal = s.gambar_soal.strip() if s.gambar_soal and s.gambar_soal.strip() else None
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                """
                UPDATE soal
                SET id_mapel = %s, id_jadwal = %s, jenis_soal = %s, pertanyaan = %s, gambar_soal = %s, bobot = %s, pembahasan = %s
                WHERE id_soal = %s
                """,
                (
                    s.id_mapel,
                    s.id_jadwal,
                    s.jenis_soal,
                    (s.pertanyaan or "").strip(),
                    gambar_soal,
                    float(s.bobot),
                    s.pembahasan,
                    s.id_soal,
                ),
            )
            updated = cursor.rowcount > 0

            if s.opsi_jawaban:
                cursor.execute("DELETE FROM opsi_jawaban WHERE id_soal = %s", (s.id_soal,))
                self._insert_opsi_batch(cursor, s.id_soal, s.opsi_jawaban)
                updated = True

            return updated

    def delete(self, id_soal: int) -> bool:
        """Menghapus soal berdasarkan id_soal (cascade menghapus opsi_jawaban)."""
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute("DELETE FROM soal WHERE id_soal = %s", (id_soal,))
            return cursor.rowcount > 0

    def find_by_mapel(self, id_mapel: int) -> list[Soal]:
        """Mengambil semua soal beserta opsi jawabannya untuk satu mata pelajaran."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT s.*, o.id_opsi, o.label_opsi, o.teks_opsi, o.gambar_opsi, o.is_kunci
                FROM soal s
                LEFT JOIN opsi_jawaban o ON s.id_soal = o.id_soal
                WHERE s.id_mapel = %s
                ORDER BY s.id_soal ASC, o.label_opsi ASC
                """,
                (id_mapel,),
            )
            return self._rows_to_soal_list(cursor.fetchall())

    def find_by_jadwal(self, id_jadwal: int) -> list[Soal]:
        """Mengambil semua soal beserta opsi jawabannya untuk satu jadwal ujian tertentu."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT s.*, o.id_opsi, o.label_opsi, o.teks_opsi, o.gambar_opsi, o.is_kunci
                FROM soal s
                LEFT JOIN opsi_jawaban o ON s.id_soal = o.id_soal
                WHERE s.id_jadwal = %s
                ORDER BY s.id_soal ASC, o.label_opsi ASC
                """,
                (id_jadwal,),
            )
            return self._rows_to_soal_list(cursor.fetchall())

    def find_by_mapel_unassigned(self, id_mapel: int) -> list[Soal]:
        """Mengambil soal umum pada mapel yang belum dikaitkan ke jadwal ujian tertentu."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT s.*, o.id_opsi, o.label_opsi, o.teks_opsi, o.gambar_opsi, o.is_kunci
                FROM soal s
                LEFT JOIN opsi_jawaban o ON s.id_soal = o.id_soal
                WHERE s.id_mapel = %s AND s.id_jadwal IS NULL
                ORDER BY s.id_soal ASC, o.label_opsi ASC
                """,
                (id_mapel,),
            )
            return self._rows_to_soal_list(cursor.fetchall())

    def find_by_id(self, id_soal: int) -> Optional[Soal]:
        """Mengambil satu soal beserta opsi jawabannya berdasarkan id_soal."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT s.*, o.id_opsi, o.label_opsi, o.teks_opsi, o.gambar_opsi, o.is_kunci
                FROM soal s
                LEFT JOIN opsi_jawaban o ON s.id_soal = o.id_soal
                WHERE s.id_soal = %s
                ORDER BY o.label_opsi ASC
                """,
                (id_soal,),
            )
            hasil = self._rows_to_soal_list(cursor.fetchall())
            return hasil[0] if hasil else None
