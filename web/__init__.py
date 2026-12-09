from __future__ import annotations

import os

from flask import Flask

from dao.user_dao import UserDAO
from service.docx_import_service import DocxImportService
from service.jadwal_service import JadwalService
from service.laporan_service import LaporanService
from service.master_data_service import MasterDataService
from service.soal_service import SoalService
from service.ujian_service import UjianService
from util.media_storage import MediaStorage
from web.blueprint import web_bp

# Pastikan seluruh route decorator terdaftar pada web_bp
import web.routes_admin  # noqa: E402, F401
import web.routes_auth  # noqa: E402, F401
import web.routes_guru  # noqa: E402, F401
import web.routes_siswa  # noqa: E402, F401


def create_app(
    user_dao: UserDAO | None = None,
    ujian_service: UjianService | None = None,
    soal_service: SoalService | None = None,
    jadwal_service: JadwalService | None = None,
    master_data_service: MasterDataService | None = None,
    laporan_service: LaporanService | None = None,
    media_storage: MediaStorage | None = None,
    docx_import_service: DocxImportService | None = None,
    secret_key: str | None = None,
) -> Flask:
    """Factory untuk membuat instance aplikasi web Flask TryCBT."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config["SECRET_KEY"] = (
        secret_key
        or os.environ.get("TRYCBT_SECRET_KEY")
        or "trycbt-dev-secret-key-change-in-production"
    )
    storage = media_storage or MediaStorage()
    resolved_jadwal_service = jadwal_service or JadwalService()
    app.extensions["user_dao"] = user_dao or UserDAO()
    app.extensions["media_storage"] = storage
    app.extensions["ujian_service"] = ujian_service or UjianService()
    app.extensions["soal_service"] = soal_service or SoalService(
        media_storage=storage,
        jadwal_dao=resolved_jadwal_service._jadwal_dao,
    )
    app.extensions["jadwal_service"] = resolved_jadwal_service
    app.extensions["master_data_service"] = master_data_service or MasterDataService()
    app.extensions["laporan_service"] = laporan_service or LaporanService()
    app.extensions["docx_import_service"] = docx_import_service or DocxImportService(
        media_storage=storage
    )
    app.register_blueprint(web_bp)
    return app
