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
├── tests/                      # Unit test (test_pbo_pilar, test_docx_import_dan_multi_ujian, test_soal_gambar, test_web_auth/siswa/guru/admin)
└── draw.io/                    # Diagram UML resmi & ekspor SVG (Use Case, Class, Activity, Sequence)
```

### Penerapan 4 Pilar OOP
- **Encapsulation**: atribut internal `_kkm` pada `MataPelajaran` dibungkus dengan `@property kkm` & `@kkm.setter` (validasi rentang `0–100`), serta verifikasi password dienkapsulasi di `User.verifikasi_password()` menggunakan `bcrypt`.
- **Inheritance**: `Siswa`, `Guru`, dan `Admin` mewarisi kelas induk `User`; sementara 7 DAO mewarisi `BaseDAO` untuk berbagi pengelolaan koneksi/transaksi `_get_cursor()` dan `_hash_password()`.
- **Polymorphism**: method `get_identitas()` di-override oleh `Siswa`, `Guru`, dan `Admin`; `LaporanNilaiPDF.generate()` mengimplementasikan kontrak `LaporanGenerator`; dan `Soal.cek_jawaban()` memproses aturan khusus untuk `PG`, `PG_KOMPLEKS`, dan `BENAR_SALAH`.
- **Abstraction**: kelas abstrak `LaporanGenerator(ABC)` mendefinisikan kontrak `@abstractmethod def generate(data, path) -> bool` yang direalisasikan oleh `LaporanNilaiPDF`.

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

Buka [`util/database_connection.py`](util/database_connection.py) dan sesuaikan dengan konfigurasi MySQL lokal Anda (mendukung override melalui *environment variable*):

```python
class DatabaseConnection:
    HOST = os.environ.get("TRYCBT_DB_HOST", "localhost")
    PORT = int(os.environ.get("TRYCBT_DB_PORT", "3306"))
    USER = os.environ.get("TRYCBT_DB_USER", "root")
    PASSWORD = os.environ.get("TRYCBT_DB_PASSWORD", "")
    DATABASE = os.environ.get("TRYCBT_DB_NAME", "db_trycbt")
```

Variabel lingkungan opsional yang didukung:
- **Database ([`util/database_connection.py`](util/database_connection.py))**: `TRYCBT_DB_HOST` (default `localhost`), `TRYCBT_DB_PORT` (default `3306`), `TRYCBT_DB_USER` (default `root`), `TRYCBT_DB_PASSWORD` (default kosong), `TRYCBT_DB_NAME` (default `db_trycbt`).
- **Aplikasi Web ([`main.py`](main.py) & [`web/__init__.py`](web/__init__.py))**: `TRYCBT_HOST` (default `127.0.0.1`), `TRYCBT_PORT` (default `5000`), `TRYCBT_DEBUG` (`1` untuk aktif, default `1`), `TRYCBT_SECRET_KEY` (kunci rahasia Flask session untuk produksi).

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

Cakupan pengujian saat ini (**42 test**):
- `tests/test_pbo_pilar.py` (4 test) — verifikasi 4 pilar OOP (`get_identitas()` polimorfik pada hierarki `User`, enkapsulasi `@property kkm` pada `MataPelajaran`, abstraksi `LaporanGenerator`) serta *fallback* environment variable pada `DatabaseConnection`.
- `tests/test_docx_import_dan_multi_ujian.py` (6 test) — round-trip parser/builder `.docx` ber-gambar, alur impor soal/siswa/guru dengan preview/confirm/cancel, isolasi soal multi-ujian, validasi `PG_KOMPLEKS` minimal 2 kunci benar, dan proteksi RBAC.
- `tests/test_soal_gambar.py` (6 test) — `MediaStorage`, gambar soal/opsi, serta validasi XML seluruh file `.drawio`.
- `tests/test_web_auth.py` (10 test) — alur login Portal Siswa & Staf, RBAC (`403`), logout, aset statis, judul halaman bebas referensi TKA, dan penanganan error MySQL.
- `tests/test_web_siswa.py` (5 test) — alur ujian siswa (`PG`, `PG_KOMPLEKS`, `BENAR_SALAH`), validasi token, batas waktu jadwal, serving `/uploads/`, dan otorisasi hasil ujian.
- `tests/test_web_guru.py` (5 test) — CRUD soal bergambar, proteksi hak akses mapel guru, proteksi CSRF, filter kelas, ekspor PDF, dan detail hasil.
- `tests/test_web_admin.py` (6 test) — RBAC Admin, dashboard dinamis, CRUD mapel/siswa/guru/jadwal, regenerate token, rekap nilai sekolah, dan ekspor PDF Admin.

---

## Dokumentasi Diagram UML

Diagram perancangan sistem tersedia di folder [`draw.io/`](draw.io/) dalam format sumber `.drawio` beserta **19 ekspor SVG** yang telah diselaraskan dengan implementasi aplikasi web terbaru.

### 8.1 Use Case Diagram
Sumber: [`draw.io/UsecaseDiagram.drawio`](draw.io/UsecaseDiagram.drawio)

Menjelaskan batasan fungsional sistem untuk aktor **User** (induk umum), **Siswa**, **Guru**, dan **Admin**, termasuk fitur impor massal `.docx` (`«extend»` pada manajemen soal, siswa, dan guru), pengelolaan jadwal ujian oleh Guru maupun Admin (multi-ujian per mapel), serta relasi `«include»` penyimpanan jawaban saat siswa mengerjakan ujian.

- Berkas: [`UseCaseDiagram - TryCBT.svg`](draw.io/UseCaseDiagram%20-%20TryCBT.svg)

![Use Case Diagram - TryCBT](draw.io/UseCaseDiagram%20-%20TryCBT.svg)

---

### 8.2 Class Diagram (2 Diagram)
Sumber: [`draw.io/ClassDiagram.drawio`](draw.io/ClassDiagram.drawio)

#### 1. Domain Model
Memodelkan 10 entitas data beserta relasi pewarisan (`User` → `Siswa`, `Guru`, `Admin`), komposisi (`Soal ◆── OpsiJawaban`, `HasilUjian ◆── JawabanSiswa`), agregasi (`MataPelajaran ◇── Soal`), asosiasi (`JadwalUjian`, `MataPelajaran`, `Guru`, `Siswa`), serta realisasi kelas abstrak `LaporanGenerator` oleh `LaporanNilaiPDF`.

- Berkas: [`ClassDiagram 1. Class Diagram - Domain Model.svg`](draw.io/ClassDiagram%201.%20Class%20Diagram%20-%20Domain%20Model.svg)

![Class Diagram 1 - Domain Model](draw.io/ClassDiagram%201.%20Class%20Diagram%20-%20Domain%20Model.svg)

#### 2. Layered Architecture
Menggambarkan arsitektur 5-layer aplikasi (**Web Layer** → **Service Layer** → **DAO / Report / Utility Layer** → **Model Layer**), mencakup `DocxImportService`, `MediaStorage`, `docx_io` (`read_docx_tables`, `build_docx_document`), `BaseDAO` beserta turunannya, serta `LaporanNilaiPDF`.

- Berkas: [`ClassDiagram 2. Class Diagram - Layered Architecture.svg`](draw.io/ClassDiagram%202.%20Class%20Diagram%20-%20Layered%20Architecture.svg)

![Class Diagram 2 - Layered Architecture](draw.io/ClassDiagram%202.%20Class%20Diagram%20-%20Layered%20Architecture.svg)

---

### 8.3 Activity Diagram (11 Diagram)
Sumber: [`draw.io/ActivityDiagram.drawio`](draw.io/ActivityDiagram.drawio)

1. **Melakukan Login (User)** — Alur autentikasi pada Portal Siswa (`/login/siswa`) dan Portal Staf (`/login/staf`), validasi CSRF, pencocokan password `bcrypt`, serta pengalihan ke dashboard sesuai peran.
   - Berkas: [`ActivityDiagram 1. Melakukan Login (User).svg`](draw.io/ActivityDiagram%201.%20Melakukan%20Login%20%28User%29.svg)
   ![Activity Diagram 1 - Melakukan Login (User)](draw.io/ActivityDiagram%201.%20Melakukan%20Login%20%28User%29.svg)

2. **Mengerjakan Ujian (Siswa)** — Alur siswa memilih jadwal aktif, verifikasi token 6 karakter, memuat butir soal bergambar (spesifik jadwal atau fallback mapel), pengerjaan soal (`PG`, `PG_KOMPLEKS`, `BENAR_SALAH`) dengan *timer* & penanda ragu-ragu, hingga pengumpulan ujian.
   - Berkas: [`ActivityDiagram 2. Mengerjakan Ujian (Siswa).svg`](draw.io/ActivityDiagram%202.%20Mengerjakan%20Ujian%20%28Siswa%29.svg)
   ![Activity Diagram 2 - Mengerjakan Ujian (Siswa)](draw.io/ActivityDiagram%202.%20Mengerjakan%20Ujian%20%28Siswa%29.svg)

3. **Menyimpan Jawaban & Nilai Ujian (Sistem)** — Alur evaluasi otomatis di server: validasi sesi & batas waktu (`waktu_selesai`), pemeriksaan kunci tiap soal, penghitungan nilai akhir & status kelulusan terhadap KKM, hingga penyimpanan atomik (`commit`/`rollback`) ke MySQL.
   - Berkas: [`ActivityDiagram 3. Menyimpan Jawaban & Nilai Ujian (Sistem).svg`](draw.io/ActivityDiagram%203.%20Menyimpan%20Jawaban%20%26%20Nilai%20Ujian%20%28Sistem%29.svg)
   ![Activity Diagram 3 - Menyimpan Jawaban & Nilai Ujian (Sistem)](draw.io/ActivityDiagram%203.%20Menyimpan%20Jawaban%20%26%20Nilai%20Ujian%20%28Sistem%29.svg)

4. **Melihat Nilai & Riwayat Ujian (Siswa, Guru, Admin)** — Alur peninjauan nilai instan/riwayat oleh Siswa (beserta kunci & pembahasan), rekap nilai mapel oleh Guru, serta rekap nilai lintas mapel/kelas oleh Admin.
   - Berkas: [`ActivityDiagram 4. Melihat Nilai & Riwayat Ujian (Siswa, Guru, Admin).svg`](draw.io/ActivityDiagram%204.%20Melihat%20Nilai%20%26%20Riwayat%20Ujian%20%28Siswa%2C%20Guru%2C%20Admin%29.svg)
   ![Activity Diagram 4 - Melihat Nilai & Riwayat Ujian (Siswa, Guru, Admin)](draw.io/ActivityDiagram%204.%20Melihat%20Nilai%20%26%20Riwayat%20Ujian%20%28Siswa%2C%20Guru%2C%20Admin%29.svg)

5. **Mengelola Bank Soal (Guru)** — Alur Guru melihat ringkasan bank soal, memfilter/mencari butir soal, membuat/mengedit soal (`PG`, `PG_KOMPLEKS` min. 2 kunci, `BENAR_SALAH`) beserta lampiran gambar soal/opsi, serta menghapus soal.
   - Berkas: [`ActivityDiagram 5. Mengelola Bank Soal (Guru).svg`](draw.io/ActivityDiagram%205.%20Mengelola%20Bank%20Soal%20%28Guru%29.svg)
   ![Activity Diagram 5 - Mengelola Bank Soal (Guru)](draw.io/ActivityDiagram%205.%20Mengelola%20Bank%20Soal%20%28Guru%29.svg)

6. **Mencetak Laporan Hasil Ujian (PDF) (Guru & Admin)** — Alur penyaringan data hasil ujian berdasarkan jadwal/mapel/kelas, normalisasi data, pembuatan dokumen PDF lewat `LaporanNilaiPDF`, hingga pengiriman berkas unduhan ke browser.
   - Berkas: [`ActivityDiagram 6. Mencetak Laporan Hasil Ujian (PDF) (Guru & Admin).svg`](draw.io/ActivityDiagram%206.%20Mencetak%20Laporan%20Hasil%20Ujian%20%28PDF%29%20%28Guru%20%26%20Admin%29.svg)
   ![Activity Diagram 6 - Mencetak Laporan Hasil Ujian (PDF) (Guru & Admin)](draw.io/ActivityDiagram%206.%20Mencetak%20Laporan%20Hasil%20Ujian%20%28PDF%29%20%28Guru%20%26%20Admin%29.svg)

7. **Mengelola Jadwal Ujian (Guru & Admin)** — Alur pembuatan dan pengubahan jadwal ujian (termasuk multi-ujian pada satu mata pelajaran oleh Guru maupun Admin), pengacakan ulang (*regenerate*) token 6 karakter oleh Admin, dan penghapusan jadwal.
   - Berkas: [`ActivityDiagram 7. Mengelola Jadwal Ujian (Guru & Admin).svg`](draw.io/ActivityDiagram%207.%20Mengelola%20Jadwal%20Ujian%20%28Guru%20%26%20Admin%29.svg)
   ![Activity Diagram 7 - Mengelola Jadwal Ujian (Guru & Admin)](draw.io/ActivityDiagram%207.%20Mengelola%20Jadwal%20Ujian%20%28Guru%20%26%20Admin%29.svg)

8. **Mengelola Mata Pelajaran (Admin)** — Alur Admin melihat daftar mata pelajaran, menambah/mengubah kode mapel, nama mapel, dan nilai KKM (validasi rentang `0–100`), serta proteksi penghapusan mapel yang masih terpakai.
   - Berkas: [`ActivityDiagram 8. Mengelola Mata Pelajaran (Admin).svg`](draw.io/ActivityDiagram%208.%20Mengelola%20Mata%20Pelajaran%20%28Admin%29.svg)
   ![Activity Diagram 8 - Mengelola Mata Pelajaran (Admin)](draw.io/ActivityDiagram%208.%20Mengelola%20Mata%20Pelajaran%20%28Admin%29.svg)

9. **Mengelola Data Siswa (Admin)** — Alur Admin memfilter siswa per kelas, menambah/mengubah data akun siswa (NIS, nama, kelas, reset password opsional, status aktif), serta menghapus akun siswa.
   - Berkas: [`ActivityDiagram 9. Mengelola Data Siswa (Admin).svg`](draw.io/ActivityDiagram%209.%20Mengelola%20Data%20Siswa%20%28Admin%29.svg)
   ![Activity Diagram 9 - Mengelola Data Siswa (Admin)](draw.io/ActivityDiagram%209.%20Mengelola%20Data%20Siswa%20%28Admin%29.svg)

10. **Mengelola Data Guru (Admin)** — Alur Admin memfilter guru per mata pelajaran, menambah/mengubah akun guru (NIP, mapel ampuan, reset password opsional, status aktif), serta menghapus akun guru.
    - Berkas: [`ActivityDiagram 10. Mengelola Data Guru (Admin).svg`](draw.io/ActivityDiagram%2010.%20Mengelola%20Data%20Guru%20%28Admin%29.svg)
    ![Activity Diagram 10 - Mengelola Data Guru (Admin)](draw.io/ActivityDiagram%2010.%20Mengelola%20Data%20Guru%20%28Admin%29.svg)

11. **Impor Massal Word (.docx) (Guru & Admin)** — Alur terpadu impor dokumen Word (`.docx`) untuk bank soal (Guru) maupun data siswa/guru (Admin): unduh template resmi, unggah file `.docx`, parsing & validasi ke *staging preview*, lalu konfirmasi simpan ke database atau batalkan (*cleanup staging*).
    - Berkas: [`11. Impor Massal Word (.docx) (Guru & Admin).svg`](draw.io/11.%20Impor%20Massal%20Word%20%28.docx%29%20%28Guru%20%26%20Admin%29.svg)
    ![Activity Diagram 11 - Impor Massal Word (.docx) (Guru & Admin)](draw.io/11.%20Impor%20Massal%20Word%20%28.docx%29%20%28Guru%20%26%20Admin%29.svg)

---

### 8.4 Sequence Diagram (5 Diagram)
Sumber: [`draw.io/SequenceDiagram.drawio`](draw.io/SequenceDiagram.drawio)

1. **Melakukan Login (User)** — Interaksi berurutan antara `Pengguna`, `Sistem (Aplikasi CBT)`, `UserDAO`, `DatabaseConnection`, dan model `User` (`_hydrate_user()` + `verifikasi_password()` dengan `bcrypt`) hingga pengalihan ke dashboard.
   - Berkas: [`SequenceDiagram 1. Melakukan Login (User).svg`](draw.io/SequenceDiagram%201.%20Melakukan%20Login%20%28User%29.svg)
   ![Sequence Diagram 1 - Melakukan Login (User)](draw.io/SequenceDiagram%201.%20Melakukan%20Login%20%28User%29.svg)

2. **Mengerjakan Ujian (Siswa)** — Interaksi `Siswa` dan `Sistem` bersama `JadwalDAO`, `JadwalUjian` (`validasi_token()`), `SoalDAO`, `DatabaseConnection`, dan `Soal` (`_muat_soal_untuk_jadwal()`) saat memulai sesi ruang ujian hingga pengiriman akhir.
   - Berkas: [`SequenceDiagram 2. Mengerjakan Ujian (Siswa).svg`](draw.io/SequenceDiagram%202.%20Mengerjakan%20Ujian%20%28Siswa%29.svg)
   ![Sequence Diagram 2 - Mengerjakan Ujian (Siswa)](draw.io/SequenceDiagram%202.%20Mengerjakan%20Ujian%20%28Siswa%29.svg)

3. **Menyimpan Jawaban & Nilai Ujian** — Interaksi saat `submit_ujian()` dijalankan: validasi batas waktu, pemanggilan `Soal.cek_jawaban()`, pembuatan `JawabanSiswa` dan `HasilUjian.hitung_nilai(kkm)`, serta penyimpanan transaksi `HasilUjianDAO.insert()` ke MySQL.
   - Berkas: [`SequenceDiagram 3. Menyimpan Jawaban & Nilai Ujian.svg`](draw.io/SequenceDiagram%203.%20Menyimpan%20Jawaban%20%26%20Nilai%20Ujian.svg)
   ![Sequence Diagram 3 - Menyimpan Jawaban & Nilai Ujian](draw.io/SequenceDiagram%203.%20Menyimpan%20Jawaban%20%26%20Nilai%20Ujian.svg)

4. **Mencetak Laporan PDF (Guru & Admin)** — Interaksi dari permintaan `unduh_pdf()` hingga `HasilUjianDAO`, `HasilUjian.get_ringkasan()`, kelas abstrak `LaporanGenerator`, dan implementasinya `LaporanNilaiPDF.generate()` (`_buat_tabel()`, `_ringkasan_statistik()`) lalu mengirim PDF ke browser.
   - Berkas: [`SequenceDiagram 4. Mencetak Laporan PDF (Guru & Admin).svg`](draw.io/SequenceDiagram%204.%20Mencetak%20Laporan%20PDF%20%28Guru%20%26%20Admin%29.svg)
   ![Sequence Diagram 4 - Mencetak Laporan PDF (Guru & Admin)](draw.io/SequenceDiagram%204.%20Mencetak%20Laporan%20PDF%20%28Guru%20%26%20Admin%29.svg)

5. **Impor Massal Word (.docx) (Guru & Admin)** — Interaksi lengkap `DocxImportService`, `docx_io` (`read_docx_tables()`), `Staging & MediaStorage` (`uploads/_import_staging/<token>`), dan `SoalService` / `MasterDataService` mulai dari unggah dokumen, halaman *preview*, konfirmasi simpan (atau batal), hingga pembersihan staging.
   - Berkas: [`SequenceDiagram 5. Impor Massal Word (.docx) (Guru & Admin).svg`](draw.io/SequenceDiagram%205.%20Impor%20Massal%20Word%20%28.docx%29%20%28Guru%20%26%20Admin%29.svg)
   ![Sequence Diagram 5 - Impor Massal Word (.docx) (Guru & Admin)](draw.io/SequenceDiagram%205.%20Impor%20Massal%20Word%20%28.docx%29%20%28Guru%20%26%20Admin%29.svg)
