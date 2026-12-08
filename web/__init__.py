from __future__ import annotations

import os

import mysql.connector
from flask import Blueprint, Flask, g, redirect, render_template, request, url_for

from dao.user_dao import UserDAO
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

web_bp = Blueprint("web", __name__)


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


@web_bp.get("/siswa/dashboard")
@role_required("Siswa", login_endpoint="web.login_siswa")
def siswa_dashboard():
    """Halaman utama panel Siswa setelah berhasil login."""
    return render_template("siswa/dashboard.html", user=g.current_user)


@web_bp.get("/guru/bank-soal")
@role_required("Guru", login_endpoint="web.login_staf")
def guru_bank_soal():
    """Halaman utama panel Guru setelah berhasil login."""
    return render_template("guru/bank_soal.html", user=g.current_user)


@web_bp.get("/admin/dashboard")
@role_required("Admin", login_endpoint="web.login_staf")
def admin_dashboard():
    """Halaman utama panel Admin setelah berhasil login."""
    return render_template("admin/dashboard.html", user=g.current_user)


def current_app_user_dao() -> UserDAO:
    """Mengambil instance UserDAO yang terdaftar pada aplikasi Flask aktif."""
    from flask import current_app

    return current_app.extensions["user_dao"]


def create_app(user_dao: UserDAO | None = None, secret_key: str | None = None) -> Flask:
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
    app.extensions["user_dao"] = user_dao or UserDAO()
    app.register_blueprint(web_bp)
    return app
