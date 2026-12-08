from __future__ import annotations

from datetime import datetime

import mysql.connector
from flask import flash, g, redirect, render_template, request, session, url_for

from service.exceptions import (
    AuthorizationError,
    ExamSessionError,
    NotFoundError,
    ValidationError,
)
from web.auth import role_required, url_for_role_home
from web.blueprint import current_app_ujian_service, web_bp

KATEGORI_META: tuple[tuple[str, str], ...] = (
    ("PG", "Pilihan Ganda Tunggal"),
    ("PG_KOMPLEKS", "PG Kompleks (Multi-Jawaban)"),
    ("BENAR_SALAH", "Benar / Salah"),
)


def _hitung_sisa_detik(started_at_iso: str | None, durasi_menit: int, waktu_selesai: datetime | None) -> int:
    """Menghitung sisa detik ujian dari waktu mulai sesi dan batas akhir jadwal."""
    durasi_detik = max(60, int(durasi_menit) * 60)
    sisa_durasi = durasi_detik
    if started_at_iso:
        try:
            started_at = datetime.fromisoformat(started_at_iso)
            elapsed = max(0, int((datetime.now() - started_at).total_seconds()))
            sisa_durasi = max(0, durasi_detik - elapsed)
        except ValueError:
            sisa_durasi = durasi_detik

    if waktu_selesai is not None:
        sisa_jadwal = max(0, int((waktu_selesai - datetime.now()).total_seconds()))
        return min(sisa_durasi, sisa_jadwal)
    return sisa_durasi


def _ekstrak_jawaban_form() -> dict[int, str]:
    """Mengonversi field form jawaban_<id_soal> menjadi mapping id_soal -> string jawaban."""
    jawaban_map: dict[int, str] = {}
    for key in request.form:
        if not key.startswith("jawaban_"):
            continue
        raw_id = key[len("jawaban_") :]
        if not raw_id.isdigit():
            continue
        id_soal = int(raw_id)
        nilai_list = sorted(
            {
                item.strip().upper()
                for item in request.form.getlist(key)
                if item and item.strip()
            }
        )
        jawaban_map[id_soal] = ",".join(nilai_list)
    return jawaban_map


def _hitung_rekap_kategori(rincian_jawaban: list[dict]) -> list[dict]:
    """Menghitung ringkasan skor dan jumlah benar per jenis soal."""
    rekap_map: dict[str, dict] = {
        kode: {
            "kode": kode,
            "label": label,
            "jumlah_soal": 0,
            "jumlah_benar": 0,
            "skor_diperoleh": 0.0,
            "skor_maksimal": 0.0,
            "persen": 0,
        }
        for kode, label in KATEGORI_META
    }

    for item in rincian_jawaban:
        kode = str(item.get("jenis_soal") or "").upper()
        if kode not in rekap_map:
            continue
        bucket = rekap_map[kode]
        bucket["jumlah_soal"] += 1
        if item.get("is_benar"):
            bucket["jumlah_benar"] += 1
        bucket["skor_diperoleh"] += float(item.get("skor_diperoleh") or 0.0)
        bucket["skor_maksimal"] += float(item.get("bobot") or 0.0)

    hasil: list[dict] = []
    for kode, _ in KATEGORI_META:
        bucket = rekap_map[kode]
        maks = bucket["skor_maksimal"]
        bucket["persen"] = (
            min(100, max(0, round((bucket["skor_diperoleh"] / maks) * 100)))
            if maks > 0
            else 0
        )
        hasil.append(bucket)
    return hasil


@web_bp.get("/siswa/dashboard")
@role_required("Siswa", login_endpoint="web.login_siswa")
def siswa_dashboard():
    """Halaman utama Siswa: menampilkan jadwal ujian aktif, input token, dan riwayat nilai."""
    user = g.current_user
    ujian_service = current_app_ujian_service()

    daftar_ujian: list[dict] = []
    riwayat_nilai: list[dict] = []
    db_error: str | None = None

    try:
        daftar_ujian = ujian_service.daftar_ujian_aktif(id_siswa=user.id_user)
        riwayat_nilai = ujian_service.lihat_riwayat_nilai(id_siswa=user.id_user)
    except mysql.connector.Error:
        db_error = (
            "Tidak dapat terhubung ke server database MySQL. "
            "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
        )
    except NotFoundError as exc:
        db_error = str(exc)

    hasil_by_jadwal = {
        row["hasil"].id_jadwal: row["id_hasil"]
        for row in riwayat_nilai
        if row.get("hasil") is not None and row.get("id_hasil") is not None
    }

    active_exam = session.get("active_exam")
    active_jadwal_id = (
        active_exam.get("id_jadwal")
        if isinstance(active_exam, dict) and active_exam.get("id_siswa") == user.id_user
        else None
    )

    return render_template(
        "siswa/dashboard.html",
        user=user,
        daftar_ujian=daftar_ujian,
        riwayat_nilai=riwayat_nilai,
        hasil_by_jadwal=hasil_by_jadwal,
        active_jadwal_id=active_jadwal_id,
        db_error=db_error,
    )


@web_bp.post("/siswa/mulai-ujian")
@role_required("Siswa", login_endpoint="web.login_siswa")
def siswa_mulai_ujian():
    """Memverifikasi token jadwal ujian dan membuka sesi ruang ujian siswa."""
    user = g.current_user
    raw_id_jadwal = (request.form.get("id_jadwal") or "").strip()
    token_input = (request.form.get("token") or "").strip()

    if not raw_id_jadwal.isdigit():
        flash("Jadwal ujian tidak valid.", "error")
        return redirect(url_for("web.siswa_dashboard"))

    id_jadwal = int(raw_id_jadwal)
    ujian_service = current_app_ujian_service()

    try:
        ujian_service.mulai_ujian(
            id_jadwal=id_jadwal,
            id_siswa=user.id_user,
            token_input=token_input,
        )
    except (ValidationError, ExamSessionError, NotFoundError) as exc:
        flash(str(exc), "error")
        return redirect(url_for("web.siswa_dashboard"))
    except mysql.connector.Error:
        flash(
            "Tidak dapat terhubung ke server database MySQL. Pastikan MySQL XAMPP aktif.",
            "error",
        )
        return redirect(url_for("web.siswa_dashboard"))

    existing_exam = session.get("active_exam")
    if (
        isinstance(existing_exam, dict)
        and existing_exam.get("id_jadwal") == id_jadwal
        and existing_exam.get("id_siswa") == user.id_user
        and existing_exam.get("started_at")
    ):
        started_at = existing_exam["started_at"]
    else:
        started_at = datetime.now().isoformat(timespec="seconds")

    session["active_exam"] = {
        "id_jadwal": id_jadwal,
        "id_siswa": user.id_user,
        "started_at": started_at,
    }
    return redirect(url_for("web.siswa_ruang_ujian", id_jadwal=id_jadwal))


@web_bp.get("/siswa/ujian/<int:id_jadwal>")
@role_required("Siswa", login_endpoint="web.login_siswa")
def siswa_ruang_ujian(id_jadwal: int):
    """Menampilkan halaman ruang ujian CBT untuk jadwal yang sudah terverifikasi token."""
    user = g.current_user
    active_exam = session.get("active_exam")
    if (
        not isinstance(active_exam, dict)
        or active_exam.get("id_jadwal") != id_jadwal
        or active_exam.get("id_siswa") != user.id_user
    ):
        flash("Silakan masukkan token ujian terlebih dahulu melalui dashboard.", "warning")
        return redirect(url_for("web.siswa_dashboard"))

    ujian_service = current_app_ujian_service()
    try:
        sesi = ujian_service.muat_sesi_ujian(id_jadwal=id_jadwal, id_siswa=user.id_user)
    except (ExamSessionError, NotFoundError) as exc:
        session.pop("active_exam", None)
        flash(str(exc), "error")
        return redirect(url_for("web.siswa_dashboard"))
    except mysql.connector.Error:
        flash(
            "Tidak dapat terhubung ke server database MySQL. Pastikan MySQL XAMPP aktif.",
            "error",
        )
        return redirect(url_for("web.siswa_dashboard"))

    jadwal = sesi["jadwal"]
    sisa_detik = _hitung_sisa_detik(
        started_at_iso=active_exam.get("started_at"),
        durasi_menit=jadwal.durasi_menit,
        waktu_selesai=jadwal.waktu_selesai,
    )

    return render_template(
        "siswa/ruang_ujian.html",
        user=user,
        jadwal=jadwal,
        mapel=sesi["mapel"],
        daftar_soal=sesi["daftar_soal"],
        remaining_seconds=sisa_detik,
    )


@web_bp.post("/siswa/ujian/<int:id_jadwal>/submit")
@role_required("Siswa", login_endpoint="web.login_siswa")
def siswa_submit_ujian(id_jadwal: int):
    """Memproses pengumpulan jawaban ujian siswa dan mengarahkan ke nilai instan."""
    user = g.current_user
    active_exam = session.get("active_exam")
    if (
        not isinstance(active_exam, dict)
        or active_exam.get("id_jadwal") != id_jadwal
        or active_exam.get("id_siswa") != user.id_user
    ):
        flash("Sesi ujian tidak ditemukan atau sudah berakhir.", "warning")
        return redirect(url_for("web.siswa_dashboard"))

    jawaban_map = _ekstrak_jawaban_form()
    ujian_service = current_app_ujian_service()

    try:
        hasil = ujian_service.submit_ujian(
            id_jadwal=id_jadwal,
            id_siswa=user.id_user,
            jawaban_map=jawaban_map,
        )
    except (ValidationError, ExamSessionError, NotFoundError) as exc:
        session.pop("active_exam", None)
        flash(str(exc), "error")
        return redirect(url_for("web.siswa_dashboard"))
    except mysql.connector.Error:
        flash(
            "Gagal menyimpan jawaban ke database MySQL. Periksa koneksi lalu coba kirim ulang.",
            "error",
        )
        return redirect(url_for("web.siswa_ruang_ujian", id_jadwal=id_jadwal))

    session.pop("active_exam", None)
    flash("Ujian berhasil dikumpulkan dan nilai Anda telah tersimpan.", "success")
    return redirect(url_for("web.siswa_detail_hasil", id_hasil=hasil.id_hasil))


@web_bp.get("/siswa/hasil/<int:id_hasil>")
@role_required("Siswa", login_endpoint="web.login_siswa")
def siswa_detail_hasil(id_hasil: int):
    """Menampilkan halaman nilai instan dan rincian jawaban siswa."""
    user = g.current_user
    ujian_service = current_app_ujian_service()

    try:
        detail = ujian_service.lihat_detail_hasil(
            id_hasil=id_hasil,
            id_siswa_pemilik=user.id_user,
        )
    except AuthorizationError as exc:
        return (
            render_template(
                "errors/403.html",
                user=user,
                allowed_roles=("Siswa Pemilik Hasil",),
                error_message=str(exc),
                home_url=url_for_role_home(user.role),
            ),
            403,
        )
    except NotFoundError as exc:
        return (
            render_template(
                "errors/404.html",
                user=user,
                error_message=str(exc),
                home_url=url_for_role_home(user.role),
            ),
            404,
        )
    except mysql.connector.Error:
        flash("Tidak dapat memuat rincian hasil ujian dari database MySQL.", "error")
        return redirect(url_for("web.siswa_dashboard"))

    rincian_jawaban = detail["rincian_jawaban"]
    rekap_kategori = _hitung_rekap_kategori(rincian_jawaban)
    total_soal = len(rincian_jawaban)
    soal_terjawab = sum(
        1 for item in rincian_jawaban if (item.get("jawaban_siswa") or "-") != "-"
    )

    return render_template(
        "siswa/nilai_instan.html",
        user=user,
        hasil=detail["hasil"],
        jadwal=detail["jadwal"],
        mapel=detail["mapel"],
        rincian_jawaban=rincian_jawaban,
        rekap_kategori=rekap_kategori,
        total_soal=total_soal,
        soal_terjawab=soal_terjawab,
    )
