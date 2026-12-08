from __future__ import annotations

from typing import Optional

from dao.hasil_ujian_dao import HasilUjianDAO
from dao.jadwal_dao import JadwalDAO
from dao.mapel_dao import MapelDAO
from dao.siswa_dao import SiswaDAO
from report.laporan_nilai_pdf import LaporanNilaiPDF
from service.exceptions import NotFoundError, ServiceError, ValidationError


class LaporanService:
    """Service agregasi nilai hasil ujian dan pembuatan laporan PDF."""

    def __init__(
        self,
        hasil_dao: Optional[HasilUjianDAO] = None,
        siswa_dao: Optional[SiswaDAO] = None,
        jadwal_dao: Optional[JadwalDAO] = None,
        mapel_dao: Optional[MapelDAO] = None,
    ) -> None:
        self._hasil_dao = hasil_dao or HasilUjianDAO()
        self._siswa_dao = siswa_dao or SiswaDAO()
        self._jadwal_dao = jadwal_dao or JadwalDAO()
        self._mapel_dao = mapel_dao or MapelDAO()

    def ambil_data_nilai(
        self,
        id_jadwal: Optional[int] = None,
        id_siswa: Optional[int] = None,
        id_mapel: Optional[int] = None,
        kelas: Optional[str] = None,
    ) -> list[dict]:
        """Mengambil rekap nilai hasil ujian yang diperkaya info siswa, jadwal, dan mapel."""
        if id_siswa is not None and self._siswa_dao.find_by_id(id_siswa) is None:
            raise NotFoundError(f"Siswa dengan ID {id_siswa} tidak ditemukan.")
        if id_jadwal is not None and self._jadwal_dao.find_by_id(id_jadwal) is None:
            raise NotFoundError(f"Jadwal ujian dengan ID {id_jadwal} tidak ditemukan.")
        if id_mapel is not None and self._mapel_dao.find_by_id(id_mapel) is None:
            raise NotFoundError(f"Mata pelajaran dengan ID {id_mapel} tidak ditemukan.")

        if id_siswa is not None:
            daftar_hasil = self._hasil_dao.find_by_siswa(id_siswa)
            if id_jadwal is not None:
                daftar_hasil = [h for h in daftar_hasil if h.id_jadwal == id_jadwal]
        elif id_jadwal is not None:
            daftar_hasil = self._hasil_dao.find_by_jadwal(id_jadwal)
        else:
            daftar_hasil = self._hasil_dao.find_all()

        siswa_map = {
            s.id_user: s for s in self._siswa_dao.find_all() if s.id_user is not None
        }
        jadwal_map = {
            j.id_jadwal: j for j in self._jadwal_dao.find_all() if j.id_jadwal is not None
        }
        mapel_map = {
            m.id_mapel: m for m in self._mapel_dao.find_all() if m.id_mapel is not None
        }

        kelas_bersih = (kelas or "").strip().lower()

        hasil_laporan: list[dict] = []
        for hasil in daftar_hasil:
            jadwal = jadwal_map.get(hasil.id_jadwal)
            if id_mapel is not None and (jadwal is None or jadwal.id_mapel != id_mapel):
                continue
            siswa = siswa_map.get(hasil.id_siswa)
            kelas_siswa = (siswa.kelas if siswa else "-").strip()
            if kelas_bersih and kelas_siswa.lower() != kelas_bersih:
                continue
            ringkasan = hasil.get_ringkasan()
            mapel = mapel_map.get(jadwal.id_mapel) if jadwal else None
            ringkasan.update(
                {
                    "id_mapel": jadwal.id_mapel if jadwal else None,
                    "nis": siswa.nis if siswa else "-",
                    "nama_siswa": siswa.nama if siswa else f"Siswa #{hasil.id_siswa}",
                    "kelas": kelas_siswa if siswa else "-",
                    "nama_ujian": jadwal.nama_ujian if jadwal else f"Jadwal #{hasil.id_jadwal}",
                    "nama_mapel": mapel.nama_mapel if mapel else "-",
                }
            )
            hasil_laporan.append(ringkasan)

        hasil_laporan.sort(
            key=lambda item: (
                str(item.get("kelas", "")),
                str(item.get("nama_siswa", "")),
                str(item.get("nis", "")),
            )
        )
        return hasil_laporan

    def cetak_laporan_pdf(
        self,
        path: str,
        id_jadwal: Optional[int] = None,
        id_siswa: Optional[int] = None,
        judul: Optional[str] = None,
        subjudul: Optional[str] = None,
        id_mapel: Optional[int] = None,
        kelas: Optional[str] = None,
    ) -> str:
        """Membuat file PDF laporan nilai hasil ujian berdasarkan filter yang dipilih."""
        path_bersih = (path or "").strip()
        if not path_bersih:
            raise ValidationError("Path tujuan file PDF wajib diisi.")

        data = self.ambil_data_nilai(
            id_jadwal=id_jadwal,
            id_siswa=id_siswa,
            id_mapel=id_mapel,
            kelas=kelas,
        )

        judul_final = judul or "Laporan Nilai Hasil Ujian Berdasarkan Siswa"
        subjudul_final = subjudul
        if subjudul_final is None:
            bagian: list[str] = []
            if id_siswa is not None:
                siswa = self._siswa_dao.find_by_id(id_siswa)
                bagian.append(f"Siswa: {siswa.nama} ({siswa.nis})" if siswa else f"ID Siswa: {id_siswa}")
            if id_mapel is not None:
                mapel = self._mapel_dao.find_by_id(id_mapel)
                bagian.append(f"Mapel: {mapel.nama_mapel}" if mapel else f"ID Mapel: {id_mapel}")
            if id_jadwal is not None:
                jadwal = self._jadwal_dao.find_by_id(id_jadwal)
                bagian.append(f"Ujian: {jadwal.nama_ujian}" if jadwal else f"ID Jadwal: {id_jadwal}")
            if kelas and kelas.strip():
                bagian.append(f"Kelas: {kelas.strip()}")
            subjudul_final = " | ".join(bagian) if bagian else "Rekap Seluruh Siswa"

        generator = LaporanNilaiPDF(judul=judul_final, subjudul=subjudul_final)
        try:
            berhasil = generator.generate(data, path_bersih)
        except Exception as exc:
            raise ServiceError(f"Gagal membuat file PDF laporan: {exc}") from exc

        if not berhasil:
            raise ServiceError("Gagal membuat file PDF laporan.")
        return path_bersih
