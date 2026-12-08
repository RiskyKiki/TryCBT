# Ringkasan Progres Proyek TryCBT

Dokumen ini merangkum seluruh progres pengembangan **TryCBT** hingga tahap **Penyelarasan Diagram UML (`draw.io/`) dan Penyempurnaan Dokumentasi Proyek**.

---

## 1. Ringkasan Modul yang Sudah Selesai

1. **Database, Model, DAO, & Service (`sql/`, `model/`, `dao/`, `service/`, `report/`, `util/`)**:
   - Skema MySQL `db_trycbt` (`user`, `siswa`, `guru`, `admin`, `mapel`, `soal`, `opsi_jawaban`, `jadwal_ujian`, `hasil_ujian`, `jawaban_siswa`) beserta data seed awal ([sql/db_trycbt.sql](sql/db_trycbt.sql) & [sql/seed_db_trycbt.sql](sql/seed_db_trycbt.sql)).
   - Entitas domain (`model/`): `User`, `Siswa`, `Guru`, `Admin`, `MataPelajaran`, `Soal`, `OpsiJawaban`, `JadwalUjian`, `HasilUjian`, `JawabanSiswa`.
   - Lapisan akses data (`dao/`): `BaseDAO`, `UserDAO`, `SiswaDAO`, `GuruDAO`, `MapelDAO`, `SoalDAO`, `JadwalDAO`, `HasilUjianDAO`.
   - Lapisan layanan bisnis (`service/`):
     - `AuthService` (autentikasi `bcrypt` & verifikasi status aktif).
     - `UjianService` (daftar ujian aktif, validasi jadwal & token, muat sesi ujian, submit jawaban + validasi batas waktu `waktu_selesai` + grace period, riwayat nilai, dan detail hasil termasuk `kunci_jawaban`).
     - `SoalService` (CRUD bank soal `PG`, `PG_KOMPLEKS`, `BENAR_SALAH` + validasi dan upload/cleanup media gambar soal & opsi via `MediaStorage`).
     - `JadwalService` (CRUD jadwal ujian dan generate ulang token 6 karakter).
     - `MasterDataService` (CRUD data siswa, guru, dan mata pelajaran).
     - `LaporanService` (rekap nilai terfilter jadwal/mapel/siswa/kelas dan ekspor PDF).
   - Generator Laporan PDF (`report/laporan_generator.py`, `report/laporan_nilai_pdf.py`) berbasis ReportLab.

2. **Web Auth & Keamanan Dasar (`web/auth.py`, `web/routes_auth.py`, `web/blueprint.py`, `web/__init__.py`)**:
   - Login terpisah Portal Siswa (`/login/siswa`) dan Portal Staf (`/login/staf`), session management, logout sesuai peran, proteksi `@role_required(...)`, serta halaman error `403` dan `404`.
   - Proteksi CSRF berbasis session (`get_csrf_token`, `validate_csrf_token`, `_protect_csrf`) pada seluruh form POST (otomatis nonaktif saat `TESTING=True` kecuali `CSRF_ENABLED=True`).
   - Helper tampilan: `label_jenis_soal`, `status_jadwal_label`, `get_initials`, `media_url`.
   - Endpoint media terproteksi `/uploads/<path:filename>` hanya untuk pengguna terautentikasi.

3. **Alur Ujian Siswa (`web/routes_siswa.py`, `web/templates/siswa/*`)**:
   - **Dashboard Siswa**: daftar jadwal ujian aktif, input token, status lanjutkan/selesai, dan tabel riwayat nilai.
   - **Ruang Ujian**: dukungan soal `PG`, `PG_KOMPLEKS` (dengan deduplikasi & pengurutan label jawaban), dan `BENAR_SALAH`, pratinjau/zoom gambar soal & opsi, pengatur ukuran font, tandai ragu-ragu, autosave draf di `sessionStorage`, countdown timer (`HH:MM:SS` / `MM:SS`) dengan auto-submit, serta modal konfirmasi selesai.
   - **Nilai Instan**: skor akhir, status kelulusan terhadap KKM, rekap per kategori soal, rincian jawaban lengkap dengan label jenis soal yang ramah, kunci jawaban, dan pembahasan.

4. **Panel Guru (`web/routes_guru.py`, `web/templates/guru/*`)**:
   - **Ringkasan Bank Soal**: KPI jumlah butir soal per tipe, total bobot (disertai pengingat bila total bobot $\ne 100$), dan daftar jadwal ujian mapel terkait dengan status 3 kondisi (`Aktif` / `Akan Datang` / `Selesai`).
   - **Manajemen Butir Soal**: daftar soal dengan filter pencarian & jenis soal, form tambah/edit soal (CRUD + upload/hapus gambar soal & opsi), serta hapus soal.
   - **Rekap Nilai & PDF**: filter jadwal ujian, kelas, dan nama/NIS siswa, rincian jawaban siswa (dengan kunci & pembahasan), serta ekspor PDF terfilter jadwal & kelas.

5. **Panel Admin Penuh (`web/routes_admin.py`, `web/templates/admin/*`)**:
   - **Dashboard Admin**: KPI dinamis (siswa, guru, mapel, kelas, jadwal aktif), tabel kesiapan bank soal per mata pelajaran, dan ringkasan peserta per kelas.
   - **Jadwal & Token Mapel**: tambah, edit, hapus jadwal ujian, serta acak ulang (*regenerate*) token.
   - **Data Siswa & Data Guru**: CRUD akun lengkap, filter pencarian/kelas/mapel, ubah password opsional, serta toggle status aktif login.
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

> *Catatan:* File `.svg` di `draw.io/` merupakan ekspor visual dari versi sebelumnya. Karena tidak ada CLI Draw.io di lingkungan terminal, bila ingin memperbarui pratinjau `.svg`, buka file `.drawio` di VS Code (ekstensi Draw.io) atau diagrams.net lalu ekspor ulang ke SVG.

---

## 3. Daftar Rute Web Aktif (41 URL Rules)

- **Auth & Media:** `/`, `/login`, `/login/siswa`, `/login/staf`, `/logout`, `/uploads/<path:filename>`
- **Siswa:** `/siswa/dashboard`, `/siswa/mulai-ujian`, `/siswa/ujian/<id_jadwal>`, `/siswa/ujian/<id_jadwal>/submit`, `/siswa/hasil/<id_hasil>`
- **Guru:** `/guru/bank-soal`, `/guru/soal`, `/guru/soal/baru`, `/guru/soal/<id_soal>/edit`, `/guru/soal/<id_soal>/hapus`, `/guru/rekap-nilai`, `/guru/rekap-nilai/pdf`, `/guru/hasil/<id_hasil>`
- **Admin:** `/admin/dashboard`, `/admin/jadwal`, `/admin/jadwal/tambah`, `/admin/jadwal/<id_jadwal>/edit`, `/admin/jadwal/<id_jadwal>/token`, `/admin/jadwal/<id_jadwal>/hapus`, `/admin/siswa`, `/admin/siswa/tambah`, `/admin/siswa/<id_siswa>/edit`, `/admin/siswa/<id_siswa>/hapus`, `/admin/guru`, `/admin/guru/tambah`, `/admin/guru/<id_guru>/edit`, `/admin/guru/<id_guru>/hapus`, `/admin/mapel`, `/admin/mapel/tambah`, `/admin/mapel/<id_mapel>/edit`, `/admin/mapel/<id_mapel>/hapus`, `/admin/rekap-nilai`, `/admin/rekap-nilai/pdf`, `/admin/hasil/<id_hasil>`

---

## 4. Status Pengujian

- **Unit Test (`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`):**
  - **31 test lulus (`OK`)**:
    - `tests/test_soal_gambar.py` (6 test — termasuk `test_drawio_xml_valid`)
    - `tests/test_web_auth.py` (9 test)
    - `tests/test_web_siswa.py` (5 test)
    - `tests/test_web_guru.py` (5 test)
    - `tests/test_web_admin.py` (6 test)
  - *Catatan:* Pengujian web memakai in-memory/fake DAO dan temporary storage agar terisolasi tanpa ketergantungan pada MySQL aktif.

---

## 5. Rencana Lanjutan (Opsional / Pengembangan Berikutnya)

1. **Pengujian End-to-End (E2E) langsung dengan MySQL XAMPP aktif** untuk memverifikasi seluruh transaksi SQL nyata.
2. **Fitur Lanjutan Opsional** (berdasarkan mockup referensi UI):
   - *Live Monitoring* peserta ujian secara real-time dengan autosave jawaban ke database (`status_ujian='SEDANG_MENGERJAKAN'`).
   - *Analisis Butir Soal* (sebaran pemilih opsi A/B/C/D per soal pada panel Guru).
3. **Penyempurnaan Operasional Lab Offline**: mengunduh aset Tailwind CSS/ikon/font ke `web/static/` agar aplikasi tampil penuh tanpa koneksi internet.
