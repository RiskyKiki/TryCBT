from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from mysql.connector import IntegrityError


class ServiceError(Exception):
    """Pengecualian dasar untuk seluruh kesalahan pada layer service."""


class ValidationError(ServiceError):
    """Kesalahan validasi input atau pelanggaran aturan integritas data."""


class AuthenticationError(ServiceError):
    """Kesalahan autentikasi login atau sesi pengguna tidak valid."""


class AuthorizationError(ServiceError):
    """Kesalahan otorisasi ketika peran pengguna tidak memiliki hak akses."""


class NotFoundError(ServiceError):
    """Kesalahan ketika data yang diminta tidak ditemukan di database."""


class ExamSessionError(ServiceError):
    """Kesalahan aturan sesi ujian (jadwal tidak aktif, token salah, sudah dikerjakan)."""


@contextmanager
def tangani_integrity_error(pesan_duplikat: str, pesan_relasi: str) -> Iterator[None]:
    """Mengonversi IntegrityError MySQL menjadi ValidationError yang informatif."""
    try:
        yield
    except IntegrityError as exc:
        # MySQL errno 1062 = Duplicate entry; 1451/1452 = Foreign key constraint failure
        if exc.errno == 1062:
            raise ValidationError(pesan_duplikat) from exc
        if exc.errno in (1451, 1452):
            raise ValidationError(pesan_relasi) from exc
        raise ValidationError(f"Pelanggaran integritas data: {exc.msg}") from exc
