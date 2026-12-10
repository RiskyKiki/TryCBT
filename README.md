# TryCBT — Sistem Computer-Based Test (CBT) Berbasis Web

**TryCBT** adalah aplikasi ujian berbasis komputer (*Computer-Based Test*) menggunakan **Python (Flask)** dan database **MySQL / MariaDB** yang dirancang dengan arsitektur berlapis (*Layered Architecture*). Aplikasi ini mendukung tiga peran utama (**Siswa**, **Guru**, dan **Admin**) beserta tiga jenis soal (**Pilihan Ganda Tunggal**, **Pilihan Ganda Kompleks**, dan **Benar/Salah**), multi-ujian per mata pelajaran, lampiran gambar pada pertanyaan maupun opsi jawaban, impor massal (bank soal bergambar, data siswa, dan data guru) melalui dokumen Word (`.docx`) dengan pratinjau, penilaian otomatis terhadap KKM, serta ekspor laporan nilai ke **PDF**.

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
- **Ringkasan Bank Soal & Multi-Ujian per Mapel**: melihat statistik butir soal (PG, PG Kompleks, Benar/Salah, total bobot), daftar jadwal ujian untuk mata pelajaran yang diampu, serta membuat jadwal ujian baru langsung dari panel Bank Soal (`/guru/ujian/tambah`).
- **CRUD Butir Soal**: membuat, mencari, memfilter, mengedit, dan menghapus soal terikat jadwal ujian tertentu (`id_jadwal`) atau bank soal umum mapel, beserta upload/hapus gambar soal dan gambar tiap opsi (`uploads/soal/`, `uploads/opsi/`), dengan validasi `PG_KOMPLEKS` minimal 2 kunci benar.
- **Impor Bank Soal Word (`.docx`)**: mengunduh template `.docx` resmi, mengunggah dokumen Word (1 tabel per butir soal beserta gambar tertanam pada pertanyaan/opsi), meninjau hasil parsing & validasi di halaman pratinjau, lalu konfirmasi simpan ke jadwal ujian terpilih atau batal.
- **Rekap Nilai & Ekspor PDF**: memfilter hasil ujian berdasarkan jadwal, kelas, maupun nama/NIS siswa, meninjau detail jawaban siswa, serta mengunduh laporan rekap nilai berformat **PDF**.

### 4. Panel Admin
- **Dashboard Admin**: KPI jumlah siswa, guru, mata pelajaran, rombel/kelas, jadwal aktif, serta tabel kesiapan bank soal per mata pelajaran.
- **Manajemen Jadwal & Kontrol Token**: membuat, mengubah, dan menghapus jadwal ujian serta menghasilkan ulang (*regenerate*) token ujian 6 karakter.
- **Manajemen Data Master**:
  - **Data Siswa**: tambah, edit, hapus, filter kelas, reset password opsional, aktif/nonaktifkan akun, serta **Impor Massal Data Siswa (`.docx`)** (unduh template, upload tabel data, pratinjau validasi duplikasi NIS/Username, dan konfirmasi simpan).
  - **Data Guru**: tambah, edit, hapus, filter mata pelajaran ampuan, reset password opsional, aktif/nonaktifkan akun, serta **Impor Massal Data Guru (`.docx`)** (unduh template berisi daftar kode mapel terdaftar, upload tabel data, pratinjau validasi NIP/Username/Kode Mapel, dan konfirmasi simpan).
  - **Mata Pelajaran**: kelola kode mapel, nama mata pelajaran, dan nilai KKM.
- **Rekap Nilai Sekolah & Ekspor PDF**: rekap nilai lintas mata pelajaran dan lintas kelas, rincian jawaban siswa, serta ekspor laporan nilai sekolah ke PDF.

---

## Teknologi yang Digunakan

- **Backend & Web Framework**: Python 3 (dikembangkan di Python 3.14), Flask `3.1.3`
- **Database**: MySQL / MariaDB (`mysql-connector-python`)
- **Keamanan**: `bcrypt` (password hashing), Flask session + token CSRF
- **Pengolahan Media, Word & PDF**: `Pillow` (validasi gambar upload), pustaka standar Python (`zipfile` & `xml.etree.ElementTree`) di `util/docx_io.py` untuk baca/tulis `.docx` tanpa dependensi eksternal tambahan, `ReportLab` (ekspor laporan PDF)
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
├── template_bank_soal_trycbt.docx # Contoh dokumen Word (.docx) siap unggah berisi 10 soal Matematika Dasar
├── model/                      # Entitas domain dataclass (User, Siswa, Guru, Admin, Soal, dll.)
├── dao/                        # Data Access Object MySQL (BaseDAO + CRUD per entitas)
├── service/                    # Logika bisnis & validasi (Auth, Ujian, Soal, Jadwal, MasterData, Laporan, DocxImport)
├── report/                     # Generator laporan PDF (LaporanGenerator & LaporanNilaiPDF)
├── util/                       # Utilitas koneksi database, penyimpanan gambar (MediaStorage), & parser/builder .docx (docx_io)
├── web/                        # Lapisan web Flask (factory, auth/CSRF, routes_auth/siswa/guru/admin, templates, static)
├── sql/                        # Skema database (db_trycbt.sql) & data awal (seed_db_trycbt.sql)
├── uploads/                    # Direktori penyimpanan gambar soal, opsi, & staging preview impor (.docx)
├── output/                     # Direktori output PDF uji coba
├── tests/                      # Unit test (test_docx_import_dan_multi_ujian, test_soal_gambar, test_web_auth/siswa/guru/admin)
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
| Siswa | `/login/siswa` | `2026001`  | `siswa123` | Belum mengerjakan 2 jadwal aktif PBO (`UTS PBO` token `PBO123` & `Ujian Harian 1 PBO` token `PBOUH1`) |
| Siswa | `/login/siswa` | `2026002`  | `siswa123` | Sudah memiliki riwayat nilai `UTS PBO` untuk pengujian rekap & PDF |

### Alur Penggunaan Singkat
1. **Admin**: Masuk lewat `/login/staf` → lengkapi **Mata Pelajaran**, **Data Guru**, **Data Siswa** (secara satuan maupun **Impor Massal `.docx`** dengan pratinjau), dan buat **Jadwal & Token Mapel** → pantau kesiapan di **Dashboard Admin** serta rekap nilai seluruh kelas di **Rekap Nilai Sekolah** (+ unduh PDF).
2. **Guru**: Masuk lewat `/login/staf` → buat jadwal ujian baru bila perlu dari **Bank Soal**, lalu kelola butir soal (`PG`, `PG_KOMPLEKS`, `BENAR_SALAH`) secara manual atau melalui **Impor Soal Word (`.docx`)** lengkap dengan gambar & pratinjau → lihat capaian siswa dan unduh laporan PDF melalui **Rekap Nilai & PDF**.
3. **Siswa**: Masuk lewat `/login/siswa` → masukkan token ujian pada jadwal aktif di **Dashboard Siswa** (contoh token seed: `PBO123` atau `PBOUH1`) → kerjakan soal pada **Ruang Ujian** → klik **Selesai Ujian** untuk melihat **Nilai Instan** dan pembahasan.

### Contoh File Upload Bank Soal (`.docx`)
Untuk langsung mencoba fitur impor massal bank soal pada panel Guru, tersedia contoh berkas Word siap unggah di [`template_bank_soal_trycbt.docx`](template_bank_soal_trycbt.docx) berisi **10 soal Matematika Dasar** (5 `PG`, 3 `PG_KOMPLEKS`, dan 2 `BENAR_SALAH` dengan total bobot `100`):
1. Login sebagai **Guru** melalui `/login/staf`.
2. Buka menu **Daftar Butir Soal** → klik **Import Soal (.docx)** (atau klik **Import .docx** pada baris jadwal ujian di **Ringkasan Bank Soal**).
3. Pilih target ujian (opsional), unggah [`template_bank_soal_trycbt.docx`](template_bank_soal_trycbt.docx), klik **Pratinjau Soal (Preview)** untuk memeriksa hasil pembacaan ke-10 soal, lalu klik **Simpan 10 Soal Valid ke Database**.

---

## Menjalankan Pengujian Otomatis

Seluruh unit test menggunakan `unittest` standar Python dengan in-memory/fake DAO dan direktori sementara (tidak membutuhkan server MySQL aktif saat menjalankan test suite):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Cakupan pengujian saat ini (**38 test**):
- `tests/test_docx_import_dan_multi_ujian.py` (6 test) — round-trip parser/builder `.docx` ber-gambar, alur impor soal/siswa/guru dengan preview/confirm/cancel, isolasi soal multi-ujian, validasi `PG_KOMPLEKS` minimal 2 kunci benar, dan proteksi RBAC.
- `tests/test_soal_gambar.py` (6 test) — `MediaStorage`, gambar soal/opsi, serta validasi XML seluruh file `.drawio`.
- `tests/test_web_auth.py` (10 test) — alur login Portal Siswa & Staf, RBAC (`403`), logout, aset statis, judul halaman bebas referensi TKA, dan penanganan error MySQL.
- `tests/test_web_siswa.py` (5 test) — alur ujian siswa (`PG`, `PG_KOMPLEKS`, `BENAR_SALAH`), validasi token, batas waktu jadwal, serving `/uploads/`, dan otorisasi hasil ujian.
- `tests/test_web_guru.py` (5 test) — CRUD soal bergambar, proteksi hak akses mapel guru, proteksi CSRF, filter kelas, ekspor PDF, dan detail hasil.
- `tests/test_web_admin.py` (6 test) — RBAC Admin, dashboard dinamis, CRUD mapel/siswa/guru/jadwal, regenerate token, rekap nilai sekolah, dan ekspor PDF Admin.

---

## Dokumentasi Diagram UML

Diagram perancangan sistem tersedia di folder [`draw.io/`](draw.io/) dan telah diselaraskan dengan implementasi aplikasi web:
- [`draw.io/UsecaseDiagram.drawio`](draw.io/UsecaseDiagram.drawio) — Use Case Diagram untuk aktor `User`, `Siswa`, `Guru`, dan `Admin`.
- [`draw.io/ClassDiagram.drawio`](draw.io/ClassDiagram.drawio) — Domain Model (`model/` & `report/`) dan Layered Architecture (`web/`, `service/`, `dao/`, `report/`, `util/`, `model/`).
- [`draw.io/ActivityDiagram.drawio`](draw.io/ActivityDiagram.drawio) — 10 Activity Diagram mencakup seluruh alur login, ujian siswa, penilaian, bank soal, laporan PDF, jadwal, mapel, data siswa, dan data guru.
- [`draw.io/SequenceDiagram.drawio`](draw.io/SequenceDiagram.drawio) — 4 Sequence Diagram utama (Login, Mengerjakan Ujian, Menyimpan Jawaban & Nilai, dan Mencetak Laporan PDF).
