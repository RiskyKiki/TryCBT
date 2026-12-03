from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class OpsiJawaban:
    """Entitas pilihan jawaban untuk setiap butir soal."""

    id_opsi: Optional[int] = None
    id_soal: Optional[int] = None
    label_opsi: str = ""
    teks_opsi: str = ""
    is_kunci: bool = False

    def is_benar(self) -> bool:
        """Mengembalikan True jika opsi ini merupakan kunci jawaban."""
        return bool(self.is_kunci)

    def get_teks(self) -> str:
        """Mengembalikan teks opsi jawaban."""
        return self.teks_opsi
