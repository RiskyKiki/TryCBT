# Ringkasan Progres Proyek TryCBT

Dokumen ini merangkum seluruh progres pengembangan **TryCBT** hingga tahap **Multi-Ujian per Mata Pelajaran, Impor Massal Word (`.docx`) dengan Preview, serta Penyempurnaan Tampilan & Skema SQL**.

---

## 1. Ringkasan Modul yang Sudah Selesai

1. **Database, Model, DAO, & Service (`sql/`, `model/`, `dao/`, `service/`, `report/`, `util/`)**:
   - Skema MySQL `db_trycbt` (`user`, `siswa`, `guru`, `admin`, `mapel`, `soal`, `opsi_jawaban`, `jadwal_ujian`, `hasil_ujian`, `jawaban_siswa`) beserta data seed awal ([sql/db_trycbt.sql](sql/db_trycbt.sql) & [sql/seed_db_trycbt.sql](sql/seed_db_trycbt.sql)). Skema `sql/db_trycbt.sql` sudah konsisten memakai nama database `db_trycbt`, menyertakan kolom `gambar_soal` serta `id_jadwal` + relasi `fk_soal_jadwal` pada tabel `soal` (skrip migrasi terpisah `alter_add_gambar_soal.sql` sudah dilebur dan dihapus), dan `sql/seed_db_trycbt.sql` menyediakan 3 jadwal ujian termasuk 2 jadwal aktif untuk mapel PBO (`UTS PBO` token `PBO123` dan `Ujian Harian 1 PBO` token `PBOUH1`) guna pengujian multi-ujian.
   - Entitas domain (`model/`): `User`, `Siswa`, `Guru`, `Admin`, `MataPelajaran`, `Soal` (termasuk atribut `id_jadwal`), `OpsiJawaban`, `JadwalUjian`, `HasilUjian`, `JawabanSiswa`.
   - Lapisan akses data (`dao/`): `BaseDAO`, `UserDAO`, `SiswaDAO`, `GuruDAO`, `MapelDAO`, `SoalDAO` (termasuk `find_by_jadwal` & `find_by_mapel_unassigned`), `JadwalDAO`, `HasilUjianDAO`.
   - Lapisan layanan bisnis (`service/`):
     - `AuthService` (autentikasi `bcrypt` & verifikasi status aktif).
     - `UjianService` (daftar ujian aktif, validasi jadwal & token, muat sesi ujian dengan `_muat_soal_untuk_jadwal` untuk isolasi soal per jadwal & fallback soal umum mapel, submit jawaban + validasi batas waktu `waktu_selesai` + grace period, riwayat nilai, dan detail hasil termasuk `kunci_jawaban`).
     - `SoalService` (CRUD bank soal `PG`, `PG_KOMPLEKS`, `BENAR_SALAH`, `daftar_soal_by_jadwal`, validasi `id_jadwal` sesuai mapel, aturan `PG_KOMPLEKS` minimal 2 kunci benar, serta validasi dan upload/cleanup media gambar soal & opsi via `MediaStorage`).
     - `DocxImportService` (`service/docx_import_service.py`) & `util/docx_io.py`: generator template & parser tabel + gambar tertanam `.docx` menggunakan pustaka standar Python tanpa dependensi eksternal, dilengkapi staging preview berbasis token di `uploads/_import_staging/<token>` dengan TTL dan verifikasi kepemilikan sesi.
     - `JadwalService` (CRUD jadwal ujian dan generate ulang token 6 karakter).
     - `MasterDataService` (CRUD data siswa, guru, dan mata pelajaran).
     - `LaporanService` (rekap nilai terfilter jadwal/mapel/siswa/kelas dan ekspor PDF).
   - Generator Laporan PDF (`report/laporan_generator.py`, `report/laporan_nilai_pdf.py`) berbasis ReportLab.

2. **Web Auth & Keamanan Dasar (`web/auth.py`, `web/routes_auth.py`, `web/blueprint.py`, `web/__init__.py`)**:
   - Login terpisah Portal Siswa (`/login/siswa`) dan Portal Staf (`/login/staf`), pembaruan tampilan login ([login_siswa.html](web/templates/auth/login_siswa.html), [login_guru_admin.html](web/templates/auth/login_guru_admin.html)) dengan pembersihan referensi "TKA" dan penggunaan ilustrasi lokal (`web/static/images/login-siswa-ilustrasi.png` & `web/static/images/login-staf-ilustrasi.png`), session management, logout sesuai peran, proteksi `@role_required(...)`, serta halaman error `403` dan `404`.
   - Proteksi CSRF berbasis session (`get_csrf_token`, `validate_csrf_token`, `_protect_csrf`) pada seluruh form POST (otomatis nonaktif saat `TESTING=True` kecuali `CSRF_ENABLED=True`).
   - Helper tampilan & bersama di `web/blueprint.py`: `label_jenis_soal`, `status_jadwal_label`, `get_initials`, `media_url`, `current_app_docx_import_service`, `parse_datetime_local`, dan `parse_positive_int`.
   - Endpoint media terproteksi `/uploads/<path:filename>` hanya untuk pengguna terautentikasi.

3. **Alur Ujian Siswa (`web/routes_siswa.py`, `web/templates/siswa/*`)**:
   - **Dashboard Siswa**: daftar jadwal ujian aktif, input token, status lanjutkan/selesai, dan tabel riwayat nilai.
   - **Ruang Ujian**: dukungan soal `PG`, `PG_KOMPLEKS` (dengan deduplikasi & pengurutan label jawaban), dan `BENAR_SALAH`, pratinjau/zoom gambar soal & opsi, pengatur ukuran font, tandai ragu-ragu, autosave draf di `sessionStorage`, countdown timer (`HH:MM:SS` / `MM:SS`) dengan auto-submit, serta modal konfirmasi selesai.
   - **Nilai Instan**: skor akhir, status kelulusan terhadap KKM, rekap per kategori soal, rincian jawaban lengkap dengan label jenis soal yang ramah, kunci jawaban, dan pembahasan.

4. **Panel Guru (`web/routes_guru.py`, `web/templates/guru/*`)**:
   - **Ringkasan Bank Soal & Multi-Ujian per Mapel**: KPI jumlah butir soal per tipe, total bobot (disertai pengingat bila total bobot $\ne 100$), tambah jadwal ujian langsung dari panel Bank Soal (`/guru/ujian/tambah`), dan daftar jadwal ujian mapel terkait dengan status 3 kondisi (`Aktif` / `Akan Datang` / `Selesai`).
   - **Manajemen Butir Soal**: daftar soal dengan filter pencarian, jenis soal, serta filter/pengaitan `id_jadwal`, form tambah/edit soal (CRUD + upload/hapus gambar soal & opsi), serta hapus soal.
   - **Impor Bank Soal Word (`.docx`)**: unduh template `.docx`, upload dokumen 1 tabel per soal (beserta gambar tertanam di pertanyaan/opsi), pratinjau hasil validasi & media staging, lalu konfirmasi simpan ke jadwal ujian terpilih atau batal.
   - **Rekap Nilai & PDF**: filter jadwal ujian, kelas, dan nama/NIS siswa, rincian jawaban siswa (dengan kunci & pembahasan), serta ekspor PDF terfilter jadwal & kelas.

5. **Panel Admin Penuh (`web/routes_admin.py`, `web/templates/admin/*`)**:
   - **Dashboard Admin**: KPI dinamis (siswa, guru, mapel, kelas, jadwal aktif), tabel kesiapan bank soal per mata pelajaran, dan ringkasan peserta per kelas.
   - **Jadwal & Token Mapel**: tambah, edit, hapus jadwal ujian, serta acak ulang (*regenerate*) token.
   - **Data Siswa & Data Guru**: CRUD akun lengkap, filter pencarian/kelas/mapel, ubah password opsional, toggle status aktif login, serta **Impor Massal Data Siswa & Data Guru (`.docx`)** (unduh template resmi, upload tabel data `.docx`, pratinjau validasi duplikasi NIS/NIP/Username, validasi Kode Mapel, dan status aktif, lalu konfirmasi simpan massal atau batal).
   - **Mata Pelajaran**: CRUD kode mapel, nama mapel, dan KKM beserta ringkasan jumlah guru/soal/jadwal.
   - **Rekap Nilai Sekolah & PDF**: rekap nilai lintas mata pelajaran, jadwal, dan kelas, detail jawaban siswa, serta ekspor PDF laporan sekolah.

---

## 2. Hasil Audit & Penyelarasan Diagram UML (`draw.io/`)

Seluruh file diagram sumber di folder `draw.io/` telah diaudit dan diselaraskan agar sesuai dengan implementasi aplikasi aktual:

1. **`draw.io/UsecaseDiagram.drawio`**:
   - Menghapus relasi `Admin` → `Mengelola Bank Soal` karena pada aplikasi aktual pengelolaan bank soal (`/guru/soal/*`) khusus untuk `Guru` (Admin memantau kesiapan bank soal secara *read-only* di Dashboard Admin).
   - Memperbarui label `Melakukan Login` menjadi `Melakukan Login & Logout`.
2. **`draw.io/ClassDiagram.drawio`**:
   - **Halaman 1 (`Domain Model`)**: menyelaraskan atribut dan method pada `Siswa`, `Guru`, `Admin`, `MataPelajaran` (`daftar_soal`), `Soal` (`opsi_jawaban`), `HasilUjian` (`daftar_jawaban`), `JawabanSiswa` (`soal`, menghapus `simpan_jawaban()` yang tidak ada di dataclass), `LaporanGenerator` (`format_laporan`), dan `LaporanNilaiPDF` (`_subjudul`, `_normalisasi_baris`).
   - **Halaman 2 (`Layered Architecture`)**: memperbarui dari 3-layer menjadi arsitektur 5-layer lengkap (`Web Layer` → `Service Layer` → `DAO / Report / Utility Layer` → `Model Layer`) sesuai struktur `web/`, `service/`, `dao/`, `report/`, `util/`, dan `model/`.
3. **`draw.io/ActivityDiagram.drawio`**:
   - Menyelaraskan seluruh 10 diagram aktivitas dengan alur web Flask aktual (pemisahan Portal Siswa vs Staf, validasi CSRF, `UjianService`, `SoalService`, `JadwalService`, `MasterDataService`, `LaporanService`, penyempurnaan alur simpan hasil ujian `status_ujian='SELESAI'`, serta membatasi Diagram 5 khusus untuk `Guru`).
4. **`draw.io/SequenceDiagram.drawio`**:
   - Menyelaraskan 4 diagram sequence (`Login`, `Mengerjakan Ujian`, `Menyimpan Jawaban & Nilai`, `Mencetak Laporan PDF (Guru & Admin)`) dengan signature method service/DAO dan route web aktual.

> *Catatan:* File `.svg` di `draw.io/` merupakan ekspor visual dari versi sebelumnya. Karena tidak ada CLI Draw.io di lingkungan terminal, bila ingin memperbarui pratinjau `.svg`, buka file `.drawio` di VS Code (ekstensi Draw.io) atau diagrams.net lalu ekspor ulang ke SVG. Selain itu, penyelarasan UML terakhir dilakukan sebelum penambahan `soal.id_jadwal` dan fitur impor `.docx` (`DocxImportService`, `util/docx_io.py`), sehingga diagram perlu disinkronkan ulang setelah rancangan akhir fitur impor selesai.

---

## 3. Daftar Rute Web Aktif (57 URL Rules)

- **Auth & Media (6):** `/`, `/login`, `/login/siswa`, `/login/staf`, `/logout`, `/uploads/<path:filename>`
- **Siswa (5):** `/siswa/dashboard`, `/siswa/mulai-ujian`, `/siswa/ujian/<id_jadwal>`, `/siswa/ujian/<id_jadwal>/submit`, `/siswa/hasil/<id_hasil>`
- **Guru (15):** `/guru/bank-soal`, `/guru/ujian/tambah`, `/guru/soal`, `/guru/soal/baru`, `/guru/soal/<id_soal>/edit`, `/guru/soal/<id_soal>/hapus`, `/guru/soal/template-docx`, `/guru/soal/import`, `/guru/soal/import/preview/<token>`, `/guru/soal/import/preview/<token>/media/<path:filename>`, `/guru/soal/import/confirm/<token>`, `/guru/soal/import/cancel/<token>`, `/guru/rekap-nilai`, `/guru/rekap-nilai/pdf`, `/guru/hasil/<id_hasil>`
- **Admin (31):** `/admin/dashboard`, `/admin/jadwal`, `/admin/jadwal/tambah`, `/admin/jadwal/<id_jadwal>/edit`, `/admin/jadwal/<id_jadwal>/token`, `/admin/jadwal/<id_jadwal>/hapus`, `/admin/siswa`, `/admin/siswa/tambah`, `/admin/siswa/<id_siswa>/edit`, `/admin/siswa/<id_siswa>/hapus`, `/admin/siswa/template-docx`, `/admin/siswa/import`, `/admin/siswa/import/preview/<token>`, `/admin/siswa/import/confirm/<token>`, `/admin/siswa/import/cancel/<token>`, `/admin/guru`, `/admin/guru/tambah`, `/admin/guru/<id_guru>/edit`, `/admin/guru/<id_guru>/hapus`, `/admin/guru/template-docx`, `/admin/guru/import`, `/admin/guru/import/preview/<token>`, `/admin/guru/import/confirm/<token>`, `/admin/guru/import/cancel/<token>`, `/admin/mapel`, `/admin/mapel/tambah`, `/admin/mapel/<id_mapel>/edit`, `/admin/mapel/<id_mapel>/hapus`, `/admin/rekap-nilai`, `/admin/rekap-nilai/pdf`, `/admin/hasil/<id_hasil>`

---

## 4. Status Pengujian

- **Unit Test (`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`):**
  - **38 test lulus (`OK`)**:
    - `tests/test_docx_import_dan_multi_ujian.py` (6 test)
    - `tests/test_soal_gambar.py` (6 test — termasuk `test_drawio_xml_valid`)
    - `tests/test_web_auth.py` (10 test)
    - `tests/test_web_siswa.py` (5 test)
    - `tests/test_web_guru.py` (5 test)
    - `tests/test_web_admin.py` (6 test)
  - *Catatan:* Pengujian web memakai in-memory/fake DAO dan temporary storage agar terisolasi tanpa ketergantungan pada MySQL aktif.

---

## 5. Rencana Lanjutan (Opsional / Pengembangan Berikutnya)

1. **Penyempurnaan / Perubahan Logika Upload (Impor Soal, Guru, dan Siswa)** sesuai penyesuaian aturan parsing, duplikasi/update, atau format dokumen yang dibutuhkan.
2. **Pengujian End-to-End (E2E) langsung dengan MySQL XAMPP aktif** untuk memverifikasi seluruh transaksi SQL nyata.
3. **Penyelarasan Ulang Diagram UML (`draw.io/`)** pasca-perubahan fitur impor massal & multi-ujian (`soal.id_jadwal`, `DocxImportService`, `util/docx_io.py`).
4. **Fitur Lanjutan Opsional** (berdasarkan mockup referensi UI):
   - *Live Monitoring* peserta ujian secara real-time dengan autosave jawaban ke database (`status_ujian='SEDANG_MENGERJAKAN'`).
   - *Analisis Butir Soal* (sebaran pemilih opsi A/B/C/D per soal pada panel Guru).
5. **Penyempurnaan Operasional Lab Offline**: mengunduh aset Tailwind CSS/ikon/font ke `web/static/` agar aplikasi tampil penuh tanpa koneksi internet.
