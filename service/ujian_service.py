from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from dao.hasil_ujian_dao import HasilUjianDAO
from dao.jadwal_dao import JadwalDAO
from dao.mapel_dao import MapelDAO
from dao.siswa_dao import SiswaDAO
from dao.soal_dao import SoalDAO
from model.hasil_ujian import HasilUjian
from model.jadwal_ujian import JadwalUjian
from model.jawaban_siswa import JawabanSiswa
from model.soal import Soal
from service.exceptions import (
    AuthorizationError,
    ExamSessionError,
    NotFoundError,
    ValidationError,
    tangani_integrity_error,
)


class UjianService:
    """Service alur pelaksanaan ujian CBT dan riwayat nilai siswa."""

    def __init__(
        self,
        jadwal_dao: Optional[JadwalDAO] = None,
        mapel_dao: Optional[MapelDAO] = None,
        soal_dao: Optional[SoalDAO] = None,
        hasil_dao: Optional[HasilUjianDAO] = None,
        siswa_dao: Optional[SiswaDAO] = None,
    ) -> None:
        self._jadwal_dao = jadwal_dao or JadwalDAO()
        self._mapel_dao = mapel_dao or MapelDAO()
        self._soal_dao = soal_dao or SoalDAO()
        self._hasil_dao = hasil_dao or HasilUjianDAO()
        self._siswa_dao = siswa_dao or SiswaDAO()

    def daftar_ujian_aktif(self, id_siswa: Optional[int] = None) -> list[dict]:
        """Mengambil daftar jadwal ujian aktif beserta info mapel dan status pengerjaan."""
        jadwal_aktif = self._jadwal_dao.find_active()
        mapel_map = {
            m.id_mapel: m for m in self._mapel_dao.find_all() if m.id_mapel is not None
        }

        daftar: list[dict] = []
        for jadwal in jadwal_aktif:
            mapel = mapel_map.get(jadwal.id_mapel)
            sudah = (
                self._hasil_dao.sudah_mengerjakan(jadwal.id_jadwal, id_siswa)
                if (id_siswa is not None and jadwal.id_jadwal is not None)
                else False
            )
            daftar.append(
                {
                    "jadwal": jadwal,
                    "mapel": mapel,
                    "id_jadwal": jadwal.id_jadwal,
                    "nama_ujian": jadwal.nama_ujian,
                    "nama_mapel": mapel.nama_mapel if mapel else "-",
                    "kode_mapel": mapel.kode_mapel if mapel else "-",
                    "kkm": mapel.kkm if mapel else 75.0,
                    "durasi_menit": jadwal.durasi_menit,
                    "waktu_mulai": jadwal.waktu_mulai,
                    "waktu_selesai": jadwal.waktu_selesai,
                    "sudah_mengerjakan": sudah,
                }
            )
        return daftar

    def _muat_soal_untuk_jadwal(self, jadwal: JadwalUjian) -> list[Soal]:
        """Memuat soal khusus milik jadwal terkait, atau soal umum mapel jika belum ada soal khusus."""
        if jadwal.id_jadwal is not None and hasattr(self._soal_dao, "find_by_jadwal"):
            khusus = [
                s for s in self._soal_dao.find_by_jadwal(jadwal.id_jadwal)
                if s.id_mapel == jadwal.id_mapel
            ]
            if khusus:
                return khusus
            if hasattr(self._soal_dao, "find_by_mapel_unassigned"):
                return self._soal_dao.find_by_mapel_unassigned(jadwal.id_mapel)

        semua = self._soal_dao.find_by_mapel(jadwal.id_mapel)
        khusus = [s for s in semua if s.id_jadwal == jadwal.id_jadwal]
        return khusus if khusus else [s for s in semua if s.id_jadwal is None]

    def _validasi_sesi_dan_muat_soal(
        self,
        id_jadwal: int,
        id_siswa: int,
        token_input: Optional[str] = None,
        wajib_token: bool = False,
    ) -> dict:
        """Memvalidasi status siswa, jadwal aktif, opsional token, lalu memuat soal ujian."""
        if self._siswa_dao.find_by_id(id_siswa) is None:
            raise NotFoundError(f"Siswa dengan ID {id_siswa} tidak ditemukan.")

        jadwal = self._jadwal_dao.find_by_id(id_jadwal)
        if jadwal is None:
            raise NotFoundError(f"Jadwal ujian dengan ID {id_jadwal} tidak ditemukan.")

        if self._hasil_dao.sudah_mengerjakan(id_jadwal, id_siswa):
            raise ExamSessionError("Anda sudah menyelesaikan ujian pada jadwal ini.")

        if not jadwal.is_aktif():
            raise ExamSessionError("Jadwal ujian sedang tidak aktif atau sudah berakhir.")

        if wajib_token:
            if not (token_input or "").strip():
                raise ValidationError("Token ujian wajib diisi.")
            if not jadwal.validasi_token(token_input or ""):
                raise ExamSessionError("Token ujian yang Anda masukkan salah.")

        mapel = self._mapel_dao.find_by_id(jadwal.id_mapel)
        if mapel is None:
            raise NotFoundError(f"Mata pelajaran untuk jadwal {id_jadwal} tidak ditemukan.")

        daftar_soal = self._muat_soal_untuk_jadwal(jadwal)
        if not daftar_soal:
            raise ExamSessionError("Belum ada butir soal untuk ujian ini.")

        return {
            "jadwal": jadwal,
            "mapel": mapel,
            "daftar_soal": daftar_soal,
        }

    def mulai_ujian(self, id_jadwal: int, id_siswa: int, token_input: str) -> dict:
        """Memvalidasi sesi ujian dan token, lalu memuat seluruh soal untuk dikerjakan siswa."""
        return self._validasi_sesi_dan_muat_soal(
            id_jadwal=id_jadwal,
            id_siswa=id_siswa,
            token_input=token_input,
            wajib_token=True,
        )

    def muat_sesi_ujian(self, id_jadwal: int, id_siswa: int) -> dict:
        """Memuat ulang sesi ujian yang sudah terverifikasi tanpa validasi ulang token."""
        return self._validasi_sesi_dan_muat_soal(
            id_jadwal=id_jadwal,
            id_siswa=id_siswa,
            wajib_token=False,
        )

    def submit_ujian(
        self,
        id_jadwal: int,
        id_siswa: int,
        jawaban_map: dict[int, str],
        waktu_selesai: Optional[datetime] = None,
        grace_seconds: int = 120,
    ) -> HasilUjian:
        """Mengevaluasi jawaban siswa, menghitung nilai akhir, dan menyimpannya ke database."""
        if self._siswa_dao.find_by_id(id_siswa) is None:
            raise NotFoundError(f"Siswa dengan ID {id_siswa} tidak ditemukan.")

        jadwal = self._jadwal_dao.find_by_id(id_jadwal)
        if jadwal is None:
            raise NotFoundError(f"Jadwal ujian dengan ID {id_jadwal} tidak ditemukan.")

        if self._hasil_dao.sudah_mengerjakan(id_jadwal, id_siswa):
            raise ExamSessionError("Hasil ujian untuk jadwal ini sudah pernah disimpan.")

        waktu_simpan = waktu_selesai or datetime.now()
        if jadwal.waktu_selesai is not None and waktu_simpan > jadwal.waktu_selesai + timedelta(
            seconds=max(0, int(grace_seconds))
        ):
            raise ExamSessionError(
                "Waktu jadwal ujian telah berakhir sehingga jawaban tidak dapat dikumpulkan."
            )

        mapel = self._mapel_dao.find_by_id(jadwal.id_mapel)
        if mapel is None:
            raise NotFoundError(f"Mata pelajaran untuk jadwal {id_jadwal} tidak ditemukan.")

        daftar_soal = self._muat_soal_untuk_jadwal(jadwal)
        if not daftar_soal:
            raise ExamSessionError("Soal ujian tidak ditemukan saat proses penilaian.")
        hasil = HasilUjian(
            id_jadwal=id_jadwal,
            id_siswa=id_siswa,
            status_ujian="SELESAI",
            waktu_selesai=waktu_simpan,
        )

        for soal in daftar_soal:
            if soal.id_soal is None:
                continue
            raw_jawaban = jawaban_map.get(soal.id_soal, "")
            jawaban_bersih = (raw_jawaban or "").strip()
            detail = JawabanSiswa(
                id_soal=soal.id_soal,
                jawaban_siswa=jawaban_bersih or None,
                waktu_dijawab=waktu_simpan,
                soal=soal,
            )
            hasil.simpan_jawaban(detail)

        hasil.hitung_nilai(kkm=mapel.kkm)

        with tangani_integrity_error(
            "Hasil ujian untuk siswa dan jadwal ini sudah tercatat.",
            "Referensi siswa, jadwal, atau soal tidak valid.",
        ):
            self._hasil_dao.insert(hasil)

        return hasil

    def lihat_riwayat_nilai(self, id_siswa: int) -> list[dict]:
        """Mengambil seluruh riwayat hasil ujian seorang siswa lengkap dengan info jadwal."""
        if self._siswa_dao.find_by_id(id_siswa) is None:
            raise NotFoundError(f"Siswa dengan ID {id_siswa} tidak ditemukan.")

        jadwal_map = {
            j.id_jadwal: j for j in self._jadwal_dao.find_all() if j.id_jadwal is not None
        }
        mapel_map = {
            m.id_mapel: m for m in self._mapel_dao.find_all() if m.id_mapel is not None
        }

        riwayat: list[dict] = []
        for hasil in self._hasil_dao.find_by_siswa(id_siswa):
            jadwal = jadwal_map.get(hasil.id_jadwal)
            mapel = mapel_map.get(jadwal.id_mapel) if jadwal else None
            ringkasan = hasil.get_ringkasan()
            ringkasan.update(
                {
                    "nama_ujian": jadwal.nama_ujian if jadwal else f"Jadwal #{hasil.id_jadwal}",
                    "kode_mapel": mapel.kode_mapel if mapel else "-",
                    "nama_mapel": mapel.nama_mapel if mapel else "-",
                    "kkm": mapel.kkm if mapel else 75.0,
                    "jumlah_soal": len(hasil.daftar_jawaban),
                    "hasil": hasil,
                }
            )
            riwayat.append(ringkasan)
        return riwayat

    def lihat_detail_hasil(
        self,
        id_hasil: int,
        id_siswa_pemilik: Optional[int] = None,
    ) -> dict:
        """Mengambil detail hasil ujian beserta rincian soal, jawaban siswa, dan pembahasan."""
        semua_hasil = (
            self._hasil_dao.find_by_siswa(id_siswa_pemilik)
            if id_siswa_pemilik is not None
            else self._hasil_dao.find_all()
        )
        hasil = next((h for h in semua_hasil if h.id_hasil == id_hasil), None)
        if hasil is None:
            if id_siswa_pemilik is not None:
                hasil_lain = next(
                    (h for h in self._hasil_dao.find_all() if h.id_hasil == id_hasil),
                    None,
                )
                if hasil_lain is not None:
                    raise AuthorizationError("Anda tidak memiliki akses ke hasil ujian ini.")
            raise NotFoundError(f"Hasil ujian dengan ID {id_hasil} tidak ditemukan.")

        jadwal = self._jadwal_dao.find_by_id(hasil.id_jadwal)
        mapel = self._mapel_dao.find_by_id(jadwal.id_mapel) if jadwal else None
        soal_map = (
            {
                s.id_soal: s
                for s in self._soal_dao.find_by_mapel(jadwal.id_mapel)
                if s.id_soal is not None
            }
            if jadwal
            else {}
        )

        rincian_jawaban: list[dict] = []
        for item in hasil.daftar_jawaban:
            soal = soal_map.get(item.id_soal)
            kunci_labels = (
                sorted(
                    o.label_opsi.strip().upper()
                    for o in soal.opsi_jawaban
                    if o.is_benar()
                )
                if soal
                else []
            )
            rincian_jawaban.append(
                {
                    "id_soal": item.id_soal,
                    "pertanyaan": soal.pertanyaan if soal else f"Soal #{item.id_soal}",
                    "gambar_soal": soal.gambar_soal if soal else None,
                    "jenis_soal": soal.jenis_soal if soal else "-",
                    "jawaban_siswa": item.jawaban_siswa or "-",
                    "kunci_jawaban": ", ".join(kunci_labels) if kunci_labels else "-",
                    "is_benar": item.is_benar,
                    "skor_diperoleh": item.skor_diperoleh,
                    "bobot": soal.bobot if soal else 0.0,
                    "pembahasan": soal.pembahasan if soal else None,
                }
            )

        return {
            "hasil": hasil,
            "jadwal": jadwal,
            "mapel": mapel,
            "rincian_jawaban": rincian_jawaban,
        }
