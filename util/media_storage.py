from __future__ import annotations

import io
from pathlib import Path
from typing import BinaryIO, Optional, Union
from uuid import uuid4

from PIL import Image, UnidentifiedImageError

ImageSource = Union[str, Path, bytes, bytearray, BinaryIO]


class MediaStorage:
    """Utilitas penyimpanan dan validasi file gambar untuk soal dan opsi jawaban."""

    ALLOWED_CATEGORIES = {"soal", "opsi"}
    ALLOWED_FORMATS = {
        "PNG": ".png",
        "JPEG": ".jpg",
        "WEBP": ".webp",
        "GIF": ".gif",
    }
    ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    DEFAULT_MAX_BYTES = 5 * 1024 * 1024  # 5 MB

    def __init__(
        self,
        base_dir: Optional[Union[str, Path]] = None,
        upload_subdir: str = "uploads",
        max_bytes: int = DEFAULT_MAX_BYTES,
    ) -> None:
        project_root = Path(__file__).resolve().parent.parent
        self.base_dir = Path(base_dir).resolve() if base_dir else project_root
        self.upload_subdir = upload_subdir.strip("/\\") or "uploads"
        self.upload_root = (self.base_dir / self.upload_subdir).resolve()
        self.max_bytes = max_bytes

    def _validasi_kategori(self, kategori: str) -> str:
        kat = (kategori or "").strip().lower()
        if kat not in self.ALLOWED_CATEGORIES:
            raise ValueError(
                f"Kategori media tidak valid. Pilih: {', '.join(sorted(self.ALLOWED_CATEGORIES))}."
            )
        return kat

    def _baca_bytes_dan_nama(
        self,
        source: ImageSource,
        filename: Optional[str],
    ) -> tuple[bytes, Optional[str]]:
        if isinstance(source, (str, Path)):
            path_asal = Path(source)
            if not path_asal.is_file():
                raise ValueError(f"File gambar '{source}' tidak ditemukan.")
            return path_asal.read_bytes(), filename or path_asal.name

        if isinstance(source, (bytes, bytearray)):
            return bytes(source), filename

        if hasattr(source, "read"):
            if hasattr(source, "seek"):
                try:
                    source.seek(0)
                except Exception:
                    pass
            data = source.read()
            if not isinstance(data, (bytes, bytearray)):
                raise ValueError("Stream file gambar harus mengembalikan data biner (bytes).")
            nama_stream = getattr(source, "name", None)
            return bytes(data), filename or (Path(nama_stream).name if nama_stream else None)

        raise ValueError("Sumber gambar tidak didukung.")

    def _validasi_dan_tentukan_ekstensi(
        self,
        raw_bytes: bytes,
        filename: Optional[str],
    ) -> str:
        if not raw_bytes:
            raise ValueError("File gambar kosong.")
        if len(raw_bytes) > self.max_bytes:
            batas_mb = self.max_bytes / (1024 * 1024)
            raise ValueError(f"Ukuran gambar melebihi batas maksimal ({batas_mb:.1f} MB).")

        if filename:
            ext_awal = Path(filename).suffix.lower()
            if ext_awal and ext_awal not in self.ALLOWED_EXTENSIONS:
                raise ValueError(
                    "Format ekstensi gambar tidak didukung. Gunakan PNG, JPG, JPEG, WEBP, atau GIF."
                )

        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                img_format = (img.format or "").upper()
                img.verify()
        except (UnidentifiedImageError, OSError, SyntaxError) as exc:
            raise ValueError("File bukan gambar yang valid atau berkas rusak.") from exc

        if img_format not in self.ALLOWED_FORMATS:
            raise ValueError(
                "Format isi gambar tidak didukung. Gunakan PNG, JPG, JPEG, WEBP, atau GIF."
            )
        return self.ALLOWED_FORMATS[img_format]

    def simpan_gambar(
        self,
        source: ImageSource,
        kategori: str = "soal",
        filename: Optional[str] = None,
    ) -> str:
        """Memvalidasi, menyimpan gambar ke folder uploads/<kategori>, dan mengembalikan path relatif."""
        kat = self._validasi_kategori(kategori)
        raw_bytes, nama_asal = self._baca_bytes_dan_nama(source, filename)
        ext = self._validasi_dan_tentukan_ekstensi(raw_bytes, nama_asal)

        target_dir = self.upload_root / kat
        target_dir.mkdir(parents=True, exist_ok=True)

        nama_baru = f"{kat}_{uuid4().hex[:12]}{ext}"
        target_path = (target_dir / nama_baru).resolve()
        target_path.write_bytes(raw_bytes)

        return target_path.relative_to(self.base_dir).as_posix()

    def is_managed_path(self, relative_path: Optional[str]) -> bool:
        """Mengembalikan True jika path relatif berada di dalam direktori upload yang dikelola."""
        if not relative_path or not relative_path.strip():
            return False
        try:
            resolved = self.resolve_path(relative_path)
            resolved.relative_to(self.upload_root)
            return True
        except ValueError:
            return False

    def resolve_path(self, relative_path: str) -> Path:
        """Mengubah path relatif gambar menjadi Path absolut yang aman dari path traversal."""
        bersih = (relative_path or "").strip().lstrip("/\\")
        if not bersih:
            raise ValueError("Path gambar tidak boleh kosong.")
        resolved = (self.base_dir / bersih).resolve()
        try:
            resolved.relative_to(self.base_dir)
        except ValueError as exc:
            raise ValueError("Path gambar berada di luar direktori proyek.") from exc
        return resolved

    def hapus_gambar(self, relative_path: Optional[str]) -> bool:
        """Menghapus file gambar dari folder upload yang dikelola jika ada."""
        if not self.is_managed_path(relative_path):
            return False
        target = self.resolve_path(relative_path or "")
        if target.is_file():
            target.unlink()
            return True
        return False
