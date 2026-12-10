from __future__ import annotations

from dataclasses import dataclass

from model.user import User


@dataclass
class Admin(User):
    """Entitas administrator sebagai turunan dari User."""

    level_akses: str = "admin"
    role: str = "Admin"

    def get_identitas(self) -> str:
        """Mengembalikan ringkasan identitas khusus Admin."""
        return f"Admin: {self.nama} | Akses: {self.level_akses}"
