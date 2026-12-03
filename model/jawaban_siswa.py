from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from model.soal import Soal


@dataclass
class JawabanSiswa:
    """Entitas detail jawaban siswa untuk satu butir soal."""

    id_jawaban: Optional[int] = None
    id_hasil: Optional[int] = None
    id_soal: int = 0
    jawaban_siswa: Optional[str] = None
    is_benar: bool = False
    skor_diperoleh: float = 0.0
    waktu_dijawab: datetime = field(default_factory=datetime.now)
    soal: Optional[Soal] = field(default=None, repr=False)

    def get_jawaban(self) -> Optional[str]:
        """Mengembalikan teks/label jawaban siswa."""
        return self.jawaban_siswa

    def cek_jawaban(self) -> bool:
        """Mengevaluasi kebenaran jawaban terhadap objek Soal bila tersedia."""
        if self.soal is not None:
            self.is_benar = self.soal.cek_jawaban(self.jawaban_siswa or "")
        return bool(self.is_benar)

    def hitung_skor(self) -> float:
        """Menghitung skor yang diperoleh dari objek Soal bila tersedia."""
        if self.soal is not None:
            self.is_benar = self.soal.cek_jawaban(self.jawaban_siswa or "")
            self.skor_diperoleh = self.soal.hitung_bobot_perolehan(self.jawaban_siswa or "")
        return float(self.skor_diperoleh)
