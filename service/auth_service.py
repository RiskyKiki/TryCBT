from __future__ import annotations

from typing import Optional

from dao.user_dao import UserDAO
from model.user import User
from service.exceptions import AuthenticationError, AuthorizationError, ValidationError


class AuthService:
    """Service untuk autentikasi pengguna dan pengelolaan sesi login aktif."""

    def __init__(self, user_dao: Optional[UserDAO] = None) -> None:
        self._user_dao = user_dao or UserDAO()
        self._current_user: Optional[User] = None

    def login(self, username: str, plain_password: str) -> User:
        """Memvalidasi kredensial pengguna dan menyimpan sesi aktif bila berhasil."""
        username_bersih = (username or "").strip()
        if not username_bersih or not plain_password:
            raise ValidationError("Username dan password wajib diisi.")

        user = self._user_dao.login(username_bersih, plain_password)
        if user is None:
            raise AuthenticationError(
                "Username atau password salah, atau akun sedang tidak aktif."
            )

        self._current_user = user
        return user

    def logout(self) -> None:
        """Menghapus sesi pengguna yang sedang login."""
        self._current_user = None

    def get_current_user(self) -> Optional[User]:
        """Mengembalikan objek User yang sedang login, atau None bila belum login."""
        return self._current_user

    def refresh_current_user(self) -> Optional[User]:
        """Memuat ulang data pengguna aktif dari database."""
        if self._current_user is None or self._current_user.id_user is None:
            return None
        user_terbaru = self._user_dao.find_by_id(self._current_user.id_user)
        self._current_user = user_terbaru
        return user_terbaru

    def require_login(self) -> User:
        """Memastikan ada pengguna yang sedang login sebelum menjalankan aksi."""
        if self._current_user is None:
            raise AuthenticationError("Silakan login terlebih dahulu.")
        return self._current_user

    def require_role(self, *allowed_roles: str) -> User:
        """Memastikan pengguna aktif memiliki salah satu peran yang diizinkan."""
        user = self.require_login()
        allowed_normalized = {role.strip().lower() for role in allowed_roles}
        if user.role.strip().lower() not in allowed_normalized:
            raise AuthorizationError(
                f"Akses ditolak. Fitur ini hanya untuk peran: {', '.join(allowed_roles)}."
            )
        return user
