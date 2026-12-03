# TryCBT

Aplikasi **TryCBT** berbasis Python dengan database MySQL/MariaDB.

Panduan di bawah ini menjelaskan langkah-langkah menjalankan proyek setelah melakukan `git clone` atau `git pull`.

---

## Prasyarat

Pastikan perangkat lunak berikut sudah terpasang di sistem Anda:

- **Python 3** (lingkungan pengembangan proyek ini menggunakan Python 3.14) dan `pip`
- **MySQL / MariaDB** (misalnya melalui **XAMPP**)
- **Git**

---

## Langkah-langkah Menjalankan Program (Setelah `git pull`)

### 1. Masuk ke Direktori Proyek

```bash
cd TryCBT
```

### 2. Buat dan Aktifkan Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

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

> Jika PowerShell menolak menjalankan script aktivasi karena *Execution Policy*, jalankan terlebih dahulu:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

### 3. Install Dependencies

Setelah virtual environment aktif, install seluruh library yang dibutuhkan dari `requirements.txt`:

```bash
pip install -r requirements.txt
```

### 4. Setup Database MySQL / MariaDB

1. Jalankan service **MySQL** (misalnya melalui **XAMPP Control Panel** -> klik **Start** pada **MySQL**).
2. Import skema database dari [`sql/db_trycbt.sql`](sql/db_trycbt.sql).
3. *(Opsional, disarankan untuk pengujian)* Import data awal dari [`sql/seed_db_trycbt.sql`](sql/seed_db_trycbt.sql).

Anda dapat mengimpor melalui **phpMyAdmin** (`Import` -> pilih file `.sql`) atau melalui terminal/CLI `mysql`:

```bash
mysql -u root -p < sql/db_trycbt.sql
mysql -u root -p db_trycbt < sql/seed_db_trycbt.sql
```

*(Kosongkan password dan tekan Enter jika MySQL lokal Anda tidak menggunakan password.)*

> **Catatan (Linux/macOS):** `sql/db_trycbt.sql` membuat database bernama `db_TryCBT`, sedangkan `sql/seed_db_trycbt.sql` dan `util/database_connection.py` menggunakan `db_trycbt`. Di Windows (XAMPP/MariaDB) nama database bersifat *case-insensitive*, namun pada sistem operasi yang *case-sensitive* pastikan database yang digunakan bernama `db_trycbt`.

### 5. Sesuaikan Konfigurasi Koneksi Database

Buka file [`util/database_connection.py`](util/database_connection.py) dan pastikan pengaturannya sesuai dengan konfigurasi MySQL lokal Anda:

```python
HOST = "localhost"
PORT = 3306
USER = "root"
PASSWORD = ""
DATABASE = "db_trycbt"
```

Ubah `HOST`, `PORT`, `USER`, atau `PASSWORD` bila berbeda di komputer Anda.

### 6. Jalankan Program

Pastikan virtual environment masih aktif, lalu jalankan:

```bash
python main.py
```

---

## Akun Uji Coba (Jika Mengimpor `seed_db_trycbt.sql`)

| Role  | Username   | Password   |
| ----- | ---------- | ---------- |
| Admin | `admin`    | `admin123` |
| Guru  | `guru_pbo` | `guru123`  |
| Guru  | `guru_bd`  | `guru123`  |
| Siswa | `2026001`  | `siswa123` |
| Siswa | `2026002`  | `siswa123` |

---

## Catatan Status Pengembangan

Saat ini [`main.py`](main.py) masih berupa placeholder awal (`print("Hallo")`), sementara komponen database (`sql/`), koneksi (`util/database_connection.py`), `model/`, dan `dao/` sudah tersedia di repositori.
