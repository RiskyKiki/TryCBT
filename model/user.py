from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import bcrypt


@dataclass
class User:
    """Entitas dasar pengguna sistem TryCBT (Siswa, Guru, Admin)."""

    id_user: Optional[int] = None
    username: str = ""
    password_hash: str = ""
    nama: str = ""
    role: str = ""
    is_active: bool = True
    created_at: Optional[datetime] = None

    def get_nama(self) -> str:
        """Mengembalikan nama lengkap pengguna."""
        return self.nama

    def get_role(self) -> str:
        """Mengembalikan peran pengguna."""
        return self.role

    def get_identitas(self) -> str:
        """Mengembalikan ringkasan identitas pengguna (dapat di-override subclass)."""
        return f"{self.nama} ({self.role})" if self.role else self.nama

    def verifikasi_password(self, plain_pw: str) -> bool:
        """Memverifikasi password teks biasa terhadap password_hash bcrypt."""
        if not plain_pw or not self.password_hash:
            return False
        try:
            return bcrypt.checkpw(
                plain_pw.encode("utf-8"),
                self.password_hash.encode("utf-8"),
            )
        except ValueError:
            return False

    def login(self, plain_pw: str) -> bool:
        """Memeriksa status akun aktif dan kecocokan password."""
        return bool(self.is_active) and self.verifikasi_password(plain_pw)
