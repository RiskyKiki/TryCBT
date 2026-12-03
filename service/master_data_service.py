from __future__ import annotations

from typing import Optional

from dao.guru_dao import GuruDAO
from dao.mapel_dao import MapelDAO
from dao.siswa_dao import SiswaDAO
from model.guru import Guru
from model.mata_pelajaran import MataPelajaran
from model.siswa import Siswa
from service.exceptions import NotFoundError, ValidationError, tangani_integrity_error


class MasterDataService:
    """Service manajemen data master (Siswa, Guru, dan Mata Pelajaran)."""

    def __init__(
        self,
        siswa_dao: Optional[SiswaDAO] = None,
        guru_dao: Optional[GuruDAO] = None,
        mapel_dao: Optional[MapelDAO] = None,
    ) -> None:
        self._siswa_dao = siswa_dao or SiswaDAO()
        self._guru_dao = guru_dao or GuruDAO()
        self._mapel_dao = mapel_dao or MapelDAO()

    @staticmethod
    def _wajib_teks(nilai: str, nama_field: str) -> str:
        bersih = (nilai or "").strip()
        if not bersih:
            raise ValidationError(f"{nama_field} wajib diisi.")
        return bersih

    # ------------------------------------------------------------------
    # Manajemen Siswa
    # ------------------------------------------------------------------
    def daftar_siswa(self) -> list[Siswa]:
        """Mengembalikan seluruh data siswa."""
        return self._siswa_dao.find_all()

    def cari_siswa(self, id_siswa: int) -> Siswa:
        """Mengambil data siswa berdasarkan ID atau melempar NotFoundError."""
        siswa = self._siswa_dao.find_by_id(id_siswa)
        if siswa is None:
            raise NotFoundError(f"Siswa dengan ID {id_siswa} tidak ditemukan.")
        return siswa

    def tambah_siswa(
        self,
        nama: str,
        nis: str,
        kelas: str,
        password: str,
        username: Optional[str] = None,
        is_active: bool = True,
    ) -> Siswa:
        """Menvalidasi dan menambahkan akun siswa baru."""
        nama_bersih = self._wajib_teks(nama, "Nama siswa")
        nis_bersih = self._wajib_teks(nis, "NIS")
        kelas_bersih = self._wajib_teks(kelas, "Kelas")
        if not password:
            raise ValidationError("Password siswa wajib diisi.")

        username_bersih = (username or nis_bersih).strip()
        siswa = Siswa(
            username=username_bersih,
            nama=nama_bersih,
            nis=nis_bersih,
            kelas=kelas_bersih,
            is_active=is_active,
        )
        with tangani_integrity_error(
            "Username atau NIS siswa sudah terdaftar.",
            "Gagal menyimpan data siswa karena relasi tidak valid.",
        ):
            self._siswa_dao.insert(siswa, plain_password=password)
        return siswa

    def ubah_siswa(
        self,
        id_siswa: int,
        nama: str,
        nis: str,
        kelas: str,
        username: Optional[str] = None,
        password_baru: Optional[str] = None,
        is_active: bool = True,
    ) -> Siswa:
        """Memperbarui data siswa yang sudah ada."""
        siswa = self.cari_siswa(id_siswa)
        siswa.nama = self._wajib_teks(nama, "Nama siswa")
        siswa.nis = self._wajib_teks(nis, "NIS")
        siswa.kelas = self._wajib_teks(kelas, "Kelas")
        siswa.username = (username or siswa.username or siswa.nis).strip()
        siswa.is_active = bool(is_active)

        with tangani_integrity_error(
            "Username atau NIS siswa sudah digunakan oleh akun lain.",
            "Gagal memperbarui data siswa.",
        ):
            self._siswa_dao.update(siswa, plain_password=password_baru or None)
        return siswa

    def hapus_siswa(self, id_siswa: int) -> None:
        """Menghapus data siswa beserta riwayat terkait."""
        self.cari_siswa(id_siswa)
        with tangani_integrity_error(
            "Terjadi konflik data saat menghapus siswa.",
            "Data siswa masih terhubung dengan entitas lain.",
        ):
            if not self._siswa_dao.delete(id_siswa):
                raise NotFoundError(f"Siswa dengan ID {id_siswa} tidak ditemukan.")

    # ------------------------------------------------------------------
    # Manajemen Guru
    # ------------------------------------------------------------------
    def daftar_guru(self) -> list[Guru]:
        """Mengembalikan seluruh data guru."""
        return self._guru_dao.find_all()

    def cari_guru(self, id_guru: int) -> Guru:
        """Mengambil data guru berdasarkan ID atau melempar NotFoundError."""
        guru = self._guru_dao.find_by_id(id_guru)
        if guru is None:
            raise NotFoundError(f"Guru dengan ID {id_guru} tidak ditemukan.")
        return guru

    def tambah_guru(
        self,
        nama: str,
        nip: str,
        id_mapel: int,
        password: str,
        username: Optional[str] = None,
        is_active: bool = True,
    ) -> Guru:
        """Memvalidasi dan menambahkan akun guru pengampu mata pelajaran."""
        nama_bersih = self._wajib_teks(nama, "Nama guru")
        nip_bersih = self._wajib_teks(nip, "NIP")
        if not password:
            raise ValidationError("Password guru wajib diisi.")
        self.cari_mapel(id_mapel)

        username_bersih = (username or nip_bersih).strip()
        guru = Guru(
            username=username_bersih,
            nama=nama_bersih,
            nip=nip_bersih,
            id_mapel=id_mapel,
            is_active=is_active,
        )
        with tangani_integrity_error(
            "Username atau NIP guru sudah terdaftar.",
            "Mata pelajaran yang dipilih tidak valid.",
        ):
            self._guru_dao.insert(guru, plain_password=password)
        return guru

    def ubah_guru(
        self,
        id_guru: int,
        nama: str,
        nip: str,
        id_mapel: int,
        username: Optional[str] = None,
        password_baru: Optional[str] = None,
        is_active: bool = True,
    ) -> Guru:
        """Memperbarui data guru yang sudah ada."""
        guru = self.cari_guru(id_guru)
        self.cari_mapel(id_mapel)

        guru.nama = self._wajib_teks(nama, "Nama guru")
        guru.nip = self._wajib_teks(nip, "NIP")
        guru.id_mapel = id_mapel
        guru.username = (username or guru.username or guru.nip).strip()
        guru.is_active = bool(is_active)

        with tangani_integrity_error(
            "Username atau NIP guru sudah digunakan oleh akun lain.",
            "Mata pelajaran yang dipilih tidak valid.",
        ):
            self._guru_dao.update(guru, plain_password=password_baru or None)
        return guru

    def hapus_guru(self, id_guru: int) -> None:
        """Menghapus akun guru berdasarkan ID."""
        self.cari_guru(id_guru)
        with tangani_integrity_error(
            "Terjadi konflik data saat menghapus guru.",
            "Data guru tidak dapat dihapus karena masih berelasi.",
        ):
            if not self._guru_dao.delete(id_guru):
                raise NotFoundError(f"Guru dengan ID {id_guru} tidak ditemukan.")

    # ------------------------------------------------------------------
    # Manajemen Mata Pelajaran
    # ------------------------------------------------------------------
    def daftar_mapel(self) -> list[MataPelajaran]:
        """Mengembalikan seluruh mata pelajaran."""
        return self._mapel_dao.find_all()

    def cari_mapel(self, id_mapel: int) -> MataPelajaran:
        """Mengambil satu mata pelajaran berdasarkan ID atau melempar NotFoundError."""
        mapel = self._mapel_dao.find_by_id(id_mapel)
        if mapel is None:
            raise NotFoundError(f"Mata pelajaran dengan ID {id_mapel} tidak ditemukan.")
        return mapel

    def tambah_mapel(self, kode_mapel: str, nama_mapel: str, kkm: float = 75.0) -> MataPelajaran:
        """Menambahkan mata pelajaran baru dengan validasi KKM (0-100)."""
        kode_bersih = self._wajib_teks(kode_mapel, "Kode mapel")
        nama_bersih = self._wajib_teks(nama_mapel, "Nama mapel")
        mapel = MataPelajaran(kode_mapel=kode_bersih, nama_mapel=nama_bersih)
        try:
            mapel.update_kkm(float(kkm))
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        with tangani_integrity_error(
            f"Kode mata pelajaran '{kode_bersih}' sudah terdaftar.",
            "Gagal menyimpan mata pelajaran.",
        ):
            self._mapel_dao.insert(mapel)
        return mapel

    def ubah_mapel(
        self,
        id_mapel: int,
        kode_mapel: str,
        nama_mapel: str,
        kkm: float,
    ) -> MataPelajaran:
        """Memperbarui data mata pelajaran."""
        mapel = self.cari_mapel(id_mapel)
        mapel.kode_mapel = self._wajib_teks(kode_mapel, "Kode mapel")
        mapel.nama_mapel = self._wajib_teks(nama_mapel, "Nama mapel")
        try:
            mapel.update_kkm(float(kkm))
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        with tangani_integrity_error(
            f"Kode mata pelajaran '{mapel.kode_mapel}' sudah digunakan.",
            "Gagal memperbarui mata pelajaran.",
        ):
            self._mapel_dao.update(mapel)
        return mapel

    def hapus_mapel(self, id_mapel: int) -> None:
        """Menghapus mata pelajaran bila tidak lagi direferensikan guru/jadwal."""
        self.cari_mapel(id_mapel)
        with tangani_integrity_error(
            "Terjadi konflik saat menghapus mata pelajaran.",
            "Mata pelajaran tidak dapat dihapus karena masih digunakan oleh guru atau jadwal ujian.",
        ):
            if not self._mapel_dao.delete(id_mapel):
                raise NotFoundError(f"Mata pelajaran dengan ID {id_mapel} tidak ditemukan.")
