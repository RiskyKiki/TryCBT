from __future__ import annotations

from datetime import datetime
from typing import Optional

from dao.jadwal_dao import JadwalDAO
from dao.mapel_dao import MapelDAO
from model.guru import Guru
from model.jadwal_ujian import JadwalUjian
from service.exceptions import (
    AuthorizationError,
    NotFoundError,
    ValidationError,
    tangani_integrity_error,
)


class JadwalService:
    """Service manajemen jadwal pelaksanaan ujian dan token akses."""

    def __init__(
        self,
        jadwal_dao: Optional[JadwalDAO] = None,
        mapel_dao: Optional[MapelDAO] = None,
    ) -> None:
        self._jadwal_dao = jadwal_dao or JadwalDAO()
        self._mapel_dao = mapel_dao or MapelDAO()

    @staticmethod
    def _cek_hak_mapel(id_mapel: int, guru: Optional[Guru]) -> None:
        if guru is not None and guru.id_mapel != id_mapel:
            raise AuthorizationError(
                "Guru hanya dapat mengelola jadwal ujian untuk mata pelajaran yang diampunya."
            )

    def _validasi_jadwal(
        self,
        id_mapel: int,
        nama_ujian: str,
        waktu_mulai: datetime,
        waktu_selesai: datetime,
        durasi_menit: int,
        token: Optional[str],
        id_jadwal: Optional[int] = None,
    ) -> JadwalUjian:
        if self._mapel_dao.find_by_id(id_mapel) is None:
            raise NotFoundError(f"Mata pelajaran dengan ID {id_mapel} tidak ditemukan.")

        nama_bersih = (nama_ujian or "").strip()
        if not nama_bersih:
            raise ValidationError("Nama ujian wajib diisi.")

        if waktu_mulai >= waktu_selesai:
            raise ValidationError("Waktu selesai harus lebih akhir daripada waktu mulai.")

        if int(durasi_menit) <= 0:
            raise ValidationError("Durasi ujian (menit) harus lebih besar dari 0.")

        token_bersih = (token or "").strip().upper()
        if token_bersih and len(token_bersih) > 10:
            raise ValidationError("Panjang token maksimal 10 karakter.")

        jadwal = JadwalUjian(
            id_jadwal=id_jadwal,
            id_mapel=id_mapel,
            nama_ujian=nama_bersih,
            waktu_mulai=waktu_mulai,
            waktu_selesai=waktu_selesai,
            durasi_menit=int(durasi_menit),
            token=token_bersih,
        )
        if not jadwal.token:
            jadwal.generate_token()
        return jadwal

    def daftar_semua_jadwal(self) -> list[JadwalUjian]:
        """Mengambil seluruh jadwal ujian."""
        return self._jadwal_dao.find_all()

    def daftar_jadwal_aktif(self) -> list[JadwalUjian]:
        """Mengambil jadwal ujian yang sedang aktif pada waktu sekarang."""
        return self._jadwal_dao.find_active()

    def cari_jadwal(self, id_jadwal: int) -> JadwalUjian:
        """Mengambil satu jadwal ujian atau melempar NotFoundError."""
        jadwal = self._jadwal_dao.find_by_id(id_jadwal)
        if jadwal is None:
            raise NotFoundError(f"Jadwal ujian dengan ID {id_jadwal} tidak ditemukan.")
        return jadwal

    def tambah_jadwal(
        self,
        id_mapel: int,
        nama_ujian: str,
        waktu_mulai: datetime,
        waktu_selesai: datetime,
        durasi_menit: int,
        token: Optional[str] = None,
        guru: Optional[Guru] = None,
    ) -> JadwalUjian:
        """Membuat jadwal ujian baru beserta token otomatis jika dikosongkan."""
        self._cek_hak_mapel(id_mapel, guru)
        jadwal = self._validasi_jadwal(
            id_mapel=id_mapel,
            nama_ujian=nama_ujian,
            waktu_mulai=waktu_mulai,
            waktu_selesai=waktu_selesai,
            durasi_menit=durasi_menit,
            token=token,
        )
        with tangani_integrity_error(
            "Data jadwal ujian duplikat.",
            "Mata pelajaran jadwal tidak valid.",
        ):
            self._jadwal_dao.insert(jadwal)
        return jadwal

    def ubah_jadwal(
        self,
        id_jadwal: int,
        id_mapel: int,
        nama_ujian: str,
        waktu_mulai: datetime,
        waktu_selesai: datetime,
        durasi_menit: int,
        token: Optional[str] = None,
        guru: Optional[Guru] = None,
    ) -> JadwalUjian:
        """Memperbarui jadwal ujian yang sudah ada."""
        jadwal_lama = self.cari_jadwal(id_jadwal)
        self._cek_hak_mapel(jadwal_lama.id_mapel, guru)
        self._cek_hak_mapel(id_mapel, guru)

        jadwal_baru = self._validasi_jadwal(
            id_mapel=id_mapel,
            nama_ujian=nama_ujian,
            waktu_mulai=waktu_mulai,
            waktu_selesai=waktu_selesai,
            durasi_menit=durasi_menit,
            token=token or jadwal_lama.token,
            id_jadwal=id_jadwal,
        )
        with tangani_integrity_error(
            "Data jadwal ujian duplikat.",
            "Mata pelajaran jadwal tidak valid.",
        ):
            self._jadwal_dao.update(jadwal_baru)
        return jadwal_baru

    def regenerate_token(self, id_jadwal: int, guru: Optional[Guru] = None) -> str:
        """Menghasilkan token baru untuk jadwal ujian tertentu."""
        jadwal = self.cari_jadwal(id_jadwal)
        self._cek_hak_mapel(jadwal.id_mapel, guru)
        token_baru = self._jadwal_dao.generate_token(id_jadwal)
        if token_baru is None:
            raise NotFoundError(f"Jadwal ujian dengan ID {id_jadwal} tidak ditemukan.")
        return token_baru

    def hapus_jadwal(self, id_jadwal: int, guru: Optional[Guru] = None) -> None:
        """Menghapus jadwal ujian."""
        jadwal = self.cari_jadwal(id_jadwal)
        self._cek_hak_mapel(jadwal.id_mapel, guru)
        with tangani_integrity_error(
            "Terjadi konflik saat menghapus jadwal.",
            "Jadwal ujian tidak dapat dihapus karena masih direferensikan data hasil.",
        ):
            if not self._jadwal_dao.delete(id_jadwal):
                raise NotFoundError(f"Jadwal ujian dengan ID {id_jadwal} tidak ditemukan.")
