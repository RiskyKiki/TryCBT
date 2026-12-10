from __future__ import annotations

from datetime import datetime
import io
import os
import tempfile

import mysql.connector
from flask import flash, g, redirect, render_template, request, send_file, url_for

from service.exceptions import AuthorizationError, NotFoundError, ServiceError, ValidationError
from web.auth import role_required, url_for_role_home
from web.blueprint import (
    current_app_docx_import_service,
    current_app_jadwal_service,
    current_app_laporan_service,
    current_app_master_service,
    current_app_soal_service,
    current_app_ujian_service,
    parse_datetime_local,
    parse_positive_int,
    sanitize_filename_part,
    web_bp,
)


def _forbidden_page(message: str):
    user = g.current_user
    return (
        render_template(
            "errors/403.html",
            user=user,
            allowed_roles=("Admin",),
            error_message=message,
            home_url=url_for_role_home(user.role),
        ),
        403,
    )


def _not_found_page(message: str):
    user = g.current_user
    return (
        render_template(
            "errors/404.html",
            user=user,
            error_message=message,
            home_url=url_for_role_home(user.role),
        ),
        404,
    )


def _hitung_statistik_rekap(data_nilai: list[dict]) -> dict:
    if not data_nilai:
        return {
            "total_data": 0,
            "rata_rata": 0.0,
            "tertinggi": 0.0,
            "terendah": 0.0,
            "jumlah_lulus": 0,
            "persen_tuntas": 0,
        }
    nilai_list = [float(item.get("nilai_akhir") or 0.0) for item in data_nilai]
    jumlah_lulus = sum(
        1 for item in data_nilai if str(item.get("status_kelulusan", "")).upper() == "LULUS"
    )
    total = len(data_nilai)
    return {
        "total_data": total,
        "rata_rata": round(sum(nilai_list) / total, 2),
        "tertinggi": round(max(nilai_list), 2),
        "terendah": round(min(nilai_list), 2),
        "jumlah_lulus": jumlah_lulus,
        "persen_tuntas": round((jumlah_lulus / total) * 100),
    }


def _load_jadwal_context(
    filter_mapel_id: int | None = None,
    kata_kunci: str = "",
    jadwal_edit=None,
) -> dict:
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()
    soal_service = current_app_soal_service()

    daftar_mapel = []
    daftar_jadwal = []
    soal_by_mapel: dict[int, list] = {}
    db_error: str | None = None

    try:
        daftar_mapel = master_service.daftar_mapel()
        daftar_jadwal = jadwal_service.daftar_semua_jadwal()
        for m in daftar_mapel:
            if m.id_mapel is not None:
                soal_by_mapel[m.id_mapel] = soal_service.daftar_soal_by_mapel(m.id_mapel)
    except mysql.connector.Error:
        db_error = (
            "Tidak dapat terhubung ke server database MySQL. "
            "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
        )

    mapel_map = {m.id_mapel: m for m in daftar_mapel if m.id_mapel is not None}
    jadwal_rows: list[dict] = []
    for j in daftar_jadwal:
        if filter_mapel_id is not None and j.id_mapel != filter_mapel_id:
            continue
        mapel = mapel_map.get(j.id_mapel)
        if kata_kunci:
            kw = kata_kunci.lower()
            haystack = " ".join(
                [
                    j.nama_ujian or "",
                    j.token or "",
                    mapel.nama_mapel if mapel else "",
                    mapel.kode_mapel if mapel else "",
                ]
            ).lower()
            if kw not in haystack:
                continue
        soal_mapel = soal_by_mapel.get(j.id_mapel, [])
        jumlah_khusus = sum(1 for s in soal_mapel if s.id_jadwal == j.id_jadwal)
        jumlah_umum = sum(1 for s in soal_mapel if s.id_jadwal is None)
        jadwal_rows.append(
            {
                "jadwal": j,
                "mapel": mapel,
                "jumlah_soal_khusus": jumlah_khusus,
                "jumlah_soal_umum": jumlah_umum,
            }
        )

    return {
        "daftar_mapel": daftar_mapel,
        "jadwal_rows": jadwal_rows,
        "filter_mapel_id": filter_mapel_id,
        "kata_kunci": kata_kunci,
        "jadwal_edit": jadwal_edit,
        "db_error": db_error,
    }


def _load_siswa_context(
    filter_kelas: str = "",
    kata_kunci: str = "",
    siswa_edit=None,
) -> dict:
    master_service = current_app_master_service()
    semua_siswa = []
    db_error: str | None = None

    try:
        semua_siswa = master_service.daftar_siswa()
    except mysql.connector.Error:
        db_error = (
            "Tidak dapat terhubung ke server database MySQL. "
            "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
        )

    daftar_kelas = sorted(
        {(s.kelas or "").strip() for s in semua_siswa if (s.kelas or "").strip()}
    )
    daftar_siswa = semua_siswa
    if filter_kelas:
        daftar_siswa = [s for s in daftar_siswa if (s.kelas or "").strip() == filter_kelas]
    if kata_kunci:
        kw = kata_kunci.lower()
        daftar_siswa = [
            s
            for s in daftar_siswa
            if kw in (s.nama or "").lower()
            or kw in (s.nis or "").lower()
            or kw in (s.username or "").lower()
        ]

    return {
        "daftar_siswa": daftar_siswa,
        "daftar_kelas": daftar_kelas,
        "filter_kelas": filter_kelas,
        "kata_kunci": kata_kunci,
        "siswa_edit": siswa_edit,
        "db_error": db_error,
    }


def _load_guru_context(
    filter_mapel_id: int | None = None,
    kata_kunci: str = "",
    guru_edit=None,
) -> dict:
    master_service = current_app_master_service()
    daftar_mapel = []
    semua_guru = []
    db_error: str | None = None

    try:
        daftar_mapel = master_service.daftar_mapel()
        semua_guru = master_service.daftar_guru()
    except mysql.connector.Error:
        db_error = (
            "Tidak dapat terhubung ke server database MySQL. "
            "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
        )

    mapel_map = {m.id_mapel: m for m in daftar_mapel if m.id_mapel is not None}
    guru_rows: list[dict] = []
    for gr in semua_guru:
        if filter_mapel_id is not None and gr.id_mapel != filter_mapel_id:
            continue
        if kata_kunci:
            kw = kata_kunci.lower()
            if (
                kw not in (gr.nama or "").lower()
                and kw not in (gr.nip or "").lower()
                and kw not in (gr.username or "").lower()
            ):
                continue
        guru_rows.append({"guru": gr, "mapel": mapel_map.get(gr.id_mapel)})

    return {
        "daftar_mapel": daftar_mapel,
        "guru_rows": guru_rows,
        "filter_mapel_id": filter_mapel_id,
        "kata_kunci": kata_kunci,
        "guru_edit": guru_edit,
        "db_error": db_error,
    }


def _load_mapel_context(kata_kunci: str = "", mapel_edit=None) -> dict:
    master_service = current_app_master_service()
    soal_service = current_app_soal_service()
    jadwal_service = current_app_jadwal_service()

    daftar_mapel = []
    semua_guru = []
    semua_jadwal = []
    soal_count_by_mapel: dict[int, int] = {}
    db_error: str | None = None

    try:
        daftar_mapel = master_service.daftar_mapel()
        semua_guru = master_service.daftar_guru()
        semua_jadwal = jadwal_service.daftar_semua_jadwal()
        for m in daftar_mapel:
            if m.id_mapel is not None:
                soal_count_by_mapel[m.id_mapel] = len(
                    soal_service.daftar_soal_by_mapel(m.id_mapel)
                )
    except mysql.connector.Error:
        db_error = (
            "Tidak dapat terhubung ke server database MySQL. "
            "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
        )

    guru_count: dict[int, int] = {}
    for gr in semua_guru:
        guru_count[gr.id_mapel] = guru_count.get(gr.id_mapel, 0) + 1

    jadwal_count: dict[int, int] = {}
    for jd in semua_jadwal:
        jadwal_count[jd.id_mapel] = jadwal_count.get(jd.id_mapel, 0) + 1

    mapel_rows: list[dict] = []
    for m in daftar_mapel:
        if kata_kunci:
            kw = kata_kunci.lower()
            if kw not in (m.kode_mapel or "").lower() and kw not in (m.nama_mapel or "").lower():
                continue
        mapel_rows.append(
            {
                "mapel": m,
                "jumlah_guru": guru_count.get(m.id_mapel, 0),
                "jumlah_soal": soal_count_by_mapel.get(m.id_mapel, 0),
                "jumlah_jadwal": jadwal_count.get(m.id_mapel, 0),
            }
        )

    return {
        "mapel_rows": mapel_rows,
        "kata_kunci": kata_kunci,
        "mapel_edit": mapel_edit,
        "db_error": db_error,
    }


@web_bp.get("/admin/dashboard")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_dashboard():
    """Halaman utama panel Admin dengan ringkasan KPI dan kesiapan sistem CBT."""
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()
    soal_service = current_app_soal_service()

    daftar_siswa = []
    daftar_guru = []
    daftar_mapel = []
    daftar_jadwal = []
    soal_by_mapel: dict[int, list] = {}
    db_error: str | None = None

    try:
        daftar_siswa = master_service.daftar_siswa()
        daftar_guru = master_service.daftar_guru()
        daftar_mapel = master_service.daftar_mapel()
        daftar_jadwal = jadwal_service.daftar_semua_jadwal()
        for m in daftar_mapel:
            if m.id_mapel is not None:
                soal_by_mapel[m.id_mapel] = soal_service.daftar_soal_by_mapel(m.id_mapel)
    except mysql.connector.Error:
        db_error = (
            "Tidak dapat terhubung ke server database MySQL. "
            "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
        )

    kelas_stats: dict[str, dict] = {}
    for s in daftar_siswa:
        nama_kelas = (s.kelas or "-").strip() or "-"
        bucket = kelas_stats.setdefault(
            nama_kelas, {"kelas": nama_kelas, "total_siswa": 0, "siswa_aktif": 0}
        )
        bucket["total_siswa"] += 1
        if s.is_active:
            bucket["siswa_aktif"] += 1

    ringkasan_kelas = sorted(kelas_stats.values(), key=lambda item: item["kelas"])

    guru_per_mapel: dict[int, int] = {}
    for gr in daftar_guru:
        guru_per_mapel[gr.id_mapel] = guru_per_mapel.get(gr.id_mapel, 0) + 1

    jadwal_per_mapel: dict[int, int] = {}
    for jd in daftar_jadwal:
        jadwal_per_mapel[jd.id_mapel] = jadwal_per_mapel.get(jd.id_mapel, 0) + 1

    kesiapan_mapel: list[dict] = []
    for m in daftar_mapel:
        soal_list = soal_by_mapel.get(m.id_mapel or 0, [])
        kesiapan_mapel.append(
            {
                "mapel": m,
                "jumlah_guru": guru_per_mapel.get(m.id_mapel or 0, 0),
                "total_soal": len(soal_list),
                "jumlah_pg": sum(1 for s in soal_list if s.jenis_soal == "PG"),
                "jumlah_pgk": sum(1 for s in soal_list if s.jenis_soal == "PG_KOMPLEKS"),
                "jumlah_bs": sum(1 for s in soal_list if s.jenis_soal == "BENAR_SALAH"),
                "total_bobot": sum(float(s.bobot) for s in soal_list),
                "jumlah_jadwal": jadwal_per_mapel.get(m.id_mapel or 0, 0),
                "siap": len(soal_list) > 0,
            }
        )

    kpi = {
        "total_siswa": len(daftar_siswa),
        "siswa_aktif": sum(1 for s in daftar_siswa if s.is_active),
        "total_guru": len(daftar_guru),
        "guru_aktif": sum(1 for gr in daftar_guru if gr.is_active),
        "total_mapel": len(daftar_mapel),
        "total_kelas": len(kelas_stats),
        "total_jadwal": len(daftar_jadwal),
        "jadwal_aktif": sum(1 for j in daftar_jadwal if j.is_aktif()),
    }

    return render_template(
        "admin/dashboard.html",
        user=g.current_user,
        kpi=kpi,
        kesiapan_mapel=kesiapan_mapel,
        ringkasan_kelas=ringkasan_kelas,
        db_error=db_error,
    )


# ------------------------------------------------------------------
# Manajemen Jadwal Ujian & Token Mapel
# ------------------------------------------------------------------
@web_bp.get("/admin/jadwal")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_jadwal():
    raw_mapel = (request.args.get("id_mapel") or "").strip()
    filter_mapel_id = int(raw_mapel) if raw_mapel.isdigit() else None
    kata_kunci = (request.args.get("q") or "").strip()
    ctx = _load_jadwal_context(filter_mapel_id=filter_mapel_id, kata_kunci=kata_kunci)
    return render_template("admin/jadwal.html", user=g.current_user, **ctx)


@web_bp.post("/admin/jadwal/tambah")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_tambah_jadwal():
    jadwal_service = current_app_jadwal_service()
    try:
        id_mapel = parse_positive_int(request.form.get("id_mapel"), "Mata pelajaran")
        nama_ujian = request.form.get("nama_ujian") or ""
        waktu_mulai = parse_datetime_local(request.form.get("waktu_mulai"), "Waktu mulai")
        waktu_selesai = parse_datetime_local(request.form.get("waktu_selesai"), "Waktu selesai")
        durasi_menit = parse_positive_int(request.form.get("durasi_menit"), "Durasi ujian")
        token = (request.form.get("token") or "").strip() or None

        jadwal = jadwal_service.tambah_jadwal(
            id_mapel=id_mapel,
            nama_ujian=nama_ujian,
            waktu_mulai=waktu_mulai,
            waktu_selesai=waktu_selesai,
            durasi_menit=durasi_menit,
            token=token,
        )
        flash(
            f"Jadwal ujian '{jadwal.nama_ujian}' berhasil dibuat dengan token {jadwal.token}.",
            "success",
        )
    except (ValidationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat menyimpan jadwal ujian ke database MySQL.", "error")

    return redirect(url_for("web.admin_jadwal"))


@web_bp.route("/admin/jadwal/<int:id_jadwal>/edit", methods=["GET", "POST"])
@role_required("Admin", login_endpoint="web.login_staf")
def admin_edit_jadwal(id_jadwal: int):
    jadwal_service = current_app_jadwal_service()
    try:
        jadwal_edit = jadwal_service.cari_jadwal(id_jadwal)
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except mysql.connector.Error:
        flash("Tidak dapat terhubung ke database MySQL.", "error")
        return redirect(url_for("web.admin_jadwal"))

    if request.method == "GET":
        ctx = _load_jadwal_context(jadwal_edit=jadwal_edit)
        return render_template("admin/jadwal.html", user=g.current_user, **ctx)

    try:
        id_mapel = parse_positive_int(request.form.get("id_mapel"), "Mata pelajaran")
        nama_ujian = request.form.get("nama_ujian") or ""
        waktu_mulai = parse_datetime_local(request.form.get("waktu_mulai"), "Waktu mulai")
        waktu_selesai = parse_datetime_local(request.form.get("waktu_selesai"), "Waktu selesai")
        durasi_menit = parse_positive_int(request.form.get("durasi_menit"), "Durasi ujian")
        token = (request.form.get("token") or "").strip() or None

        jadwal_service.ubah_jadwal(
            id_jadwal=id_jadwal,
            id_mapel=id_mapel,
            nama_ujian=nama_ujian,
            waktu_mulai=waktu_mulai,
            waktu_selesai=waktu_selesai,
            durasi_menit=durasi_menit,
            token=token,
        )
        flash("Jadwal ujian berhasil diperbarui.", "success")
        return redirect(url_for("web.admin_jadwal"))
    except (ValidationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat memperbarui jadwal ujian ke database MySQL.", "error")

    ctx = _load_jadwal_context(jadwal_edit=jadwal_edit)
    return render_template("admin/jadwal.html", user=g.current_user, **ctx)


@web_bp.post("/admin/jadwal/<int:id_jadwal>/token")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_regenerate_token(id_jadwal: int):
    jadwal_service = current_app_jadwal_service()
    try:
        token_baru = jadwal_service.regenerate_token(id_jadwal)
        flash(f"Token baru untuk jadwal #{id_jadwal}: {token_baru}", "success")
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except (ValidationError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat memperbarui token jadwal pada database MySQL.", "error")

    return redirect(url_for("web.admin_jadwal"))


@web_bp.post("/admin/jadwal/<int:id_jadwal>/hapus")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_hapus_jadwal(id_jadwal: int):
    jadwal_service = current_app_jadwal_service()
    try:
        jadwal_service.hapus_jadwal(id_jadwal)
        flash("Jadwal ujian berhasil dihapus.", "success")
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except (ValidationError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat menghapus jadwal ujian dari database MySQL.", "error")

    return redirect(url_for("web.admin_jadwal"))


# ------------------------------------------------------------------
# Manajemen Data Siswa
# ------------------------------------------------------------------
@web_bp.get("/admin/siswa")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_siswa():
    filter_kelas = (request.args.get("kelas") or "").strip()
    kata_kunci = (request.args.get("q") or "").strip()
    ctx = _load_siswa_context(filter_kelas=filter_kelas, kata_kunci=kata_kunci)
    return render_template("admin/siswa.html", user=g.current_user, **ctx)


@web_bp.post("/admin/siswa/tambah")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_tambah_siswa():
    master_service = current_app_master_service()
    try:
        siswa = master_service.tambah_siswa(
            nama=request.form.get("nama") or "",
            nis=request.form.get("nis") or "",
            kelas=request.form.get("kelas") or "",
            password=request.form.get("password") or "",
            username=(request.form.get("username") or "").strip() or None,
            is_active=bool(request.form.get("is_active")),
        )
        flash(f"Akun siswa '{siswa.nama}' berhasil ditambahkan.", "success")
    except (ValidationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat menyimpan data siswa ke database MySQL.", "error")

    return redirect(url_for("web.admin_siswa"))


@web_bp.route("/admin/siswa/<int:id_siswa>/edit", methods=["GET", "POST"])
@role_required("Admin", login_endpoint="web.login_staf")
def admin_edit_siswa(id_siswa: int):
    master_service = current_app_master_service()
    try:
        siswa_edit = master_service.cari_siswa(id_siswa)
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except mysql.connector.Error:
        flash("Tidak dapat terhubung ke database MySQL.", "error")
        return redirect(url_for("web.admin_siswa"))

    if request.method == "GET":
        ctx = _load_siswa_context(siswa_edit=siswa_edit)
        return render_template("admin/siswa.html", user=g.current_user, **ctx)

    try:
        master_service.ubah_siswa(
            id_siswa=id_siswa,
            nama=request.form.get("nama") or "",
            nis=request.form.get("nis") or "",
            kelas=request.form.get("kelas") or "",
            username=(request.form.get("username") or "").strip() or None,
            password_baru=(request.form.get("password") or "").strip() or None,
            is_active=bool(request.form.get("is_active")),
        )
        flash("Data siswa berhasil diperbarui.", "success")
        return redirect(url_for("web.admin_siswa"))
    except (ValidationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat memperbarui data siswa ke database MySQL.", "error")

    ctx = _load_siswa_context(siswa_edit=siswa_edit)
    return render_template("admin/siswa.html", user=g.current_user, **ctx)


@web_bp.post("/admin/siswa/<int:id_siswa>/hapus")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_hapus_siswa(id_siswa: int):
    master_service = current_app_master_service()
    try:
        master_service.hapus_siswa(id_siswa)
        flash("Data siswa berhasil dihapus.", "success")
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except (ValidationError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat menghapus data siswa dari database MySQL.", "error")

    return redirect(url_for("web.admin_siswa"))


@web_bp.get("/admin/siswa/template-docx")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_template_siswa_docx():
    """Mengunduh template Word (.docx) untuk impor massal data siswa."""
    import_service = current_app_docx_import_service()
    docx_bytes = import_service.generate_template_siswa()
    return send_file(
        io.BytesIO(docx_bytes),
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        as_attachment=True,
        download_name="template_data_siswa_trycbt.docx",
    )


@web_bp.post("/admin/siswa/import")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_import_siswa():
    """Memproses file .docx data siswa untuk halaman preview sebelum disimpan."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    master_service = current_app_master_service()

    file_docx = request.files.get("file_docx")
    if file_docx is None or not file_docx.filename:
        flash("Pilih file Word (.docx) berisi data siswa terlebih dahulu.", "error")
        return redirect(url_for("web.admin_siswa"))

    try:
        preview = import_service.preview_siswa(
            file_bytes=file_docx.read(),
            filename=file_docx.filename,
            admin_user=user,
            master_service=master_service,
        )
        return redirect(url_for("web.admin_import_siswa_preview", token=preview["token"]))
    except (ValidationError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat memvalidasi data siswa ke database MySQL.", "error")
    return redirect(url_for("web.admin_siswa"))


@web_bp.get("/admin/siswa/import/preview/<token>")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_import_siswa_preview(token: str):
    """Menampilkan preview tabel data siswa hasil parsing .docx sebelum disimpan."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    try:
        preview = import_service.load_preview(
            token=token,
            owner_user_id=user.id_user or 0,
            owner_role=user.role,
            import_type="siswa",
        )
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError as exc:
        flash(str(exc), "error")
        return redirect(url_for("web.admin_siswa"))

    return render_template("admin/import_preview.html", user=user, preview=preview)


@web_bp.post("/admin/siswa/import/confirm/<token>")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_import_siswa_confirm(token: str):
    """Menyimpan data siswa valid hasil preview .docx ke database."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    master_service = current_app_master_service()
    try:
        hasil = import_service.confirm_siswa(
            token=token, admin_user=user, master_service=master_service
        )
        saved = hasil["saved_count"]
        skipped = hasil["skipped_count"]
        if saved > 0:
            pesan = f"{saved} akun siswa berhasil diimpor."
            if skipped > 0:
                pesan += f" ({skipped} baris dilewati karena tidak valid)."
            flash(pesan, "success")
        else:
            flash("Tidak ada akun siswa yang berhasil diimpor.", "error")
        for err in hasil.get("runtime_errors", []):
            flash(err, "error")
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Terjadi kesalahan koneksi MySQL saat menyimpan impor data siswa.", "error")
    return redirect(url_for("web.admin_siswa"))


@web_bp.post("/admin/siswa/import/cancel/<token>")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_import_siswa_cancel(token: str):
    """Membatalkan preview impor siswa dan membersihkan staging sementara."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    try:
        import_service.cancel_preview(
            token=token,
            owner_user_id=user.id_user or 0,
            owner_role=user.role,
            import_type="siswa",
        )
        flash("Sesi preview impor data siswa dibatalkan.", "warning")
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError:
        pass
    return redirect(url_for("web.admin_siswa"))


# ------------------------------------------------------------------
# Manajemen Data Guru
# ------------------------------------------------------------------
@web_bp.get("/admin/guru")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_guru():
    raw_mapel = (request.args.get("id_mapel") or "").strip()
    filter_mapel_id = int(raw_mapel) if raw_mapel.isdigit() else None
    kata_kunci = (request.args.get("q") or "").strip()
    ctx = _load_guru_context(filter_mapel_id=filter_mapel_id, kata_kunci=kata_kunci)
    return render_template("admin/guru.html", user=g.current_user, **ctx)


@web_bp.post("/admin/guru/tambah")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_tambah_guru():
    master_service = current_app_master_service()
    try:
        id_mapel = parse_positive_int(request.form.get("id_mapel"), "Mata pelajaran")
        guru = master_service.tambah_guru(
            nama=request.form.get("nama") or "",
            nip=request.form.get("nip") or "",
            id_mapel=id_mapel,
            password=request.form.get("password") or "",
            username=(request.form.get("username") or "").strip() or None,
            is_active=bool(request.form.get("is_active")),
        )
        flash(f"Akun guru '{guru.nama}' berhasil ditambahkan.", "success")
    except (ValidationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat menyimpan data guru ke database MySQL.", "error")

    return redirect(url_for("web.admin_guru"))


@web_bp.route("/admin/guru/<int:id_guru>/edit", methods=["GET", "POST"])
@role_required("Admin", login_endpoint="web.login_staf")
def admin_edit_guru(id_guru: int):
    master_service = current_app_master_service()
    try:
        guru_edit = master_service.cari_guru(id_guru)
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except mysql.connector.Error:
        flash("Tidak dapat terhubung ke database MySQL.", "error")
        return redirect(url_for("web.admin_guru"))

    if request.method == "GET":
        ctx = _load_guru_context(guru_edit=guru_edit)
        return render_template("admin/guru.html", user=g.current_user, **ctx)

    try:
        id_mapel = parse_positive_int(request.form.get("id_mapel"), "Mata pelajaran")
        master_service.ubah_guru(
            id_guru=id_guru,
            nama=request.form.get("nama") or "",
            nip=request.form.get("nip") or "",
            id_mapel=id_mapel,
            username=(request.form.get("username") or "").strip() or None,
            password_baru=(request.form.get("password") or "").strip() or None,
            is_active=bool(request.form.get("is_active")),
        )
        flash("Data guru berhasil diperbarui.", "success")
        return redirect(url_for("web.admin_guru"))
    except (ValidationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat memperbarui data guru ke database MySQL.", "error")

    ctx = _load_guru_context(guru_edit=guru_edit)
    return render_template("admin/guru.html", user=g.current_user, **ctx)


@web_bp.post("/admin/guru/<int:id_guru>/hapus")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_hapus_guru(id_guru: int):
    master_service = current_app_master_service()
    try:
        master_service.hapus_guru(id_guru)
        flash("Data guru berhasil dihapus.", "success")
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except (ValidationError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat menghapus data guru dari database MySQL.", "error")

    return redirect(url_for("web.admin_guru"))


@web_bp.get("/admin/guru/template-docx")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_template_guru_docx():
    """Mengunduh template Word (.docx) untuk impor massal data guru."""
    import_service = current_app_docx_import_service()
    master_service = current_app_master_service()
    try:
        daftar_mapel = master_service.daftar_mapel()
    except mysql.connector.Error:
        daftar_mapel = []
    docx_bytes = import_service.generate_template_guru(daftar_mapel=daftar_mapel)
    return send_file(
        io.BytesIO(docx_bytes),
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        as_attachment=True,
        download_name="template_data_guru_trycbt.docx",
    )


@web_bp.post("/admin/guru/import")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_import_guru():
    """Memproses file .docx data guru untuk halaman preview sebelum disimpan."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    master_service = current_app_master_service()

    file_docx = request.files.get("file_docx")
    if file_docx is None or not file_docx.filename:
        flash("Pilih file Word (.docx) berisi data guru terlebih dahulu.", "error")
        return redirect(url_for("web.admin_guru"))

    try:
        preview = import_service.preview_guru(
            file_bytes=file_docx.read(),
            filename=file_docx.filename,
            admin_user=user,
            master_service=master_service,
        )
        return redirect(url_for("web.admin_import_guru_preview", token=preview["token"]))
    except (ValidationError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat memvalidasi data guru ke database MySQL.", "error")
    return redirect(url_for("web.admin_guru"))


@web_bp.get("/admin/guru/import/preview/<token>")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_import_guru_preview(token: str):
    """Menampilkan preview tabel data guru hasil parsing .docx sebelum disimpan."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    try:
        preview = import_service.load_preview(
            token=token,
            owner_user_id=user.id_user or 0,
            owner_role=user.role,
            import_type="guru",
        )
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError as exc:
        flash(str(exc), "error")
        return redirect(url_for("web.admin_guru"))

    return render_template("admin/import_preview.html", user=user, preview=preview)


@web_bp.post("/admin/guru/import/confirm/<token>")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_import_guru_confirm(token: str):
    """Menyimpan data guru valid hasil preview .docx ke database."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    master_service = current_app_master_service()
    try:
        hasil = import_service.confirm_guru(
            token=token, admin_user=user, master_service=master_service
        )
        saved = hasil["saved_count"]
        skipped = hasil["skipped_count"]
        if saved > 0:
            pesan = f"{saved} akun guru berhasil diimpor."
            if skipped > 0:
                pesan += f" ({skipped} baris dilewati karena tidak valid)."
            flash(pesan, "success")
        else:
            flash("Tidak ada akun guru yang berhasil diimpor.", "error")
        for err in hasil.get("runtime_errors", []):
            flash(err, "error")
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Terjadi kesalahan koneksi MySQL saat menyimpan impor data guru.", "error")
    return redirect(url_for("web.admin_guru"))


@web_bp.post("/admin/guru/import/cancel/<token>")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_import_guru_cancel(token: str):
    """Membatalkan preview impor guru dan membersihkan staging sementara."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    try:
        import_service.cancel_preview(
            token=token,
            owner_user_id=user.id_user or 0,
            owner_role=user.role,
            import_type="guru",
        )
        flash("Sesi preview impor data guru dibatalkan.", "warning")
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError:
        pass
    return redirect(url_for("web.admin_guru"))


# ------------------------------------------------------------------
# Manajemen Mata Pelajaran
# ------------------------------------------------------------------
@web_bp.get("/admin/mapel")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_mapel():
    kata_kunci = (request.args.get("q") or "").strip()
    ctx = _load_mapel_context(kata_kunci=kata_kunci)
    return render_template("admin/mapel.html", user=g.current_user, **ctx)


@web_bp.post("/admin/mapel/tambah")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_tambah_mapel():
    master_service = current_app_master_service()
    raw_kkm = (request.form.get("kkm") or "75").strip().replace(",", ".")
    try:
        try:
            kkm = float(raw_kkm)
        except ValueError as exc:
            raise ValidationError("Nilai KKM harus berupa angka antara 0 hingga 100.") from exc

        mapel = master_service.tambah_mapel(
            kode_mapel=request.form.get("kode_mapel") or "",
            nama_mapel=request.form.get("nama_mapel") or "",
            kkm=kkm,
        )
        flash(f"Mata pelajaran '{mapel.nama_mapel}' berhasil ditambahkan.", "success")
    except (ValidationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat menyimpan mata pelajaran ke database MySQL.", "error")

    return redirect(url_for("web.admin_mapel"))


@web_bp.route("/admin/mapel/<int:id_mapel>/edit", methods=["GET", "POST"])
@role_required("Admin", login_endpoint="web.login_staf")
def admin_edit_mapel(id_mapel: int):
    master_service = current_app_master_service()
    try:
        mapel_edit = master_service.cari_mapel(id_mapel)
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except mysql.connector.Error:
        flash("Tidak dapat terhubung ke database MySQL.", "error")
        return redirect(url_for("web.admin_mapel"))

    if request.method == "GET":
        ctx = _load_mapel_context(mapel_edit=mapel_edit)
        return render_template("admin/mapel.html", user=g.current_user, **ctx)

    raw_kkm = (request.form.get("kkm") or "75").strip().replace(",", ".")
    try:
        try:
            kkm = float(raw_kkm)
        except ValueError as exc:
            raise ValidationError("Nilai KKM harus berupa angka antara 0 hingga 100.") from exc

        master_service.ubah_mapel(
            id_mapel=id_mapel,
            kode_mapel=request.form.get("kode_mapel") or "",
            nama_mapel=request.form.get("nama_mapel") or "",
            kkm=kkm,
        )
        flash("Mata pelajaran berhasil diperbarui.", "success")
        return redirect(url_for("web.admin_mapel"))
    except (ValidationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat memperbarui mata pelajaran ke database MySQL.", "error")

    ctx = _load_mapel_context(mapel_edit=mapel_edit)
    return render_template("admin/mapel.html", user=g.current_user, **ctx)


@web_bp.post("/admin/mapel/<int:id_mapel>/hapus")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_hapus_mapel(id_mapel: int):
    master_service = current_app_master_service()
    try:
        master_service.hapus_mapel(id_mapel)
        flash("Mata pelajaran berhasil dihapus.", "success")
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except (ValidationError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat menghapus mata pelajaran dari database MySQL.", "error")

    return redirect(url_for("web.admin_mapel"))


# ------------------------------------------------------------------
# Rekap Nilai Sekolah & Ekspor PDF Admin
# ------------------------------------------------------------------
@web_bp.get("/admin/rekap-nilai")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_rekap_nilai():
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()
    laporan_service = current_app_laporan_service()

    raw_mapel = (request.args.get("id_mapel") or "").strip()
    raw_jadwal = (request.args.get("id_jadwal") or "").strip()
    filter_kelas = (request.args.get("kelas") or "").strip()
    kata_kunci = (request.args.get("q") or "").strip()

    selected_mapel_id = int(raw_mapel) if raw_mapel.isdigit() else None
    selected_jadwal_id = int(raw_jadwal) if raw_jadwal.isdigit() else None

    daftar_mapel = []
    daftar_jadwal = []
    daftar_kelas: list[str] = []
    data_nilai: list[dict] = []
    db_error: str | None = None

    try:
        daftar_mapel = master_service.daftar_mapel()
        semua_jadwal = jadwal_service.daftar_semua_jadwal()
        daftar_jadwal = (
            [j for j in semua_jadwal if j.id_mapel == selected_mapel_id]
            if selected_mapel_id is not None
            else semua_jadwal
        )

        semua_nilai = laporan_service.ambil_data_nilai(
            id_jadwal=selected_jadwal_id,
            id_mapel=selected_mapel_id,
        )
        daftar_kelas = sorted(
            {
                str(item.get("kelas") or "").strip()
                for item in semua_nilai
                if item.get("kelas") and item.get("kelas") != "-"
            }
        )
        data_nilai = semua_nilai
        if filter_kelas:
            data_nilai = [
                item for item in data_nilai if str(item.get("kelas") or "").strip() == filter_kelas
            ]
        if kata_kunci:
            kw = kata_kunci.lower()
            data_nilai = [
                item
                for item in data_nilai
                if kw in str(item.get("nama_siswa") or "").lower()
                or kw in str(item.get("nis") or "").lower()
            ]
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except mysql.connector.Error:
        db_error = (
            "Tidak dapat terhubung ke server database MySQL. "
            "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
        )

    statistik = _hitung_statistik_rekap(data_nilai)

    return render_template(
        "admin/rekap_nilai.html",
        user=g.current_user,
        daftar_mapel=daftar_mapel,
        daftar_jadwal=daftar_jadwal,
        selected_mapel_id=selected_mapel_id,
        selected_jadwal_id=selected_jadwal_id,
        daftar_kelas=daftar_kelas,
        filter_kelas=filter_kelas,
        kata_kunci=kata_kunci,
        data_nilai=data_nilai,
        statistik=statistik,
        db_error=db_error,
    )


@web_bp.get("/admin/rekap-nilai/pdf")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_ekspor_pdf():
    laporan_service = current_app_laporan_service()
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()

    raw_mapel = (request.args.get("id_mapel") or "").strip()
    raw_jadwal = (request.args.get("id_jadwal") or "").strip()
    filter_kelas = (request.args.get("kelas") or "").strip() or None

    selected_mapel_id = int(raw_mapel) if raw_mapel.isdigit() else None
    selected_jadwal_id = int(raw_jadwal) if raw_jadwal.isdigit() else None
    mapel_target = None
    jadwal_target = None

    tmp_fd, tmp_path = tempfile.mkstemp(prefix="laporan_admin_", suffix=".pdf")
    os.close(tmp_fd)
    try:
        mapel_target = (
            master_service.cari_mapel(selected_mapel_id)
            if selected_mapel_id is not None
            else None
        )
        jadwal_target = (
            jadwal_service.cari_jadwal(selected_jadwal_id)
            if selected_jadwal_id is not None
            else None
        )
        judul_parts = ["Laporan Nilai Hasil Ujian Sekolah"]
        if mapel_target is not None:
            judul_parts.append(mapel_target.nama_mapel)
        if jadwal_target is not None:
            judul_parts.append(jadwal_target.nama_ujian)
        if filter_kelas:
            judul_parts.append(f"Kelas {filter_kelas}")
        judul_pdf = " — ".join(judul_parts)

        laporan_service.cetak_laporan_pdf(
            path=tmp_path,
            id_jadwal=selected_jadwal_id,
            id_mapel=selected_mapel_id,
            kelas=filter_kelas,
            judul=judul_pdf,
        )
        with open(tmp_path, "rb") as f:
            pdf_bytes = f.read()
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except (ServiceError, OSError) as exc:
        flash(f"Gagal membuat laporan PDF: {exc}", "error")
        return redirect(
            url_for(
                "web.admin_rekap_nilai",
                id_mapel=selected_mapel_id,
                id_jadwal=selected_jadwal_id,
                kelas=filter_kelas,
            )
        )
    except mysql.connector.Error:
        flash("Tidak dapat terhubung ke database MySQL untuk membuat laporan PDF.", "error")
        return redirect(url_for("web.admin_rekap_nilai"))
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    bagian_nama = ["laporan_nilai_sekolah"]
    if mapel_target is not None:
        bagian_nama.append(
            sanitize_filename_part(
                mapel_target.kode_mapel or mapel_target.nama_mapel,
                f"mapel_{selected_mapel_id}",
            )
        )
    if jadwal_target is not None:
        bagian_nama.append(
            sanitize_filename_part(jadwal_target.nama_ujian, f"jadwal_{selected_jadwal_id}")
        )
    if filter_kelas:
        bagian_nama.append(f"kelas_{sanitize_filename_part(filter_kelas, 'kelas')}")

    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{'_'.join(bagian_nama)}.pdf",
    )


@web_bp.get("/admin/hasil/<int:id_hasil>")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_detail_hasil(id_hasil: int):
    """Menampilkan rincian jawaban seorang siswa untuk hasil ujian apa pun di sekolah."""
    ujian_service = current_app_ujian_service()
    master_service = current_app_master_service()

    try:
        detail = ujian_service.lihat_detail_hasil(id_hasil=id_hasil)
        siswa = master_service.cari_siswa(detail["hasil"].id_siswa)
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except mysql.connector.Error:
        flash("Tidak dapat memuat detail hasil ujian dari database MySQL.", "error")
        return redirect(url_for("web.admin_rekap_nilai"))

    return render_template(
        "admin/detail_hasil.html",
        user=g.current_user,
        siswa=siswa,
        hasil=detail["hasil"],
        jadwal=detail["jadwal"],
        mapel=detail["mapel"],
        rincian_jawaban=detail["rincian_jawaban"],
    )
