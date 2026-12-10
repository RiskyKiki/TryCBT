from __future__ import annotations

from datetime import datetime
import re
from flask import Blueprint, current_app, url_for

from dao.user_dao import UserDAO
from service.docx_import_service import DocxImportService
from service.exceptions import ValidationError
from service.jadwal_service import JadwalService
from service.laporan_service import LaporanService
from service.master_data_service import MasterDataService
from service.soal_service import SoalService
from service.ujian_service import UjianService
from util.media_storage import MediaStorage

web_bp = Blueprint("web", __name__)


def current_app_user_dao() -> UserDAO:
    """Mengambil instance UserDAO yang terdaftar pada aplikasi Flask aktif."""
    return current_app.extensions["user_dao"]


def current_app_ujian_service() -> UjianService:
    """Mengambil instance UjianService yang terdaftar pada aplikasi Flask aktif."""
    return current_app.extensions["ujian_service"]


def current_app_soal_service() -> SoalService:
    """Mengambil instance SoalService yang terdaftar pada aplikasi Flask aktif."""
    return current_app.extensions["soal_service"]


def current_app_jadwal_service() -> JadwalService:
    """Mengambil instance JadwalService yang terdaftar pada aplikasi Flask aktif."""
    return current_app.extensions["jadwal_service"]


def current_app_master_service() -> MasterDataService:
    """Mengambil instance MasterDataService yang terdaftar pada aplikasi Flask aktif."""
    return current_app.extensions["master_data_service"]


def current_app_laporan_service() -> LaporanService:
    """Mengambil instance LaporanService yang terdaftar pada aplikasi Flask aktif."""
    return current_app.extensions["laporan_service"]


def current_app_media_storage() -> MediaStorage:
    """Mengambil instance MediaStorage yang terdaftar pada aplikasi Flask aktif."""
    return current_app.extensions["media_storage"]


def current_app_docx_import_service() -> DocxImportService:
    """Mengambil instance DocxImportService yang terdaftar pada aplikasi Flask aktif."""
    return current_app.extensions["docx_import_service"]


def media_url(path_gambar: str | None) -> str | None:
    """Mengubah path gambar tersimpan menjadi URL web yang dapat diakses browser."""
    bersih = (path_gambar or "").strip().replace("\\", "/")
    if not bersih:
        return None
    if bersih.startswith(("http://", "https://")):
        return bersih
    if bersih.startswith("uploads/"):
        rel = bersih[len("uploads/") :].lstrip("/")
        if rel:
            return url_for("web.serve_upload", filename=rel)
    return None


def parse_datetime_local(raw: str | None, nama_field: str) -> datetime:
    """Mengubah nilai input HTML datetime-local menjadi objek datetime."""
    bersih = (raw or "").strip()
    if not bersih:
        raise ValidationError(f"{nama_field} wajib diisi.")
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(bersih, fmt)
        except ValueError:
            continue
    raise ValidationError(f"Format {nama_field} tidak valid.")


def parse_positive_int(raw: str | None, nama_field: str) -> int:
    """Memvalidasi input angka bulat positif dari form web."""
    bersih = (raw or "").strip()
    if not bersih or not bersih.isdigit():
        raise ValidationError(f"{nama_field} harus berupa bilangan bulat positif.")
    nilai = int(bersih)
    if nilai <= 0:
        raise ValidationError(f"{nama_field} harus lebih besar dari 0.")
    return nilai


def sanitize_filename_part(teks: str | None, fallback: str = "") -> str:
    """Menyaring string agar aman dipakai sebagai bagian nama file unduhan."""
    bersih = re.sub(r"[^A-Za-z0-9-]+", "_", (teks or "").strip()).strip("_")
    return bersih or fallback
