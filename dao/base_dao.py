from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import bcrypt

from util.database_connection import DatabaseConnection


class BaseDAO:
    """Kelas dasar DAO untuk pengelolaan koneksi, transaksi, dan hashing password."""

    @staticmethod
    @contextmanager
    def _get_cursor(
        dictionary: bool = True,
        commit: bool = False,
    ) -> Iterator:
        """Membuka koneksi & cursor MySQL serta menutupnya otomatis."""
        conn = DatabaseConnection.get_connection()
        cursor = conn.cursor(dictionary=dictionary)
        try:
            yield cursor
            if commit:
                conn.commit()
        except Exception:
            if commit:
                conn.rollback()
            raise
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def _hash_password(raw_or_hash: str) -> str:
        """Meng-hash password teks biasa ke bcrypt jika belum berbentuk hash."""
        if not raw_or_hash:
            raise ValueError("Password tidak boleh kosong.")
        if raw_or_hash.startswith(("$2a$", "$2b$", "$2y$")) and len(raw_or_hash) == 60:
            return raw_or_hash
        return bcrypt.hashpw(raw_or_hash.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    @classmethod
    def _update_user_account(
        cls,
        cursor,
        id_user: int,
        role: str,
        username: str,
        nama: str,
        is_active: bool,
        plain_password: str | None = None,
    ) -> tuple[int, str | None]:
        """Memperbarui tabel user untuk subtipe Siswa/Guru tanpa duplikasi SQL."""
        new_hash: str | None = None
        if plain_password:
            new_hash = cls._hash_password(plain_password)
            cursor.execute(
                """
                UPDATE `user`
                SET username = %s, password_hash = %s, nama = %s, is_active = %s
                WHERE id_user = %s AND role = %s
                """,
                (username.strip(), new_hash, nama.strip(), int(bool(is_active)), id_user, role),
            )
        else:
            cursor.execute(
                """
                UPDATE `user`
                SET username = %s, nama = %s, is_active = %s
                WHERE id_user = %s AND role = %s
                """,
                (username.strip(), nama.strip(), int(bool(is_active)), id_user, role),
            )
        return cursor.rowcount, new_hash
