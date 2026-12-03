from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import secrets
import string
from typing import Optional


@dataclass
class JadwalUjian:
    """Entitas jadwal pelaksanaan ujian beserta token akses."""

    id_jadwal: Optional[int] = None
    id_mapel: int = 0
    nama_ujian: str = ""
    waktu_mulai: Optional[datetime] = None
    waktu_selesai: Optional[datetime] = None
    durasi_menit: int = 60
    token: str = ""

    def is_aktif(self, sekarang: Optional[datetime] = None) -> bool:
        """Memeriksa apakah waktu sekarang berada dalam rentang jadwal ujian."""
        if self.waktu_mulai is None or self.waktu_selesai is None:
            return False
        waktu_cek = sekarang or datetime.now()
        return self.waktu_mulai <= waktu_cek <= self.waktu_selesai

    def validasi_token(self, tok: str, sekarang: Optional[datetime] = None) -> bool:
        """Memvalidasi keaktifan jadwal sekaligus kecocokan token ujian."""
        if not tok or not self.token:
            return False
        return self.is_aktif(sekarang) and tok.strip().upper() == self.token.strip().upper()

    def generate_token(self, panjang: int = 6) -> str:
        """Menghasilkan token acak alfanumerik huruf kapital."""
        alfabet = string.ascii_uppercase + string.digits
        self.token = "".join(secrets.choice(alfabet) for _ in range(panjang))
        return self.token
