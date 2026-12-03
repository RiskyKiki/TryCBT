from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from model.jawaban_siswa import JawabanSiswa


@dataclass
class HasilUjian:
    """Entitas rekapitulasi nilai akhir dan status kelulusan ujian siswa."""

    id_hasil: Optional[int] = None
    id_jadwal: int = 0
    id_siswa: int = 0
    nilai_akhir: float = 0.0
    total_benar: int = 0
    total_salah: int = 0
    status_kelulusan: str = "TIDAK LULUS"
    status_ujian: str = "SELESAI"
    waktu_selesai: datetime = field(default_factory=datetime.now)
    daftar_jawaban: list[JawabanSiswa] = field(default_factory=list)

    def simpan_jawaban(self, jawaban: JawabanSiswa) -> None:
        """Menambahkan rincian JawabanSiswa ke dalam rekap hasil ujian."""
        self.daftar_jawaban.append(jawaban)

    def hitung_nilai(self, kkm: float = 75.0) -> None:
        """Menghitung total benar, salah, nilai akhir, dan status kelulusan."""
        total_benar = 0
        total_salah = 0
        total_skor = 0.0

        for item in self.daftar_jawaban:
            skor = item.hitung_skor()
            if item.is_benar:
                total_benar += 1
            else:
                total_salah += 1
            total_skor += skor

        self.total_benar = total_benar
        self.total_salah = total_salah
        self.nilai_akhir = round(total_skor, 2)
        self.status_kelulusan = "LULUS" if self.nilai_akhir >= kkm else "TIDAK LULUS"

    def get_ringkasan(self) -> dict:
        """Mengembalikan ringkasan hasil ujian dalam bentuk dictionary."""
        return {
            "id_hasil": self.id_hasil,
            "id_jadwal": self.id_jadwal,
            "id_siswa": self.id_siswa,
            "nilai_akhir": self.nilai_akhir,
            "total_benar": self.total_benar,
            "total_salah": self.total_salah,
            "status_kelulusan": self.status_kelulusan,
            "status_ujian": self.status_ujian,
            "waktu_selesai": self.waktu_selesai,
        }
