from __future__ import annotations

import mysql.connector
from flask import abort, g, redirect, render_template, request, send_from_directory, url_for

from service.auth_service import AuthService
from service.exceptions import AuthenticationError, ValidationError
from web.auth import (
    clear_authenticated_session,
    get_initials,
    load_current_user,
    role_required,
    set_authenticated_session,
    url_for_role_home,
    url_for_role_login,
)
from web.blueprint import (
    current_app_media_storage,
    current_app_user_dao,
    media_url,
    web_bp,
)


@web_bp.before_app_request
def _bind_current_user() -> None:
    """Memuat pengguna yang sedang login ke flask.g pada setiap request non-statis."""
    if request.endpoint == "static":
        g.current_user = None
        return
    try:
        g.current_user = load_current_user()
    except mysql.connector.Error:
        g.current_user = None


@web_bp.app_context_processor
def _inject_helpers() -> dict:
    """Menyediakan helper tampilan ke seluruh template Jinja2."""
    return {
        "get_initials": get_initials,
        "url_for_role_home": url_for_role_home,
        "media_url": media_url,
    }


@web_bp.get("/")
def index():
    """Mengarahkan pengguna ke dashboard perannya jika sudah login, atau ke login siswa."""
    user = getattr(g, "current_user", None)
    if user is not None:
        return redirect(url_for_role_home(user.role))
    return redirect(url_for("web.login_siswa"))


@web_bp.get("/login")
def login_redirect():
    """Shortcut menuju halaman login siswa."""
    return redirect(url_for("web.login_siswa"))


@web_bp.route("/login/siswa", methods=["GET", "POST"])
def login_siswa():
    """Menampilkan dan memproses login khusus akun Siswa."""
    current_user = getattr(g, "current_user", None)
    if request.method == "GET" and current_user is not None and current_user.role == "Siswa":
        return redirect(url_for("web.siswa_dashboard"))

    error_message: str | None = None
    username = ""

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        auth_service = AuthService(user_dao=current_app_user_dao())
        try:
            user = auth_service.login(username, password)
            if user.role != "Siswa":
                error_message = (
                    f"Akun ini terdaftar sebagai {user.role}. "
                    "Silakan masuk melalui Portal Guru & Admin."
                )
            else:
                set_authenticated_session(user)
                return redirect(url_for("web.siswa_dashboard"))
        except (ValidationError, AuthenticationError) as exc:
            error_message = str(exc)
        except mysql.connector.Error:
            error_message = (
                "Tidak dapat terhubung ke server database MySQL. "
                "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
            )

    return render_template(
        "auth/login_siswa.html",
        username=username,
        error_message=error_message,
    )


@web_bp.route("/login/staf", methods=["GET", "POST"])
def login_staf():
    """Menampilkan dan memproses login khusus akun Guru dan Admin."""
    current_user = getattr(g, "current_user", None)
    if (
        request.method == "GET"
        and current_user is not None
        and current_user.role in ("Guru", "Admin")
    ):
        return redirect(url_for_role_home(current_user.role))

    error_message: str | None = None
    username = ""
    selected_role = request.form.get("selected_role") or request.args.get("role") or "guru"
    if selected_role not in ("guru", "admin"):
        selected_role = "guru"

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        auth_service = AuthService(user_dao=current_app_user_dao())
        try:
            user = auth_service.login(username, password)
            if user.role not in ("Guru", "Admin"):
                error_message = (
                    "Akun Siswa tidak dapat masuk melalui Portal Staf. "
                    "Silakan masuk melalui Portal Siswa."
                )
            else:
                set_authenticated_session(user)
                return redirect(url_for_role_home(user.role))
        except (ValidationError, AuthenticationError) as exc:
            error_message = str(exc)
        except mysql.connector.Error:
            error_message = (
                "Tidak dapat terhubung ke server database MySQL. "
                "Pastikan layanan MySQL (XAMPP) sudah dijalankan."
            )

    return render_template(
        "auth/login_guru_admin.html",
        username=username,
        selected_role=selected_role,
        error_message=error_message,
    )


@web_bp.route("/logout", methods=["GET", "POST"])
def logout():
    """Menghapus sesi login dan mengarahkan kembali ke halaman login sesuai peran."""
    previous_role = clear_authenticated_session()
    return redirect(url_for_role_login(previous_role))


@web_bp.get("/uploads/<path:filename>")
def serve_upload(filename: str):
    """Menyajikan file gambar terkelola di folder uploads/ untuk pengguna terautentikasi."""
    if getattr(g, "current_user", None) is None:
        abort(403)

    rel_clean = (filename or "").strip().replace("\\", "/").lstrip("/")
    if not rel_clean or rel_clean.endswith(".gitkeep"):
        abort(404)

    kategori = rel_clean.split("/", 1)[0]
    storage = current_app_media_storage()
    if kategori not in storage.ALLOWED_CATEGORIES:
        abort(404)

    rel_path = f"{storage.upload_subdir}/{rel_clean}"
    if not storage.is_managed_path(rel_path):
        abort(404)

    target = storage.resolve_path(rel_path)
    if not target.is_file():
        abort(404)

    return send_from_directory(storage.upload_root, rel_clean)


@web_bp.get("/admin/dashboard")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_dashboard():
    """Halaman utama panel Admin setelah berhasil login."""
    return render_template("admin/dashboard.html", user=g.current_user)
