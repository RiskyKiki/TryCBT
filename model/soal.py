from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from model.opsi_jawaban import OpsiJawaban


@dataclass
class Soal:
    """Entitas butir soal pada bank soal (PG, PG_KOMPLEKS, BENAR_SALAH)."""

    id_soal: Optional[int] = None
    id_mapel: int = 0
    jenis_soal: str = "PG"
    pertanyaan: str = ""
    bobot: float = 1.0
    pembahasan: Optional[str] = None
    opsi_jawaban: list[OpsiJawaban] = field(default_factory=list)
    gambar_soal: Optional[str] = None
    id_jadwal: Optional[int] = None

    def has_gambar(self) -> bool:
        """Mengembalikan True jika butir soal memiliki gambar."""
        return bool(self.gambar_soal and self.gambar_soal.strip())

    def tambah_opsi(self, opsi: OpsiJawaban) -> None:
        """Menambahkan satu opsi jawaban ke daftar opsi soal."""
        self.opsi_jawaban.append(opsi)

    @staticmethod
    def _parse_labels(raw: str) -> set[str]:
        """Memecah jawaban menjadi himpunan label huruf kapital tanpa spasi."""
        if not raw:
            return set()
        return {part.strip().upper() for part in raw.split(",") if part.strip()}

    def cek_jawaban(self, input_jawaban: str) -> bool:
        """Memeriksa kecocokan jawaban siswa terhadap kunci opsi jawaban."""
        kunci_labels = {
            opsi.label_opsi.strip().upper()
            for opsi in self.opsi_jawaban
            if opsi.is_benar()
        }
        if not kunci_labels:
            return False

        jawaban_labels = self._parse_labels(input_jawaban)
        if self.jenis_soal == "PG_KOMPLEKS":
            return jawaban_labels == kunci_labels
        return len(jawaban_labels) == 1 and jawaban_labels == kunci_labels

    def hitung_bobot_perolehan(self, input_jawaban: str) -> float:
        """Menghitung skor perolehan berdasarkan ketepatan jawaban."""
        return float(self.bobot) if self.cek_jawaban(input_jawaban) else 0.0
