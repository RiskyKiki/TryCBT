from __future__ import annotations

from typing import Optional

from dao.base_dao import BaseDAO
from model.guru import Guru


class GuruDAO(BaseDAO):
    """DAO untuk operasi CRUD entitas Guru (tabel user + guru)."""

    @staticmethod
    def _row_to_guru(row: dict) -> Guru:
        return Guru(
            id_user=row["id_user"],
            username=row["username"],
            password_hash=row["password_hash"],
            nama=row["nama"],
            role=row["role"],
            is_active=bool(row["is_active"]),
            created_at=row.get("created_at"),
            nip=row["nip"],
            id_mapel=row["id_mapel"],
        )

    def insert(self, g: Guru, plain_password: Optional[str] = None) -> int:
        """Menyimpan data akun dan detail guru dalam satu transaksi."""
        raw_pw = plain_password if plain_password is not None else g.password_hash
        password_hash = self._hash_password(raw_pw)
        username = g.username.strip() or g.nip.strip()

        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                """
                INSERT INTO `user` (username, password_hash, nama, role, is_active)
                VALUES (%s, %s, %s, 'Guru', %s)
                """,
                (username, password_hash, g.nama.strip(), int(bool(g.is_active))),
            )
            id_user = cursor.lastrowid
            cursor.execute(
                "INSERT INTO guru (id_guru, nip, id_mapel) VALUES (%s, %s, %s)",
                (id_user, g.nip.strip(), g.id_mapel),
            )

        g.id_user = id_user
        g.username = username
        g.password_hash = password_hash
        g.role = "Guru"
        return id_user

    def update(self, g: Guru, plain_password: Optional[str] = None) -> bool:
        """Memperbarui data akun dan detail guru berdasarkan id_user."""
        if g.id_user is None:
            raise ValueError("id_user Guru wajib diisi untuk operasi update.")

        with self._get_cursor(dictionary=True, commit=True) as cursor:
            user_rows, new_hash = self._update_user_account(
                cursor,
                id_user=g.id_user,
                role="Guru",
                username=g.username,
                nama=g.nama,
                is_active=g.is_active,
                plain_password=plain_password,
            )
            if new_hash:
                g.password_hash = new_hash

            cursor.execute(
                "UPDATE guru SET nip = %s, id_mapel = %s WHERE id_guru = %s",
                (g.nip.strip(), g.id_mapel, g.id_user),
            )
            return (user_rows > 0) or (cursor.rowcount > 0)

    def delete(self, id_guru: int) -> bool:
        """Menghapus data guru (menghapus baris user akan cascade ke guru)."""
        with self._get_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                "DELETE FROM `user` WHERE id_user = %s AND role = 'Guru'",
                (id_guru,),
            )
            return cursor.rowcount > 0

    def find_all(self) -> list[Guru]:
        """Mengambil seluruh data guru terurut berdasarkan nama."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT u.*, g.nip, g.id_mapel
                FROM guru g
                JOIN `user` u ON g.id_guru = u.id_user
                ORDER BY u.nama ASC
                """
            )
            return [self._row_to_guru(row) for row in cursor.fetchall()]

    def find_by_id(self, id_guru: int) -> Optional[Guru]:
        """Mengambil satu data guru berdasarkan id_guru."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT u.*, g.nip, g.id_mapel
                FROM guru g
                JOIN `user` u ON g.id_guru = u.id_user
                WHERE g.id_guru = %s
                LIMIT 1
                """,
                (id_guru,),
            )
            row = cursor.fetchone()
            return self._row_to_guru(row) if row else None
