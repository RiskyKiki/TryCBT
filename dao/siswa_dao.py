from __future__ import annotations

from typing import Optional

from dao.base_dao import BaseDAO
from model.siswa import Siswa


class SiswaDAO(BaseDAO):
    """DAO untuk operasi CRUD entitas Siswa (tabel user + siswa)."""

    @staticmethod
    def _row_to_siswa(row: dict) -> Siswa:
        return Siswa(
            id_user=row["id_user"],
            username=row["username"],
            password_hash=row["password_hash"],
            nama=row["nama"],
            role=row["role"],
            is_active=bool(row["is_active"]),
            created_at=row.get("created_at"),
            nis=row["nis"],
            kelas=row["kelas"],
        )

    def insert(self, s: Siswa, plain_password: Optional[str] = None) -> int:
        """Menyimpan data akun dan detail siswa dalam satu transaksi."""
        raw_pw = plain_password if plain_password is not None else s.password_hash
        password_hash = self._hash_password(raw_pw)
        username = s.username.strip() or s.nis.strip()

        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                """
                INSERT INTO `user` (username, password_hash, nama, role, is_active)
                VALUES (%s, %s, %s, 'Siswa', %s)
                """,
                (username, password_hash, s.nama.strip(), int(bool(s.is_active))),
            )
            id_user = cursor.lastrowid
            cursor.execute(
                "INSERT INTO siswa (id_siswa, nis, kelas) VALUES (%s, %s, %s)",
                (id_user, s.nis.strip(), s.kelas.strip()),
            )

        s.id_user = id_user
        s.username = username
        s.password_hash = password_hash
        s.role = "Siswa"
        return id_user

    def update(self, s: Siswa, plain_password: Optional[str] = None) -> bool:
        """Memperbarui data akun dan detail siswa berdasarkan id_user."""
        if s.id_user is None:
            raise ValueError("id_user Siswa wajib diisi untuk operasi update.")

        with self._get_cursor(dictionary=True, commit=True) as cursor:
            user_rows, new_hash = self._update_user_account(
                cursor,
                id_user=s.id_user,
                role="Siswa",
                username=s.username,
                nama=s.nama,
                is_active=s.is_active,
                plain_password=plain_password,
            )
            if new_hash:
                s.password_hash = new_hash

            cursor.execute(
                "UPDATE siswa SET nis = %s, kelas = %s WHERE id_siswa = %s",
                (s.nis.strip(), s.kelas.strip(), s.id_user),
            )
            return (user_rows > 0) or (cursor.rowcount > 0)

    def delete(self, id_siswa: int) -> bool:
        """Menghapus data siswa (menghapus baris user akan cascade ke siswa)."""
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                "DELETE FROM `user` WHERE id_user = %s AND role = 'Siswa'",
                (id_siswa,),
            )
            return cursor.rowcount > 0

    def find_all(self) -> list[Siswa]:
        """Mengambil seluruh data siswa terurut berdasarkan nama."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT u.*, s.nis, s.kelas
                FROM siswa s
                JOIN `user` u ON s.id_siswa = u.id_user
                ORDER BY u.nama ASC
                """
            )
            return [self._row_to_siswa(row) for row in cursor.fetchall()]

    def find_by_id(self, id_siswa: int) -> Optional[Siswa]:
        """Mengambil satu data siswa berdasarkan id_siswa."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT u.*, s.nis, s.kelas
                FROM siswa s
                JOIN `user` u ON s.id_siswa = u.id_user
                WHERE s.id_siswa = %s
                LIMIT 1
                """,
                (id_siswa,),
            )
            row = cursor.fetchone()
            return self._row_to_siswa(row) if row else None
