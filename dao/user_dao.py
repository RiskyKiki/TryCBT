from __future__ import annotations

from typing import Optional

from dao.base_dao import BaseDAO
from model.admin import Admin
from model.guru import Guru
from model.siswa import Siswa
from model.user import User


class UserDAO(BaseDAO):
    """DAO untuk autentikasi dan pencarian data User beserta subtipe perannya."""

    def _hydrate_user(self, cursor, row: dict) -> User:
        """Membentuk objek Siswa, Guru, Admin, atau User sesuai role pada row."""
        base_kwargs = {
            "id_user": row["id_user"],
            "username": row["username"],
            "password_hash": row["password_hash"],
            "nama": row["nama"],
            "role": row["role"],
            "is_active": bool(row["is_active"]),
            "created_at": row.get("created_at"),
        }
        role = row["role"]

        if role == "Siswa":
            cursor.execute(
                "SELECT nis, kelas FROM siswa WHERE id_siswa = %s",
                (row["id_user"],),
            )
            detail = cursor.fetchone() or {}
            return Siswa(
                **base_kwargs,
                nis=detail.get("nis", ""),
                kelas=detail.get("kelas", ""),
            )

        if role == "Guru":
            cursor.execute(
                "SELECT nip, id_mapel FROM guru WHERE id_guru = %s",
                (row["id_user"],),
            )
            detail = cursor.fetchone() or {}
            return Guru(
                **base_kwargs,
                nip=detail.get("nip", ""),
                id_mapel=detail.get("id_mapel", 0),
            )

        if role == "Admin":
            cursor.execute(
                "SELECT level_akses FROM admin WHERE id_admin = %s",
                (row["id_user"],),
            )
            detail = cursor.fetchone() or {}
            return Admin(
                **base_kwargs,
                level_akses=detail.get("level_akses", "admin"),
            )

        return User(**base_kwargs)

    def login(self, username: str, plain_password: str) -> Optional[User]:
        """Memverifikasi kredensial login dan mengembalikan objek User bila valid."""
        if not username or not plain_password:
            return None

        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                "SELECT * FROM `user` WHERE username = %s LIMIT 1",
                (username.strip(),),
            )
            row = cursor.fetchone()
            if not row:
                return None

            user = self._hydrate_user(cursor, row)
            if not user.login(plain_password):
                return None
            return user

    def find_by_id(self, id_user: int) -> Optional[User]:
        """Mencari pengguna berdasarkan id_user."""
        with self._get_cursor(dictionary=True) as cursor:
            cursor.execute(
                "SELECT * FROM `user` WHERE id_user = %s LIMIT 1",
                (id_user,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return self._hydrate_user(cursor, row)
