from __future__ import annotations

from dataclasses import dataclass

from model.user import User


@dataclass
class Guru(User):
    """Entitas guru pengampu mata pelajaran sebagai turunan dari User."""

    nip: str = ""
    id_mapel: int = 0
    role: str = "Guru"

    def get_nip(self) -> str:
        """Mengembalikan NIP guru."""
        return self.nip

    def get_id_mapel(self) -> int:
        """Mengembalikan ID mata pelajaran yang diampu guru."""
        return self.id_mapel

    def get_identitas(self) -> str:
        """Mengembalikan ringkasan identitas khusus Guru."""
        return f"Guru: {self.nama} | NIP: {self.nip} | ID Mapel: {self.id_mapel}"
