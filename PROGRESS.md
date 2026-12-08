# Ringkasan Progres Proyek TryCBT

Dokumen ini merangkum progres terbaru proyek **TryCBT** hingga tahap **Setup Web Login & Autentikasi**, sebagai panduan untuk melanjutkan pengembangan pada sesi berikutnya.

---

## 1. Struktur UI Referensi (Template Statis)

Template HTML statis dari Stitch sudah diorganisasi ke folder terpisah dan ditambahkan ke `.gitignore` (tidak ikut ter-commit ke repositori):

- **`ui_siswa/`** (dari `stitch_siswa.html`):
  - `01-login-siswa/HalamanLoginSiswa.html`
  - `02-dashboard-siswa/DashboardSiswa.html`
  - `03-ruang-ujian/RuangUjianTKA.html`
  - `04-konfirmasi-selesai/ModalKonfirmasiSelesai.html`
  - `05-nilai-instan/HalamanNilaiInstan.html`
  - `assets/` (`palette.css`, `tailwind-config.js`, `images/login-ilustrasi.png`, `images/tanaman-tomat.png`, `images/soal-denah-kebun.svg`)
- **`ui_guru_admin/`** (dari `stich_guru&admin.html` dan `stich_admin.html`):
  - **Panel Guru:** `guru-01-login/LoginGuruAdmin.html`, `guru-02-bank-soal/BankSoalPaket.html`, `guru-03-daftar-butir/DaftarButirSoal.html`, `guru-04-editor-soal/EditorButirSoal.html`, `guru-05-monitoring/LiveMonitoringPeserta.html`, `guru-06-rekap-analisis/RekapAnalisisHasil.html`, `guru-07-analisis-butir/AnalisisButirSoal.html`, `guru-07-modal-rincian/ModalRincianJawaban.html`
  - **Panel Admin:** `admin-01-dashboard/DashboardAdmin.html`, `admin-02-jadwal-token/JadwalTokenMapel.html`, `admin-03-data-siswa/DataSiswa.html`, `admin-04-data-master/DataMasterSekolah.html`, `admin-05-monitoring/LiveMonitoringAdmin.html`, `admin-06-rekap-nilai/RekapNilaiSekolah.html`
  - `assets/` (`palette.css`, `tailwind-config.js`, `images/opsi-gambar-a.png`)

---

## 2. Implementasi Web Server, Login, & Auth (Langkah 1 — Selesai)

Lapisan web dibangun menggunakan **Flask** dan terhubung ke `AuthService` + `UserDAO` (verifikasi `bcrypt` ke tabel `user`, `siswa`, `guru`, dan `admin`).

### File yang Ditambahkan / Diperbarui
- `requirements.txt`: menambahkan `flask==3.1.3` (sudah terpasang di `.venv`).
- `main.py`: entry point server web Flask (`create_app()`, default `127.0.0.1:5000`).
- `web/auth.py`:
  - Manajemen session (`set_authenticated_session`, `clear_authenticated_session`, `load_current_user`).
  - Pemetaan URL per peran (`url_for_role_home`, `url_for_role_login`) dan helper `get_initials`.
  - Decorator `@role_required(...)` untuk membatasi akses berdasarkan peran.
- `web/__init__.py`:
  - Factory `create_app(user_dao=None, secret_key=None)` dan blueprint `web_bp`.
  - Middleware `_bind_current_user` untuk memuat `g.current_user` di setiap request.
  - Penanganan error koneksi MySQL saat login agar menampilkan pesan informatif di UI.
- `web/static/`:
  - `palette.css`, `tailwind-config.js`, dan `images/login-ilustrasi.png`.
- `web/templates/`:
  - `auth/login_siswa.html` — Form login khusus Siswa + tautan ke Portal Staf.
  - `auth/login_guru_admin.html` — Form login Guru & Admin (tab pilih peran + routing otomatis berdasarkan role DB) + tautan ke Portal Siswa.
  - `siswa/dashboard.html` — Halaman utama Siswa menampilkan nama, kelas, NIS, dan tombol logout.
  - `guru/bank_soal.html` — Halaman utama Guru menampilkan nama, NIP, dan tombol logout.
  - `admin/dashboard.html` — Halaman utama Admin menampilkan nama, level akses, dan tombol logout.
  - `errors/403.html` — Halaman akses ditolak (HTTP 403) ketika user membuka halaman peran lain.
- `tests/test_web_auth.py`:
  - 9 unit test untuk alur redirect login, validasi portal, proteksi `@role_required` (403), akun nonaktif/password salah, logout, static assets, dan error koneksi MySQL.

### Rute Web Aktif Saat Ini
- `GET /` dan `GET /login` → redirect ke dashboard peran jika sudah login, atau ke `/login/siswa`.
- `GET, POST /login/siswa` → login akun `Siswa`, redirect ke `/siswa/dashboard`.
- `GET, POST /login/staf` → login akun `Guru` atau `Admin`, redirect otomatis ke `/guru/bank-soal` atau `/admin/dashboard`.
- `GET, POST /logout` → hapus session, kembali ke halaman login sesuai peran sebelumnya.
- `GET /siswa/dashboard` (`Siswa`)
- `GET /guru/bank-soal` (`Guru`)
- `GET /admin/dashboard` (`Admin`)

---

## 3. Status Pengujian & Git

- **Unit Test (`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`):**
  - **15 test lulus (`OK`)**: 6 test di `tests/test_soal_gambar.py` + 9 test di `tests/test_web_auth.py`.
  - *Catatan:* `test_web_auth.py` menggunakan mock `_FakeUserDAO` dan `_BrokenDBUserDAO` karena MySQL `localhost:3306` belum diuji langsung di sesi ini.
- **Git Status:**
  - `.gitignore` sudah diperbarui untuk mengabaikan `ui_guru_admin/`, `ui_siswa/`, `stich_admin.html`, `stitch_siswa.html`, dan `stich_guru&admin.html`.
  - Seluruh perubahan kode sebelumnya sudah di-stage (`git add -A`) dan siap di-commit.

---

## 4. Cara Menjalankan di Lokal

1. Aktifkan layanan **MySQL** di XAMPP dan pastikan database `db_trycbt` sudah di-import dari `sql/db_trycbt.sql` serta `sql/seed_db_trycbt.sql`.
2. Jalankan server:
   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```
3. Buka `http://127.0.0.1:5000` di browser.
   - Akun seed (`seed_db_trycbt.sql`):
     - Siswa: `2026001` / `siswa123`
     - Guru: `guru_pbo` / `guru123`
     - Admin: `admin` / `admin123`
4. Untuk menghentikan server, tekan `Ctrl + C` di terminal.

---

## 5. Rencana Lanjutan (Untuk Sesi Berikutnya)

1. **Integrasi Alur Ujian Siswa (`UjianService`)**:
   - Tampilkan jadwal ujian aktif & riwayat nilai dinamis di `web/templates/siswa/dashboard.html`.
   - Buat rute verifikasi token mapel (`/siswa/mulai-ujian`), halaman ruang ujian (`RuangUjianTKA.html`) untuk tipe `PG`, `PG_KOMPLEKS`, dan `BENAR_SALAH` (beserta modal konfirmasi selesai), serta halaman nilai instan (`HalamanNilaiInstan.html`).
2. **Integrasi Panel Guru (`SoalService` & `LaporanService`)**:
   - Daftar butir soal per mapel, editor soal (CRUD + upload gambar `uploads/soal` dan `uploads/opsi`), serta rekap nilai & ekspor PDF (`report/laporan_nilai_pdf.py`).
3. **Integrasi Panel Admin (`JadwalService`, `MasterDataService`, `LaporanService`)**:
   - CRUD data siswa, guru, mapel, jadwal ujian + generate token, serta rekap nilai sekolah.
4. **Fitur Tambahan (jika diperlukan untuk menyamai mockup UI)**:
   - Query/service untuk *Live Monitoring* peserta yang sedang mengerjakan ujian dan *Analisis Butir Soal* (sebaran pemilih opsi).
5. **Pengujian End-to-End dengan MySQL XAMPP aktif.**
