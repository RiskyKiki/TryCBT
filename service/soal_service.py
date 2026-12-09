from __future__ import annotations

from typing import Optional

from dao.jadwal_dao import JadwalDAO
from dao.mapel_dao import MapelDAO
from dao.soal_dao import SoalDAO
from model.guru import Guru
from model.opsi_jawaban import OpsiJawaban
from model.soal import Soal
from service.exceptions import (
    AuthorizationError,
    NotFoundError,
    ValidationError,
    tangani_integrity_error,
)
from util.media_storage import ImageSource, MediaStorage


class SoalService:
    """Service pengelolaan bank soal beserta validasi jenis soal, gambar, dan kunci jawaban."""

    JENIS_VALID = {"PG", "PG_KOMPLEKS", "BENAR_SALAH"}

    def __init__(
        self,
        soal_dao: Optional[SoalDAO] = None,
        mapel_dao: Optional[MapelDAO] = None,
        media_storage: Optional[MediaStorage] = None,
        jadwal_dao: Optional[JadwalDAO] = None,
    ) -> None:
        self._soal_dao = soal_dao or SoalDAO()
        self._mapel_dao = mapel_dao or MapelDAO()
        self._media_storage = media_storage or MediaStorage()
        self._jadwal_dao = jadwal_dao

    @staticmethod
    def _cek_hak_mapel(id_mapel: int, guru: Optional[Guru]) -> None:
        if guru is not None and guru.id_mapel != id_mapel:
            raise AuthorizationError(
                "Guru hanya dapat mengelola bank soal untuk mata pelajaran yang diampunya."
            )

    def _validasi_path_gambar(self, path_gambar: Optional[str]) -> Optional[str]:
        bersih = path_gambar.strip() if path_gambar and path_gambar.strip() else None
        if not bersih:
            return None
        if not bersih.startswith(("http://", "https://")):
            try:
                self._media_storage.resolve_path(bersih)
            except ValueError as exc:
                raise ValidationError(str(exc)) from exc
        return bersih

    def upload_gambar_soal(
        self,
        source: ImageSource,
        filename: Optional[str] = None,
        guru: Optional[Guru] = None,
        id_mapel: Optional[int] = None,
    ) -> str:
        """Memvalidasi dan mengunggah gambar pertanyaan soal, mengembalikan path relatif."""
        if id_mapel is not None:
            self._cek_hak_mapel(id_mapel, guru)
        try:
            return self._media_storage.simpan_gambar(
                source, kategori="soal", filename=filename
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    def upload_gambar_opsi(
        self,
        source: ImageSource,
        filename: Optional[str] = None,
        guru: Optional[Guru] = None,
        id_mapel: Optional[int] = None,
    ) -> str:
        """Memvalidasi dan mengunggah gambar opsi jawaban, mengembalikan path relatif."""
        if id_mapel is not None:
            self._cek_hak_mapel(id_mapel, guru)
        try:
            return self._media_storage.simpan_gambar(
                source, kategori="opsi", filename=filename
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    def hapus_gambar(self, path_gambar: Optional[str]) -> bool:
        """Menghapus file gambar terkelola yang sudah tidak digunakan."""
        return self._media_storage.hapus_gambar(path_gambar)

    def _validasi_dan_bentuk_soal(
        self,
        id_mapel: int,
        jenis_soal: str,
        pertanyaan: str,
        bobot: float,
        opsi_list: list[OpsiJawaban],
        pembahasan: Optional[str],
        id_soal: Optional[int] = None,
        gambar_soal: Optional[str] = None,
        id_jadwal: Optional[int] = None,
    ) -> Soal:
        if self._mapel_dao.find_by_id(id_mapel) is None:
            raise NotFoundError(f"Mata pelajaran dengan ID {id_mapel} tidak ditemukan.")

        if id_jadwal is not None and self._jadwal_dao is not None:
            jadwal = self._jadwal_dao.find_by_id(id_jadwal)
            if jadwal is None:
                raise NotFoundError(f"Jadwal ujian dengan ID {id_jadwal} tidak ditemukan.")
            if jadwal.id_mapel != id_mapel:
                raise ValidationError(
                    "Jadwal ujian yang dipilih tidak sesuai dengan mata pelajaran soal."
                )

        jenis = (jenis_soal or "").strip().upper()
        if jenis not in self.JENIS_VALID:
            raise ValidationError(
                f"Jenis soal tidak valid. Pilih salah satu: {', '.join(sorted(self.JENIS_VALID))}."
            )

        pertanyaan_bersih = (pertanyaan or "").strip()
        gambar_soal_bersih = self._validasi_path_gambar(gambar_soal)
        if not pertanyaan_bersih and not gambar_soal_bersih:
            raise ValidationError("Teks pertanyaan atau gambar soal wajib diisi.")

        if float(bobot) <= 0:
            raise ValidationError("Bobot soal harus lebih besar dari 0.")

        if not opsi_list or len(opsi_list) < 2:
            raise ValidationError("Soal wajib memiliki minimal 2 opsi jawaban.")

        if jenis == "BENAR_SALAH" and len(opsi_list) != 2:
            raise ValidationError("Soal BENAR_SALAH wajib memiliki tepat 2 opsi jawaban.")

        label_terlihat: set[str] = set()
        opsi_bersih: list[OpsiJawaban] = []
        jumlah_kunci = 0

        for opsi in opsi_list:
            label = (opsi.label_opsi or "").strip().upper()
            teks = (opsi.teks_opsi or "").strip()
            gambar_opsi = self._validasi_path_gambar(opsi.gambar_opsi)
            if not label or (not teks and not gambar_opsi):
                raise ValidationError(
                    "Setiap opsi wajib memiliki label serta teks atau gambar jawaban."
                )
            if label in label_terlihat:
                raise ValidationError(f"Label opsi '{label}' duplikat.")
            label_terlihat.add(label)

            is_kunci = bool(opsi.is_kunci)
            if is_kunci:
                jumlah_kunci += 1

            opsi_bersih.append(
                OpsiJawaban(
                    id_soal=id_soal,
                    label_opsi=label,
                    teks_opsi=teks,
                    is_kunci=is_kunci,
                    gambar_opsi=gambar_opsi,
                )
            )

        if jenis in {"PG", "BENAR_SALAH"} and jumlah_kunci != 1:
            raise ValidationError(f"Soal {jenis} wajib memiliki tepat 1 kunci jawaban.")
        if jenis == "PG_KOMPLEKS" and jumlah_kunci < 2:
            raise ValidationError("Soal PG_KOMPLEKS wajib memiliki minimal 2 kunci jawaban.")

        return Soal(
            id_soal=id_soal,
            id_mapel=id_mapel,
            jenis_soal=jenis,
            pertanyaan=pertanyaan_bersih,
            bobot=float(bobot),
            pembahasan=(pembahasan.strip() if pembahasan else None),
            opsi_jawaban=opsi_bersih,
            gambar_soal=gambar_soal_bersih,
            id_jadwal=id_jadwal,
        )

    def daftar_soal_by_mapel(self, id_mapel: int, guru: Optional[Guru] = None) -> list[Soal]:
        """Mengambil seluruh butir soal beserta opsi pada suatu mata pelajaran."""
        self._cek_hak_mapel(id_mapel, guru)
        return self._soal_dao.find_by_mapel(id_mapel)

    def daftar_soal_by_jadwal(
        self, id_jadwal: int, id_mapel: int, guru: Optional[Guru] = None
    ) -> list[Soal]:
        """Mengambil butir soal khusus milik satu jadwal ujian pada mata pelajaran terkait."""
        self._cek_hak_mapel(id_mapel, guru)
        if hasattr(self._soal_dao, "find_by_jadwal"):
            return [
                s for s in self._soal_dao.find_by_jadwal(id_jadwal) if s.id_mapel == id_mapel
            ]
        return [
            s for s in self._soal_dao.find_by_mapel(id_mapel) if s.id_jadwal == id_jadwal
        ]

    def cari_soal(self, id_soal: int) -> Soal:
        """Mengambil satu butir soal berdasarkan ID atau melempar NotFoundError."""
        soal = self._soal_dao.find_by_id(id_soal)
        if soal is None:
            raise NotFoundError(f"Soal dengan ID {id_soal} tidak ditemukan.")
        return soal

    def tambah_soal(
        self,
        id_mapel: int,
        jenis_soal: str,
        pertanyaan: str,
        bobot: float,
        opsi_list: list[OpsiJawaban],
        pembahasan: Optional[str] = None,
        guru: Optional[Guru] = None,
        gambar_soal: Optional[str] = None,
        file_gambar_soal: Optional[ImageSource] = None,
        nama_file_gambar: Optional[str] = None,
        id_jadwal: Optional[int] = None,
    ) -> Soal:
        """Memvalidasi dan menyimpan butir soal baru beserta gambar dan opsinya."""
        self._cek_hak_mapel(id_mapel, guru)
        uploaded_baru: Optional[str] = None
        gambar_final = gambar_soal
        if file_gambar_soal is not None:
            uploaded_baru = self.upload_gambar_soal(
                file_gambar_soal, filename=nama_file_gambar, guru=guru, id_mapel=id_mapel
            )
            gambar_final = uploaded_baru

        try:
            soal = self._validasi_dan_bentuk_soal(
                id_mapel=id_mapel,
                jenis_soal=jenis_soal,
                pertanyaan=pertanyaan,
                bobot=bobot,
                opsi_list=opsi_list,
                pembahasan=pembahasan,
                gambar_soal=gambar_final,
                id_jadwal=id_jadwal,
            )
            with tangani_integrity_error(
                "Terjadi duplikasi data soal.",
                "Mata pelajaran soal tidak valid.",
            ):
                self._soal_dao.insert(soal)
            return soal
        except Exception:
            if uploaded_baru:
                self._media_storage.hapus_gambar(uploaded_baru)
            raise

    def ubah_soal(
        self,
        id_soal: int,
        id_mapel: int,
        jenis_soal: str,
        pertanyaan: str,
        bobot: float,
        opsi_list: list[OpsiJawaban],
        pembahasan: Optional[str] = None,
        guru: Optional[Guru] = None,
        gambar_soal: Optional[str] = None,
        file_gambar_soal: Optional[ImageSource] = None,
        nama_file_gambar: Optional[str] = None,
        hapus_gambar_soal: bool = False,
        id_jadwal: Optional[int] = None,
    ) -> Soal:
        """Memperbarui butir soal beserta gambar dan opsi jawabannya."""
        soal_lama = self.cari_soal(id_soal)
        self._cek_hak_mapel(soal_lama.id_mapel, guru)
        self._cek_hak_mapel(id_mapel, guru)

        uploaded_baru: Optional[str] = None
        if file_gambar_soal is not None:
            uploaded_baru = self.upload_gambar_soal(
                file_gambar_soal, filename=nama_file_gambar, guru=guru, id_mapel=id_mapel
            )
            gambar_final: Optional[str] = uploaded_baru
        elif hapus_gambar_soal:
            gambar_final = None
        elif gambar_soal is not None:
            gambar_final = gambar_soal
        else:
            gambar_final = soal_lama.gambar_soal

        try:
            soal_baru = self._validasi_dan_bentuk_soal(
                id_mapel=id_mapel,
                jenis_soal=jenis_soal,
                pertanyaan=pertanyaan,
                bobot=bobot,
                opsi_list=opsi_list,
                pembahasan=pembahasan,
                id_soal=id_soal,
                gambar_soal=gambar_final,
                id_jadwal=id_jadwal,
            )
            with tangani_integrity_error(
                "Terjadi duplikasi data soal.",
                "Mata pelajaran soal tidak valid.",
            ):
                self._soal_dao.update(soal_baru)
        except Exception:
            if uploaded_baru:
                self._media_storage.hapus_gambar(uploaded_baru)
            raise

        # Bersihkan file gambar lama yang tidak lagi dipakai oleh soal/opsi terbaru
        gambar_baru_set = {
            p
            for p in [soal_baru.gambar_soal, *(o.gambar_opsi for o in soal_baru.opsi_jawaban)]
            if p
        }
        gambar_lama_set = {
            p
            for p in [soal_lama.gambar_soal, *(o.gambar_opsi for o in soal_lama.opsi_jawaban)]
            if p
        }
        for path_usang in gambar_lama_set - gambar_baru_set:
            self._media_storage.hapus_gambar(path_usang)

        return soal_baru

    def hapus_soal(self, id_soal: int, guru: Optional[Guru] = None) -> None:
        """Menghapus soal jika belum pernah digunakan pada jawaban siswa."""
        soal = self.cari_soal(id_soal)
        self._cek_hak_mapel(soal.id_mapel, guru)
        with tangani_integrity_error(
            "Terjadi konflik saat menghapus soal.",
            "Soal tidak dapat dihapus karena sudah pernah dikerjakan siswa.",
        ):
            if not self._soal_dao.delete(id_soal):
                raise NotFoundError(f"Soal dengan ID {id_soal} tidak ditemukan.")

        for path_gambar in [soal.gambar_soal, *(o.gambar_opsi for o in soal.opsi_jawaban)]:
            if path_gambar:
                self._media_storage.hapus_gambar(path_gambar)
