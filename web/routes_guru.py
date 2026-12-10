from __future__ import annotations

import io
import os
import tempfile
from types import SimpleNamespace

import mysql.connector
from flask import flash, g, redirect, render_template, request, send_file, url_for

from model.opsi_jawaban import OpsiJawaban
from model.soal import Soal
from service.exceptions import (
    AuthorizationError,
    NotFoundError,
    ServiceError,
    ValidationError,
)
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

OPSI_LABELS_DEFAULT: tuple[str, ...] = ("A", "B", "C", "D")


def _forbidden_page(message: str):
    user = g.current_user
    return (
        render_template(
            "errors/403.html",
            user=user,
            allowed_roles=("Guru Pengampu Mapel Terkait",),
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


def _build_opsi_slots(soal: Soal | None = None) -> list[dict]:
    """Menyiapkan daftar slot opsi A..D (atau lebih jika ada) untuk template editor soal."""
    existing_map: dict[str, OpsiJawaban] = {}
    extra_labels: list[str] = []
    if soal is not None:
        for opsi in soal.opsi_jawaban:
            lbl = (opsi.label_opsi or "").strip().upper()
            if lbl:
                existing_map[lbl] = opsi
                if lbl not in OPSI_LABELS_DEFAULT:
                    extra_labels.append(lbl)

    slots: list[dict] = []
    for lbl in [*OPSI_LABELS_DEFAULT, *extra_labels]:
        opsi = existing_map.get(lbl)
        slots.append(
            {
                "label_opsi": lbl,
                "teks_opsi": opsi.teks_opsi if opsi else "",
                "gambar_opsi": opsi.gambar_opsi if opsi else None,
                "is_kunci": bool(opsi.is_kunci) if opsi else False,
            }
        )
    return slots


def _resolve_guru_jadwal(jadwal_service, user, raw_id_jadwal: str | None):
    """Memvalidasi dan mengambil jadwal milik mata pelajaran yang diampu Guru (opsional)."""
    bersih = (raw_id_jadwal or "").strip()
    if not bersih or bersih.lower() == "umum":
        return None, None
    if not bersih.isdigit():
        raise ValidationError("Jadwal ujian tujuan tidak valid.")
    id_jadwal = int(bersih)
    jadwal = jadwal_service.cari_jadwal(id_jadwal)
    if jadwal.id_mapel != user.id_mapel:
        raise AuthorizationError("Anda tidak memiliki akses ke jadwal ujian mata pelajaran lain.")
    return id_jadwal, jadwal


def _parse_soal_form(
    soal_service,
    user,
    fallback_gambar_soal: str | None = None,
    fallback_id_jadwal: int | None = None,
) -> tuple[dict, list[OpsiJawaban], list[str], object | None, str | None, bool, object]:
    """Membaca payload editor soal, mengunggah gambar opsi baru, dan mengembalikan komponen terstruktur."""
    jenis_soal = (request.form.get("jenis_soal") or "PG").strip().upper()
    pertanyaan = request.form.get("pertanyaan") or ""
    pembahasan = request.form.get("pembahasan") or ""
    raw_bobot = (request.form.get("bobot") or "").strip().replace(",", ".")
    hapus_gambar_soal = bool(request.form.get("hapus_gambar_soal"))

    try:
        bobot = float(raw_bobot) if raw_bobot else 0.0
    except ValueError as exc:
        raise ValidationError("Bobot soal harus berupa angka yang valid.") from exc

    kunci_terpilih = {
        k.strip().upper() for k in request.form.getlist("kunci_opsi") if k and k.strip()
    }
    if jenis_soal == "BENAR_SALAH":
        labels_aktif: tuple[str, ...] = ("A", "B")
    else:
        extra_labels = sorted(
            {
                key[len("opsi_teks_") :].strip().upper()
                for key in request.form
                if key.startswith("opsi_teks_")
                and key[len("opsi_teks_") :].strip().upper() not in OPSI_LABELS_DEFAULT
            }
        )
        labels_aktif = (*OPSI_LABELS_DEFAULT, *(lbl for lbl in extra_labels if lbl))

    opsi_list: list[OpsiJawaban] = []
    uploaded_opsi_paths: list[str] = []

    try:
        for lbl in labels_aktif:
            teks = (request.form.get(f"opsi_teks_{lbl}") or "").strip()
            existing_img = (request.form.get(f"opsi_gambar_existing_{lbl}") or "").strip() or None
            hapus_img = bool(request.form.get(f"opsi_gambar_hapus_{lbl}"))
            file_img = request.files.get(f"opsi_gambar_file_{lbl}")

            gambar_opsi: str | None = existing_img
            if file_img is not None and file_img.filename:
                gambar_opsi = soal_service.upload_gambar_opsi(
                    file_img.stream,
                    filename=file_img.filename,
                    guru=user,
                    id_mapel=user.id_mapel,
                )
                uploaded_opsi_paths.append(gambar_opsi)
            elif hapus_img:
                gambar_opsi = None

            # Lewati opsi C/D bila benar-benar kosong (untuk mendukung soal 2-3 opsi),
            # tetap sertakan A/B atau opsi yang memiliki isi/kunci agar validasi SoalService bekerja akurat.
            is_kunci = lbl in kunci_terpilih
            if lbl in ("A", "B") or teks or gambar_opsi or is_kunci:
                opsi_list.append(
                    OpsiJawaban(
                        label_opsi=lbl,
                        teks_opsi=teks,
                        gambar_opsi=gambar_opsi,
                        is_kunci=is_kunci,
                    )
                )
    except Exception:
        for path in uploaded_opsi_paths:
            soal_service.hapus_gambar(path)
        raise

    file_soal = request.files.get("file_gambar_soal")
    file_soal_stream = file_soal.stream if (file_soal is not None and file_soal.filename) else None
    file_soal_name = file_soal.filename if (file_soal is not None and file_soal.filename) else None

    raw_id_jadwal = (request.form.get("id_jadwal") or "").strip()
    id_jadwal_draft = int(raw_id_jadwal) if raw_id_jadwal.isdigit() else None

    draft_soal = SimpleNamespace(
        jenis_soal=jenis_soal,
        pertanyaan=pertanyaan,
        bobot=bobot if raw_bobot else 10.0,
        pembahasan=pembahasan,
        id_jadwal=id_jadwal_draft if "id_jadwal" in request.form else fallback_id_jadwal,
        gambar_soal=None if hapus_gambar_soal else fallback_gambar_soal,
        opsi_jawaban=[
            OpsiJawaban(
                label_opsi=lbl,
                teks_opsi=(request.form.get(f"opsi_teks_{lbl}") or "").strip(),
                gambar_opsi=(
                    None
                    if request.form.get(f"opsi_gambar_hapus_{lbl}")
                    else ((request.form.get(f"opsi_gambar_existing_{lbl}") or "").strip() or None)
                ),
                is_kunci=(lbl in kunci_terpilih),
            )
            for lbl in (
                OPSI_LABELS_DEFAULT
                if jenis_soal == "BENAR_SALAH"
                else labels_aktif
            )
        ],
    )

    return (
        {
            "jenis_soal": jenis_soal,
            "pertanyaan": pertanyaan,
            "bobot": bobot,
            "pembahasan": pembahasan,
            "raw_id_jadwal": raw_id_jadwal,
        },
        opsi_list,
        uploaded_opsi_paths,
        file_soal_stream,
        file_soal_name,
        hapus_gambar_soal,
        draft_soal,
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


@web_bp.get("/guru/bank-soal")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_bank_soal():
    """Halaman ringkasan Bank Soal untuk mata pelajaran yang diampu Guru."""
    user = g.current_user
    soal_service = current_app_soal_service()
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()

    mapel = None
    daftar_soal: list[Soal] = []
    jadwal_mapel = []
    db_error: str | None = None

    try:
        mapel = master_service.cari_mapel(user.id_mapel)
        daftar_soal = soal_service.daftar_soal_by_mapel(user.id_mapel, guru=user)
        jadwal_mapel = [
            j for j in jadwal_service.daftar_semua_jadwal() if j.id_mapel == user.id_mapel
        ]
    except mysql.connector.Error:
        db_error = (
            "Tidak dapat terhubung ke server database MySQL. "
            "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
        )
    except (NotFoundError, AuthorizationError) as exc:
        db_error = str(exc)

    ringkasan = {
        "total_soal": len(daftar_soal),
        "jumlah_pg": sum(1 for s in daftar_soal if s.jenis_soal == "PG"),
        "jumlah_pgk": sum(1 for s in daftar_soal if s.jenis_soal == "PG_KOMPLEKS"),
        "jumlah_bs": sum(1 for s in daftar_soal if s.jenis_soal == "BENAR_SALAH"),
        "total_bobot": sum(float(s.bobot) for s in daftar_soal),
    }
    peringatan_bobot = (
        ringkasan["total_soal"] > 0 and abs(ringkasan["total_bobot"] - 100.0) > 1e-6
    )

    jadwal_rows: list[dict] = []
    for jd in jadwal_mapel:
        soal_jd = [s for s in daftar_soal if s.id_jadwal == jd.id_jadwal]
        jadwal_rows.append(
            {
                "jadwal": jd,
                "total_soal": len(soal_jd),
                "total_bobot": sum(float(s.bobot) for s in soal_jd),
            }
        )
    unassigned_count = sum(1 for s in daftar_soal if s.id_jadwal is None)

    return render_template(
        "guru/bank_soal.html",
        user=user,
        mapel=mapel,
        ringkasan=ringkasan,
        peringatan_bobot=peringatan_bobot,
        jadwal_mapel=jadwal_mapel,
        jadwal_rows=jadwal_rows,
        unassigned_count=unassigned_count,
        db_error=db_error,
    )


@web_bp.post("/guru/ujian/tambah")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_tambah_ujian():
    """Menambahkan jadwal ujian baru untuk mata pelajaran yang diampu Guru."""
    user = g.current_user
    jadwal_service = current_app_jadwal_service()
    try:
        nama_ujian = request.form.get("nama_ujian") or ""
        waktu_mulai = parse_datetime_local(request.form.get("waktu_mulai"), "Waktu mulai")
        waktu_selesai = parse_datetime_local(request.form.get("waktu_selesai"), "Waktu selesai")
        durasi_menit = parse_positive_int(request.form.get("durasi_menit"), "Durasi ujian")
        token = (request.form.get("token") or "").strip() or None

        jadwal_baru = jadwal_service.tambah_jadwal(
            id_mapel=user.id_mapel,
            nama_ujian=nama_ujian,
            waktu_mulai=waktu_mulai,
            waktu_selesai=waktu_selesai,
            durasi_menit=durasi_menit,
            token=token,
            guru=user,
        )
        flash(
            f"Ujian '{jadwal_baru.nama_ujian}' berhasil dibuat dengan token {jadwal_baru.token}.",
            "success",
        )
    except (ValidationError, AuthorizationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat menyimpan jadwal ujian ke database MySQL.", "error")

    return redirect(url_for("web.guru_bank_soal"))


@web_bp.get("/guru/soal")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_daftar_soal():
    """Menampilkan daftar seluruh butir soal pada mata pelajaran yang diampu Guru."""
    user = g.current_user
    soal_service = current_app_soal_service()
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()

    kata_kunci = (request.args.get("q") or "").strip()
    filter_jenis = (request.args.get("jenis") or "").strip().upper()
    if filter_jenis not in {"PG", "PG_KOMPLEKS", "BENAR_SALAH"}:
        filter_jenis = ""
    raw_jadwal = (request.args.get("id_jadwal") or "").strip()
    filter_jadwal = raw_jadwal if (raw_jadwal.isdigit() or raw_jadwal == "umum") else ""

    mapel = None
    daftar_soal: list[Soal] = []
    jadwal_mapel = []
    db_error: str | None = None

    try:
        mapel = master_service.cari_mapel(user.id_mapel)
        daftar_soal = soal_service.daftar_soal_by_mapel(user.id_mapel, guru=user)
        jadwal_mapel = [
            j for j in jadwal_service.daftar_semua_jadwal() if j.id_mapel == user.id_mapel
        ]
    except mysql.connector.Error:
        db_error = (
            "Tidak dapat terhubung ke server database MySQL. "
            "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
        )
    except (NotFoundError, AuthorizationError) as exc:
        db_error = str(exc)

    jadwal_map = {j.id_jadwal: j for j in jadwal_mapel if j.id_jadwal is not None}

    if filter_jadwal == "umum":
        daftar_soal = [s for s in daftar_soal if s.id_jadwal is None]
    elif filter_jadwal.isdigit():
        target_jid = int(filter_jadwal)
        daftar_soal = [s for s in daftar_soal if s.id_jadwal == target_jid]

    if filter_jenis:
        daftar_soal = [s for s in daftar_soal if s.jenis_soal == filter_jenis]
    if kata_kunci:
        kw = kata_kunci.lower()
        daftar_soal = [
            s
            for s in daftar_soal
            if kw in (s.pertanyaan or "").lower() or kw in (s.pembahasan or "").lower()
        ]

    return render_template(
        "guru/daftar_soal.html",
        user=user,
        mapel=mapel,
        daftar_soal=daftar_soal,
        jadwal_mapel=jadwal_mapel,
        jadwal_map=jadwal_map,
        filter_jadwal=filter_jadwal,
        kata_kunci=kata_kunci,
        filter_jenis=filter_jenis,
        db_error=db_error,
    )


@web_bp.route("/guru/soal/baru", methods=["GET", "POST"])
@role_required("Guru", login_endpoint="web.login_staf")
def guru_tambah_soal():
    """Form dan pemrosesan tambah butir soal baru (PG, PG_KOMPLEKS, BENAR_SALAH)."""
    user = g.current_user
    soal_service = current_app_soal_service()
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()

    mapel = None
    jadwal_mapel = []
    try:
        mapel = master_service.cari_mapel(user.id_mapel)
        jadwal_mapel = [
            j for j in jadwal_service.daftar_semua_jadwal() if j.id_mapel == user.id_mapel
        ]
    except mysql.connector.Error:
        flash("Tidak dapat terhubung ke database MySQL.", "error")
        return redirect(url_for("web.guru_daftar_soal"))
    except NotFoundError as exc:
        flash(str(exc), "error")
        return redirect(url_for("web.guru_daftar_soal"))

    raw_prefill_jadwal = (request.args.get("id_jadwal") or "").strip()
    prefill_jadwal_id = int(raw_prefill_jadwal) if raw_prefill_jadwal.isdigit() else None

    if request.method == "GET":
        soal_default = Soal(jenis_soal="PG", bobot=10.0, id_jadwal=prefill_jadwal_id)
        return render_template(
            "guru/editor_soal.html",
            user=user,
            mapel=mapel,
            jadwal_mapel=jadwal_mapel,
            mode="create",
            soal=soal_default,
            opsi_slots=_build_opsi_slots(None),
            error_message=None,
        )

    uploaded_opsi_paths: list[str] = []
    draft_soal = Soal(jenis_soal="PG", bobot=10.0, id_jadwal=prefill_jadwal_id)
    error_message: str | None = None

    try:
        (
            meta,
            opsi_list,
            uploaded_opsi_paths,
            file_soal_stream,
            file_soal_name,
            _,
            draft_soal,
        ) = _parse_soal_form(soal_service, user, fallback_id_jadwal=prefill_jadwal_id)

        id_jadwal, _ = _resolve_guru_jadwal(jadwal_service, user, meta.get("raw_id_jadwal"))

        soal_service.tambah_soal(
            id_mapel=user.id_mapel,
            jenis_soal=meta["jenis_soal"],
            pertanyaan=meta["pertanyaan"],
            bobot=meta["bobot"],
            opsi_list=opsi_list,
            pembahasan=meta["pembahasan"],
            guru=user,
            file_gambar_soal=file_soal_stream,
            nama_file_gambar=file_soal_name,
            id_jadwal=id_jadwal,
        )
        flash("Butir soal baru berhasil ditambahkan.", "success")
        return redirect(
            url_for("web.guru_daftar_soal", id_jadwal=id_jadwal)
            if id_jadwal is not None
            else url_for("web.guru_daftar_soal")
        )
    except AuthorizationError as exc:
        for path in uploaded_opsi_paths:
            soal_service.hapus_gambar(path)
        return _forbidden_page(str(exc))
    except (ValidationError, NotFoundError, ServiceError) as exc:
        for path in uploaded_opsi_paths:
            soal_service.hapus_gambar(path)
        error_message = str(exc)
    except mysql.connector.Error:
        for path in uploaded_opsi_paths:
            soal_service.hapus_gambar(path)
        error_message = "Tidak dapat menyimpan soal ke database MySQL. Periksa koneksi XAMPP."

    return render_template(
        "guru/editor_soal.html",
        user=user,
        mapel=mapel,
        jadwal_mapel=jadwal_mapel,
        mode="create",
        soal=draft_soal,
        opsi_slots=_build_opsi_slots(draft_soal),
        error_message=error_message,
    )


@web_bp.route("/guru/soal/<int:id_soal>/edit", methods=["GET", "POST"])
@role_required("Guru", login_endpoint="web.login_staf")
def guru_edit_soal(id_soal: int):
    """Form dan pemrosesan pembaruan butir soal beserta media gambar."""
    user = g.current_user
    soal_service = current_app_soal_service()
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()

    try:
        soal_lama = soal_service.cari_soal(id_soal)
        soal_service._cek_hak_mapel(soal_lama.id_mapel, user)
        mapel = master_service.cari_mapel(user.id_mapel)
        jadwal_mapel = [
            j for j in jadwal_service.daftar_semua_jadwal() if j.id_mapel == user.id_mapel
        ]
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except mysql.connector.Error:
        flash("Tidak dapat terhubung ke database MySQL.", "error")
        return redirect(url_for("web.guru_daftar_soal"))

    if request.method == "GET":
        return render_template(
            "guru/editor_soal.html",
            user=user,
            mapel=mapel,
            jadwal_mapel=jadwal_mapel,
            mode="edit",
            soal=soal_lama,
            opsi_slots=_build_opsi_slots(soal_lama),
            error_message=None,
        )

    uploaded_opsi_paths: list[str] = []
    draft_soal = soal_lama
    error_message: str | None = None

    try:
        (
            meta,
            opsi_list,
            uploaded_opsi_paths,
            file_soal_stream,
            file_soal_name,
            hapus_gambar_soal,
            draft_soal,
        ) = _parse_soal_form(
            soal_service,
            user,
            fallback_gambar_soal=soal_lama.gambar_soal,
            fallback_id_jadwal=soal_lama.id_jadwal,
        )
        draft_soal.id_soal = id_soal

        if "id_jadwal" in request.form:
            id_jadwal, _ = _resolve_guru_jadwal(jadwal_service, user, meta.get("raw_id_jadwal"))
        else:
            id_jadwal = soal_lama.id_jadwal

        soal_service.ubah_soal(
            id_soal=id_soal,
            id_mapel=user.id_mapel,
            jenis_soal=meta["jenis_soal"],
            pertanyaan=meta["pertanyaan"],
            bobot=meta["bobot"],
            opsi_list=opsi_list,
            pembahasan=meta["pembahasan"],
            guru=user,
            file_gambar_soal=file_soal_stream,
            nama_file_gambar=file_soal_name,
            hapus_gambar_soal=hapus_gambar_soal,
            id_jadwal=id_jadwal,
        )
        flash("Butir soal berhasil diperbarui.", "success")
        return redirect(
            url_for("web.guru_daftar_soal", id_jadwal=id_jadwal)
            if id_jadwal is not None
            else url_for("web.guru_daftar_soal")
        )
    except AuthorizationError as exc:
        for path in uploaded_opsi_paths:
            soal_service.hapus_gambar(path)
        return _forbidden_page(str(exc))
    except (ValidationError, NotFoundError, ServiceError) as exc:
        for path in uploaded_opsi_paths:
            soal_service.hapus_gambar(path)
        error_message = str(exc)
    except mysql.connector.Error:
        for path in uploaded_opsi_paths:
            soal_service.hapus_gambar(path)
        error_message = "Tidak dapat memperbarui soal ke database MySQL."

    return render_template(
        "guru/editor_soal.html",
        user=user,
        mapel=mapel,
        jadwal_mapel=jadwal_mapel,
        mode="edit",
        soal=draft_soal,
        opsi_slots=_build_opsi_slots(draft_soal),
        error_message=error_message,
    )


@web_bp.get("/guru/soal/template-docx")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_template_soal_docx():
    """Mengunduh template dokumen Word (.docx) untuk impor bank soal."""
    import_service = current_app_docx_import_service()
    docx_bytes = import_service.generate_template_soal()
    return send_file(
        io.BytesIO(docx_bytes),
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        as_attachment=True,
        download_name="template_bank_soal_trycbt.docx",
    )


@web_bp.route("/guru/soal/import", methods=["GET", "POST"])
@role_required("Guru", login_endpoint="web.login_staf")
def guru_import_soal():
    """Halaman unggah file .docx bank soal beserta pemilihan ujian tujuan sebelum preview."""
    user = g.current_user
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()
    import_service = current_app_docx_import_service()

    raw_prefill = (request.values.get("id_jadwal") or "").strip()
    selected_jadwal_id = int(raw_prefill) if raw_prefill.isdigit() else None

    mapel = None
    jadwal_mapel = []
    db_error: str | None = None
    try:
        mapel = master_service.cari_mapel(user.id_mapel)
        jadwal_mapel = [
            j for j in jadwal_service.daftar_semua_jadwal() if j.id_mapel == user.id_mapel
        ]
    except mysql.connector.Error:
        db_error = "Tidak dapat terhubung ke server database MySQL."
    except NotFoundError as exc:
        db_error = str(exc)

    if request.method == "GET":
        return render_template(
            "guru/import_soal.html",
            user=user,
            mapel=mapel,
            jadwal_mapel=jadwal_mapel,
            selected_jadwal_id=selected_jadwal_id,
            db_error=db_error,
        )

    file_docx = request.files.get("file_docx")
    if file_docx is None or not file_docx.filename:
        flash("Pilih file Word (.docx) yang berisi bank soal terlebih dahulu.", "error")
        return render_template(
            "guru/import_soal.html",
            user=user,
            mapel=mapel,
            jadwal_mapel=jadwal_mapel,
            selected_jadwal_id=selected_jadwal_id,
            db_error=db_error,
        )

    try:
        id_jadwal, jadwal_obj = _resolve_guru_jadwal(
            jadwal_service, user, request.form.get("id_jadwal")
        )
        raw_bytes = file_docx.read()
        preview = import_service.preview_soal(
            file_bytes=raw_bytes,
            filename=file_docx.filename,
            guru=user,
            id_jadwal=id_jadwal,
            jadwal_nama=jadwal_obj.nama_ujian if jadwal_obj else None,
        )
        return redirect(url_for("web.guru_import_soal_preview", token=preview["token"]))
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except (ValidationError, NotFoundError, ServiceError) as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat memverifikasi jadwal ujian pada database MySQL.", "error")

    return render_template(
        "guru/import_soal.html",
        user=user,
        mapel=mapel,
        jadwal_mapel=jadwal_mapel,
        selected_jadwal_id=selected_jadwal_id,
        db_error=db_error,
    )


@web_bp.get("/guru/soal/import/preview/<token>")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_import_soal_preview(token: str):
    """Menampilkan preview hasil parsing file .docx sebelum soal disimpan ke database."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    master_service = current_app_master_service()

    try:
        preview = import_service.load_preview(
            token=token,
            owner_user_id=user.id_user or 0,
            owner_role=user.role,
            import_type="soal",
        )
        mapel = master_service.cari_mapel(user.id_mapel)
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError as exc:
        flash(str(exc), "error")
        return redirect(url_for("web.guru_import_soal"))
    except mysql.connector.Error:
        mapel = None

    return render_template(
        "guru/import_soal_preview.html",
        user=user,
        mapel=mapel,
        preview=preview,
    )


@web_bp.get("/guru/soal/import/preview/<token>/media/<path:filename>")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_import_soal_media(token: str, filename: str):
    """Menyajikan gambar staging sementara untuk halaman preview import soal."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    try:
        img_path = import_service.get_preview_image_path(
            token=token,
            filename=filename,
            owner_user_id=user.id_user or 0,
            owner_role=user.role,
        )
        return send_file(img_path)
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError as exc:
        return _not_found_page(str(exc))


@web_bp.post("/guru/soal/import/confirm/<token>")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_import_soal_confirm(token: str):
    """Menyimpan butir soal valid hasil preview .docx ke bank soal."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    soal_service = current_app_soal_service()

    try:
        hasil = import_service.confirm_soal(token=token, guru=user, soal_service=soal_service)
        saved = hasil["saved_count"]
        skipped = hasil["skipped_count"]
        if saved > 0:
            pesan = f"{saved} butir soal berhasil diimpor ke bank soal."
            if skipped > 0:
                pesan += f" ({skipped} soal dilewati karena tidak valid)."
            flash(pesan, "success")
        else:
            flash("Tidak ada soal yang berhasil disimpan.", "error")
        for err in hasil.get("runtime_errors", []):
            flash(err, "error")

        id_jadwal = hasil.get("id_jadwal")
        return redirect(
            url_for("web.guru_daftar_soal", id_jadwal=id_jadwal)
            if id_jadwal is not None
            else url_for("web.guru_daftar_soal")
        )
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError as exc:
        flash(str(exc), "error")
        return redirect(url_for("web.guru_import_soal"))
    except mysql.connector.Error:
        flash("Terjadi kesalahan koneksi database MySQL saat menyimpan soal impor.", "error")
        return redirect(url_for("web.guru_import_soal"))


@web_bp.post("/guru/soal/import/cancel/<token>")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_import_soal_cancel(token: str):
    """Membatalkan proses preview import soal dan menghapus file staging sementara."""
    user = g.current_user
    import_service = current_app_docx_import_service()
    try:
        import_service.cancel_preview(
            token=token,
            owner_user_id=user.id_user or 0,
            owner_role=user.role,
            import_type="soal",
        )
        flash("Sesi preview impor soal dibatalkan.", "warning")
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError:
        pass
    return redirect(url_for("web.guru_import_soal"))


@web_bp.post("/guru/soal/<int:id_soal>/hapus")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_hapus_soal(id_soal: int):
    """Menghapus butir soal dari bank soal mata pelajaran Guru."""
    user = g.current_user
    soal_service = current_app_soal_service()

    try:
        soal_service.hapus_soal(id_soal=id_soal, guru=user)
        flash("Butir soal berhasil dihapus.", "success")
    except AuthorizationError as exc:
        return _forbidden_page(str(exc))
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except ValidationError as exc:
        flash(str(exc), "error")
    except mysql.connector.Error:
        flash("Tidak dapat terhubung ke database MySQL saat menghapus soal.", "error")

    return redirect(url_for("web.guru_daftar_soal"))


@web_bp.get("/guru/rekap-nilai")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_rekap_nilai():
    """Menampilkan rekap nilai siswa untuk jadwal ujian pada mata pelajaran Guru."""
    user = g.current_user
    master_service = current_app_master_service()
    jadwal_service = current_app_jadwal_service()
    laporan_service = current_app_laporan_service()

    raw_jadwal = (request.args.get("id_jadwal") or "").strip()
    filter_kelas = (request.args.get("kelas") or "").strip()
    kata_kunci = (request.args.get("q") or "").strip()

    selected_jadwal_id: int | None = int(raw_jadwal) if raw_jadwal.isdigit() else None

    mapel = None
    jadwal_mapel = []
    data_nilai: list[dict] = []
    daftar_kelas: list[str] = []
    db_error: str | None = None

    try:
        mapel = master_service.cari_mapel(user.id_mapel)
        jadwal_mapel = [
            j for j in jadwal_service.daftar_semua_jadwal() if j.id_mapel == user.id_mapel
        ]
        if selected_jadwal_id is not None:
            jadwal_target = jadwal_service.cari_jadwal(selected_jadwal_id)
            if jadwal_target.id_mapel != user.id_mapel:
                return _forbidden_page(
                    "Anda tidak memiliki akses ke rekap nilai mata pelajaran lain."
                )

        semua_mapel_nilai = laporan_service.ambil_data_nilai(
            id_jadwal=selected_jadwal_id,
            id_mapel=user.id_mapel,
        )
        daftar_kelas = sorted(
            {
                str(item.get("kelas") or "").strip()
                for item in semua_mapel_nilai
                if item.get("kelas") and item.get("kelas") != "-"
            }
        )
        data_nilai = semua_mapel_nilai
        if filter_kelas:
            data_nilai = [
                item for item in data_nilai if str(item.get("kelas") or "") == filter_kelas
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
        "guru/rekap_nilai.html",
        user=user,
        mapel=mapel,
        jadwal_mapel=jadwal_mapel,
        selected_jadwal_id=selected_jadwal_id,
        daftar_kelas=daftar_kelas,
        filter_kelas=filter_kelas,
        kata_kunci=kata_kunci,
        data_nilai=data_nilai,
        statistik=statistik,
        db_error=db_error,
    )


@web_bp.get("/guru/rekap-nilai/pdf")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_ekspor_pdf():
    """Mengunduh laporan rekap nilai dalam format PDF menggunakan LaporanService."""
    user = g.current_user
    jadwal_service = current_app_jadwal_service()
    laporan_service = current_app_laporan_service()
    master_service = current_app_master_service()

    raw_jadwal = (request.args.get("id_jadwal") or "").strip()
    filter_kelas = (request.args.get("kelas") or "").strip() or None
    selected_jadwal_id: int | None = int(raw_jadwal) if raw_jadwal.isdigit() else None
    jadwal_target = None

    try:
        mapel = master_service.cari_mapel(user.id_mapel)
        if selected_jadwal_id is not None:
            jadwal_target = jadwal_service.cari_jadwal(selected_jadwal_id)
            if jadwal_target.id_mapel != user.id_mapel:
                return _forbidden_page(
                    "Anda tidak memiliki akses untuk mengekspor nilai mata pelajaran lain."
                )
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except mysql.connector.Error:
        flash("Tidak dapat terhubung ke database MySQL untuk membuat laporan PDF.", "error")
        return redirect(url_for("web.guru_rekap_nilai"))

    judul_parts = [f"Laporan Nilai Hasil Ujian — {mapel.nama_mapel}"]
    if jadwal_target is not None:
        judul_parts.append(jadwal_target.nama_ujian)
    if filter_kelas:
        judul_parts.append(f"Kelas {filter_kelas}")
    judul_pdf = " — ".join(judul_parts)

    tmp_fd, tmp_path = tempfile.mkstemp(prefix="laporan_guru_", suffix=".pdf")
    os.close(tmp_fd)
    try:
        laporan_service.cetak_laporan_pdf(
            path=tmp_path,
            id_jadwal=selected_jadwal_id,
            id_mapel=user.id_mapel,
            kelas=filter_kelas,
            judul=judul_pdf,
        )
        with open(tmp_path, "rb") as f:
            pdf_bytes = f.read()
    except (ServiceError, OSError) as exc:
        flash(f"Gagal membuat laporan PDF: {exc}", "error")
        return redirect(
            url_for(
                "web.guru_rekap_nilai",
                id_jadwal=selected_jadwal_id,
                kelas=filter_kelas,
            )
        )
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    kode_aman = sanitize_filename_part(mapel.kode_mapel, "mapel")
    bagian_nama = ["laporan_nilai", kode_aman]
    if jadwal_target is not None:
        bagian_nama.append(
            sanitize_filename_part(jadwal_target.nama_ujian, f"jadwal_{selected_jadwal_id}")
        )
    if filter_kelas:
        bagian_nama.append(f"kelas_{sanitize_filename_part(filter_kelas, 'kelas')}")
    nama_file = f"{'_'.join(bagian_nama)}.pdf"
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=nama_file,
    )


@web_bp.get("/guru/hasil/<int:id_hasil>")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_detail_hasil(id_hasil: int):
    """Menampilkan rincian jawaban seorang siswa untuk hasil ujian pada mapel Guru."""
    user = g.current_user
    ujian_service = current_app_ujian_service()
    master_service = current_app_master_service()

    try:
        detail = ujian_service.lihat_detail_hasil(id_hasil=id_hasil)
        jadwal = detail.get("jadwal")
        if jadwal is None or jadwal.id_mapel != user.id_mapel:
            return _forbidden_page(
                "Anda hanya dapat melihat rincian jawaban siswa pada mata pelajaran Anda."
            )
        siswa = master_service.cari_siswa(detail["hasil"].id_siswa)
    except NotFoundError as exc:
        return _not_found_page(str(exc))
    except mysql.connector.Error:
        flash("Tidak dapat memuat detail hasil ujian dari database MySQL.", "error")
        return redirect(url_for("web.guru_rekap_nilai"))

    return render_template(
        "guru/detail_hasil.html",
        user=user,
        siswa=siswa,
        hasil=detail["hasil"],
        jadwal=detail["jadwal"],
        mapel=detail["mapel"],
        rincian_jawaban=detail["rincian_jawaban"],
    )
