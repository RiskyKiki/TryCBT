from __future__ import annotations

from dataclasses import dataclass

from model.user import User


@dataclass
class Siswa(User):
    """Entitas siswa sebagai turunan dari User."""

    nis: str = ""
    kelas: str = ""
    role: str = "Siswa"

    def get_nis(self) -> str:
        """Mengembalikan NIS siswa."""
        return self.nis

    def get_kelas(self) -> str:
        """Mengembalikan kelas siswa."""
        return self.kelas

    def get_identitas(self) -> str:
        """Mengembalikan ringkasan identitas khusus Siswa."""
        return f"Siswa: {self.nama} | NIS: {self.nis} | Kelas: {self.kelas}"
