from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class LaporanGenerator(ABC):
    """Kelas abstrak dasar untuk generator laporan sistem TryCBT."""

    _format_laporan: str = "PDF"

    @property
    def format_laporan(self) -> str:
        """Mengembalikan format file laporan yang dihasilkan."""
        return self._format_laporan

    @abstractmethod
    def generate(self, data: list[Any], path: str) -> bool:
        """Menghasilkan file laporan dari data dan menyimpannya ke path tujuan."""
        raise NotImplementedError
