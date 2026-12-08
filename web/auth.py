from __future__ import annotations

from functools import wraps
from typing import Callable

from flask import current_app, g, redirect, render_template, session, url_for

from model.user import User

ROLE_HOME_ENDPOINTS: dict[str, str] = {
    "Siswa": "web.siswa_dashboard",
    "Guru": "web.guru_bank_soal",
    "Admin": "web.admin_dashboard",
}

ROLE_LOGIN_ENDPOINTS: dict[str, str] = {
    "Siswa": "web.login_siswa",
    "Guru": "web.login_staf",
    "Admin": "web.login_staf",
}


def get_initials(nama: str) -> str:
    """Mengambil maksimal 2 huruf inisial dari nama lengkap pengguna."""
    parts = [part for part in (nama or "").strip().split() if part]
    if not parts:
        return "CB"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[1][0]).upper()


def url_for_role_home(role: str) -> str:
    """Mengembalikan URL dashboard sesuai peran pengguna."""
    endpoint = ROLE_HOME_ENDPOINTS.get(role, "web.login_siswa")
    return url_for(endpoint)


def url_for_role_login(role: str | None) -> str:
    """Mengembalikan URL halaman login sesuai peran pengguna."""
    endpoint = ROLE_LOGIN_ENDPOINTS.get(role or "", "web.login_siswa")
    return url_for(endpoint)


def set_authenticated_session(user: User) -> None:
    """Menyimpan identitas pengguna terautentikasi ke dalam Flask session."""
    session.clear()
    session["user_id"] = user.id_user
    session["user_role"] = user.role


def clear_authenticated_session() -> str | None:
    """Menghapus sesi login aktif dan mengembalikan role sebelumnya bila ada."""
    previous_role = session.get("user_role")
    session.clear()
    return previous_role


def load_current_user() -> User | None:
    """Memuat objek User aktif berdasarkan user_id yang tersimpan di session."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    user_dao = current_app.extensions["user_dao"]
    user = user_dao.find_by_id(int(user_id))
    if user is None or not user.is_active:
        session.clear()
        return None
    return user


def role_required(*allowed_roles: str, login_endpoint: str = "web.login_siswa") -> Callable:
    """Decorator untuk memastikan pengguna sudah login dan memiliki peran yang diizinkan."""
    allowed_set = {role.strip().lower() for role in allowed_roles}

    def decorator(view_func: Callable) -> Callable:
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            user: User | None = getattr(g, "current_user", None)
            if user is None:
                return redirect(url_for(login_endpoint))
            if user.role.strip().lower() not in allowed_set:
                return (
                    render_template(
                        "errors/403.html",
                        user=user,
                        allowed_roles=allowed_roles,
                        home_url=url_for_role_home(user.role),
                    ),
                    403,
                )
            return view_func(*args, **kwargs)

        return wrapped

    return decorator
