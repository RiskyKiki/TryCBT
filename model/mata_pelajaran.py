from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from model.soal import Soal


@dataclass
class MataPelajaran:
    """Entitas mata pelajaran beserta KKM dan kumpulan soalnya."""

    id_mapel: Optional[int] = None
    kode_mapel: str = ""
    nama_mapel: str = ""
    kkm: float = 75.0
    daftar_soal: list[Soal] = field(default_factory=list, repr=False)
    _kkm: float = field(default=75.0, init=False, repr=False)

    @property
    def kkm(self) -> float:
        """Mengembalikan nilai KKM mata pelajaran."""
        return self._kkm

    @kkm.setter
    def kkm(self, nilai: float) -> None:
        """Menetapkan nilai KKM dengan validasi rentang 0 sampai 100."""
        if isinstance(nilai, property):
            nilai = 75.0
        val = float(nilai)
        if not 0.0 <= val <= 100.0:
            raise ValueError("Nilai KKM harus berada di antara 0 dan 100.")
        self._kkm = val

    def get_id(self) -> Optional[int]:
        """Mengembalikan ID mata pelajaran."""
        return self.id_mapel

    def get_kkm(self) -> float:
        """Mengembalikan nilai KKM mata pelajaran."""
        return self.kkm

    def tambah_soal(self, soal: Soal) -> None:
        """Menambahkan objek Soal ke daftar soal mata pelajaran."""
        self.daftar_soal.append(soal)

    def update_kkm(self, kkm_baru: float) -> None:
        """Memperbarui nilai KKM dengan validasi rentang 0 sampai 100."""
        self.kkm = kkm_baru
