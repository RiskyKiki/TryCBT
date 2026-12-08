# TryCBT — Sistem Computer-Based Test (CBT) Berbasis Web

**TryCBT** adalah aplikasi ujian berbasis komputer (*Computer-Based Test*) menggunakan **Python (Flask)** dan database **MySQL / MariaDB** yang dirancang dengan arsitektur berlapis (*Layered Architecture*). Aplikasi ini mendukung tiga peran utama (**Siswa**, **Guru**, dan **Admin**) beserta tiga jenis soal (**Pilihan Ganda Tunggal**, **Pilihan Ganda Kompleks**, dan **Benar/Salah**), lampiran gambar pada pertanyaan maupun opsi jawaban, penilaian otomatis terhadap KKM, serta ekspor laporan nilai ke **PDF**.

---

## Daftar Isi

1. [Fitur Utama](#fitur-utama)
2. [Teknologi yang Digunakan](#teknologi-yang-digunakan)
3. [Arsitektur & Struktur Proyek](#arsitektur--struktur-proyek)
4. [Prasyarat](#prasyarat)
5. [Tutorial Instalasi & Menjalankan dari Awal](#tutorial-instalasi--menjalankan-dari-awal)
6. [Panduan Penggunaan & Akun Uji Coba](#panduan-penggunaan--akun-uji-coba)
7. [Menjalankan Pengujian Otomatis](#menjalankan-pengujian-otomatis)
8. [Dokumentasi Diagram UML](#dokumentasi-diagram-uml)

---

## Fitur Utama

### 1. Autentikasi & Keamanan
- Pemisahan **Portal Siswa** (`/login/siswa`) dan **Portal Staf** (`/login/staf` untuk Guru & Admin) dengan validasi peran.
- Hash password menggunakan **bcrypt** dan pengecekan status aktif akun (`is_active`).
- Proteksi akses rute berbasis peran (`@role_required`) serta proteksi **CSRF** pada seluruh form mutasi.
- Akses berkas gambar soal/opsi (`/uploads/<path:filename>`) terbatas hanya untuk pengguna yang sudah login.

### 2. Panel Siswa
- **Dashboard Siswa**: melihat jadwal ujian yang sedang aktif, memasukkan token ujian, melanjutkan sesi aktif, dan melihat riwayat nilai ujian yang sudah selesai.
- **Ruang Ujian**:
  - Mendukung soal **Pilihan Ganda (`PG`)**, **PG Kompleks (`PG_KOMPLEKS`)**, dan **Benar/Salah (`BENAR_SALAH`)**.
  - Menampilkan gambar soal dan gambar opsi lengkap dengan fitur *lightbox zoom*.
  - Navigasi nomor soal, penanda **Ragu-Ragu**, pengatur ukuran teks (`A-`, `A`, `A+`), *autosave* draf lokal di browser (`sessionStorage`), *countdown timer* dengan *auto-submit*, serta modal konfirmasi sebelum pengumpulan akhir.
- **Nilai Instan & Pembahasan**: langsung menampilkan skor akhir, status ketuntasan (`LULUS` / `TIDAK LULUS` terhadap KKM), rekap poin per kategori soal, jawaban siswa, kunci jawaban, dan pembahasan.

### 3. Panel Guru
- **Ringkasan Bank Soal**: melihat statistik butir soal (PG, PG Kompleks, Benar/Salah, total bobot) dan daftar jadwal ujian untuk mata pelajaran yang diampu.
- **CRUD Butir Soal**: membuat, mencari, memfilter, mengedit, dan menghapus soal beserta upload/hapus gambar soal dan gambar tiap opsi (`uploads/soal/`, `uploads/opsi/`).
- **Rekap Nilai & Ekspor PDF**: memfilter hasil ujian berdasarkan jadwal, kelas, maupun nama/NIS siswa, meninjau detail jawaban siswa, serta mengunduh laporan rekap nilai berformat **PDF**.

### 4. Panel Admin
- **Dashboard Admin**: KPI jumlah siswa, guru, mata pelajaran, rombel/kelas, jadwal aktif, serta tabel kesiapan bank soal per mata pelajaran.
- **Manajemen Jadwal & Kontrol Token**: membuat, mengubah, dan menghapus jadwal ujian serta menghasilkan ulang (*regenerate*) token ujian 6 karakter.
- **Manajemen Data Master**:
  - **Data Siswa**: tambah, edit, hapus, filter kelas, reset password opsional, dan aktif/nonaktifkan akun.
  - **Data Guru**: tambah, edit, hapus, filter mata pelajaran ampuan, reset password opsional, dan aktif/nonaktifkan akun.
  - **Mata Pelajaran**: kelola kode mapel, nama mata pelajaran, dan nilai KKM.
- **Rekap Nilai Sekolah & Ekspor PDF**: rekap nilai lintas mata pelajaran dan lintas kelas, rincian jawaban siswa, serta ekspor laporan nilai sekolah ke PDF.

---

## Teknologi yang Digunakan

- **Backend & Web Framework**: Python 3 (dikembangkan di Python 3.14), Flask `3.1.3`
- **Database**: MySQL / MariaDB (`mysql-connector-python`)
- **Keamanan**: `bcrypt` (password hashing), Flask session + token CSRF
- **Pengolahan Media & PDF**: `Pillow` (validasi gambar upload), `ReportLab` (ekspor laporan PDF)
- **Frontend Template**: Jinja2, Tailwind CSS (CDN), Lucide Icons (CDN)

---

## Arsitektur & Struktur Proyek

TryCBT menerapkan arsitektur berlapis (**Web → Service → DAO / Report / Utility → Model**):

```text
TryCBT/
├── main.py                     # Entry point server web Flask (default 127.0.0.1:5000)
├── requirements.txt            # Daftar dependensi Python
├── PROGRESS.md                 # Ringkasan progres & status pengembangan terkini
├── README.md                   # Dokumentasi & tutorial proyek
├── model/                      # Entitas domain dataclass (User, Siswa, Guru, Admin, Soal, dll.)
├── dao/                        # Data Access Object MySQL (BaseDAO + CRUD per entitas)
├── service/                    # Logika bisnis & validasi (Auth, Ujian, Soal, Jadwal, MasterData, Laporan)
├── report/                     # Generator laporan PDF (LaporanGenerator & LaporanNilaiPDF)
├── util/                       # Utilitas koneksi database & penyimpanan gambar (MediaStorage)
├── web/                        # Lapisan web Flask (factory, auth/CSRF, routes_auth/siswa/guru/admin, templates, static)
├── sql/                        # Skema database (db_trycbt.sql) & data awal (seed_db_trycbt.sql)
├── uploads/                    # Direktori penyimpanan gambar soal & opsi terkelola
├── output/                     # Direktori output PDF uji coba
├── tests/                      # Unit test (test_soal_gambar, test_web_auth, test_web_siswa, test_web_guru, test_web_admin)
└── draw.io/                    # Diagram UML resmi (Use Case, Class, Activity, Sequence)
```

---

## Prasyarat

Pastikan perangkat lunak berikut sudah terpasang di komputer Anda:

- **Python 3** (disarankan Python 3.11 – 3.14) dan `pip`
- **MySQL / MariaDB** (misalnya melalui **XAMPP**)
- **Git**

---

## Tutorial Instalasi & Menjalankan dari Awal

### 1. Clone atau Pull Repositori

```powershell
git clone https://github.com/RiskyKiki/TryCBT.git
cd TryCBT
```
*(Jika folder sudah ada, cukup jalankan `git pull` di dalam direktori proyek.)*

### 2. Buat dan Aktifkan Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
> Jika PowerShell menolak eksekusi script aktivasi karena *Execution Policy*, jalankan terlebih dahulu:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

**Windows (Command Prompt / CMD):**
```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

Dengan virtual environment aktif, install seluruh library dari `requirements.txt`:

```powershell
pip install -r requirements.txt
```

### 4. Setup Database MySQL / MariaDB

1. Jalankan service **MySQL** (di **XAMPP Control Panel**, klik **Start** pada baris **MySQL**).
2. Import skema tabel dari [`sql/db_trycbt.sql`](sql/db_trycbt.sql).
3. *(Disarankan untuk langsung mencoba)* Import data awal dan akun uji coba dari [`sql/seed_db_trycbt.sql`](sql/seed_db_trycbt.sql).

Anda dapat melakukan import via **phpMyAdmin** (`http://localhost/phpmyadmin` → tab **Import** → pilih file `.sql`) atau melalui CLI `mysql`:

```bash
mysql -u root -p < sql/db_trycbt.sql
mysql -u root -p db_trycbt < sql/seed_db_trycbt.sql
```
*(Tekan Enter langsung jika user `root` MySQL lokal tidak memakai password.)*

> **Catatan (Linux/macOS):** `sql/db_trycbt.sql` membuat database bernama `db_TryCBT`, sedangkan `sql/seed_db_trycbt.sql` dan `util/database_connection.py` memakai `db_trycbt`. Di Windows nama database bersifat *case-insensitive*, namun pada OS yang *case-sensitive* pastikan nama database yang digunakan adalah `db_trycbt`.

### 5. Sesuaikan Konfigurasi Koneksi Database (Jika Perlu)

Buka [`util/database_connection.py`](util/database_connection.py) dan sesuaikan dengan konfigurasi MySQL lokal Anda:

```python
class DatabaseConnection:
    HOST = "localhost"
    PORT = 3306
    USER = "root"
    PASSWORD = ""
    DATABASE = "db_trycbt"
```

Variabel lingkungan opsional yang didukung [`main.py`](main.py) & [`web/__init__.py`](web/__init__.py):
- `TRYCBT_HOST` (default `127.0.0.1`)
- `TRYCBT_PORT` (default `5000`)
- `TRYCBT_DEBUG` (`1` untuk aktif, default `1`)
- `TRYCBT_SECRET_KEY` (kunci rahasia Flask session untuk produksi)

### 6. Jalankan Server Web TryCBT

Pastikan MySQL sudah aktif dan virtual environment `.venv` aktif, lalu jalankan:

```powershell
.\.venv\Scripts\python.exe main.py
```

Buka browser dan kunjungi:
- **`http://127.0.0.1:5000`** (otomatis mengarahkan ke Portal Siswa `/login/siswa`, atau ke dashboard peran jika sudah login).
- **`http://127.0.0.1:5000/login/staf`** untuk login **Guru** dan **Admin**.

Tekan `Ctrl + C` di terminal untuk menghentikan server.

---

## Panduan Penggunaan & Akun Uji Coba

### Akun Seed Default (`sql/seed_db_trycbt.sql`)

| Role  | Portal Login | Username   | Password   | Keterangan |
| ----- | ------------ | ---------- | ---------- | ---------- |
| Admin | `/login/staf` | `admin`    | `admin123` | Mengelola mapel, guru, siswa, jadwal, token, dan rekap nilai sekolah |
| Guru  | `/login/staf` | `guru_pbo` | `guru123`  | Mengelola bank soal & rekap nilai mapel **Pemrograman Berorientasi Objek** |
| Guru  | `/login/staf` | `guru_bd`  | `guru123`  | Mengelola bank soal & rekap nilai mapel **Basis Data** |
| Siswa | `/login/siswa` | `2026001`  | `siswa123` | Belum mengerjakan jadwal aktif (`UTS PBO`, token `PBO123`) |
| Siswa | `/login/siswa` | `2026002`  | `siswa123` | Sudah memiliki riwayat nilai `UTS PBO` untuk pengujian rekap & PDF |

### Alur Penggunaan Singkat
1. **Admin**: Masuk lewat `/login/staf` → lengkapi **Mata Pelajaran**, **Data Guru**, **Data Siswa**, dan buat **Jadwal & Token Mapel** → pantau kesiapan di **Dashboard Admin** serta rekap nilai seluruh kelas di **Rekap Nilai Sekolah** (+ unduh PDF).
2. **Guru**: Masuk lewat `/login/staf` → kelola butir soal (`PG`, `PG_KOMPLEKS`, `BENAR_SALAH`) beserta gambar melalui **Daftar Butir Soal** → lihat capaian siswa dan unduh laporan PDF melalui **Rekap Nilai & PDF**.
3. **Siswa**: Masuk lewat `/login/siswa` → masukkan token ujian pada jadwal aktif di **Dashboard Siswa** (contoh token seed: `PBO123`) → kerjakan soal pada **Ruang Ujian** → klik **Selesai Ujian** untuk melihat **Nilai Instan** dan pembahasan.

---

## Menjalankan Pengujian Otomatis

Seluruh unit test menggunakan `unittest` standar Python dengan in-memory/fake DAO dan direktori sementara (tidak membutuhkan server MySQL aktif saat menjalankan test suite):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Cakupan pengujian saat ini (**31 test**):
- `tests/test_soal_gambar.py` — `MediaStorage`, gambar soal/opsi, serta validasi XML seluruh file `.drawio`.
- `tests/test_web_auth.py` — alur login Portal Siswa & Staf, RBAC (`403`), logout, aset statis, dan penanganan error MySQL.
- `tests/test_web_siswa.py` — alur ujian siswa (`PG`, `PG_KOMPLEKS`, `BENAR_SALAH`), validasi token, batas waktu jadwal, serving `/uploads/`, dan otorisasi hasil ujian.
- `tests/test_web_guru.py` — CRUD soal bergambar, proteksi hak akses mapel guru, proteksi CSRF, filter kelas, ekspor PDF, dan detail hasil.
- `tests/test_web_admin.py` — RBAC Admin, dashboard dinamis, CRUD mapel/siswa/guru/jadwal, regenerate token, rekap nilai sekolah, dan ekspor PDF Admin.

---

## Dokumentasi Diagram UML

Diagram perancangan sistem tersedia di folder [`draw.io/`](draw.io/) dan telah diselaraskan dengan implementasi aplikasi web:
- [`draw.io/UsecaseDiagram.drawio`](draw.io/UsecaseDiagram.drawio) — Use Case Diagram untuk aktor `User`, `Siswa`, `Guru`, dan `Admin`.
- [`draw.io/ClassDiagram.drawio`](draw.io/ClassDiagram.drawio) — Domain Model (`model/` & `report/`) dan Layered Architecture (`web/`, `service/`, `dao/`, `report/`, `util/`, `model/`).
- [`draw.io/ActivityDiagram.drawio`](draw.io/ActivityDiagram.drawio) — 10 Activity Diagram mencakup seluruh alur login, ujian siswa, penilaian, bank soal, laporan PDF, jadwal, mapel, data siswa, dan data guru.
- [`draw.io/SequenceDiagram.drawio`](draw.io/SequenceDiagram.drawio) — 4 Sequence Diagram utama (Login, Mengerjakan Ujian, Menyimpan Jawaban & Nilai, dan Mencetak Laporan PDF).
