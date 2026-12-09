-- ============================================================
-- SEED DATA AWAL DATABASE db_trycbt
-- Password akun uji coba (sudah di-hash dengan bcrypt):
--   - admin     -> admin123
--   - guru_pbo  -> guru123
--   - guru_bd   -> guru123
--   - 2026001   -> siswa123
--   - 2026002   -> siswa123
-- ============================================================

USE db_trycbt;

START TRANSACTION;

-- Kosongkan data lama agar script aman dijalankan ulang saat testing
SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE jawaban_siswa;
TRUNCATE TABLE hasil_ujian;
TRUNCATE TABLE jadwal_ujian;
TRUNCATE TABLE opsi_jawaban;
TRUNCATE TABLE soal;
TRUNCATE TABLE admin;
TRUNCATE TABLE guru;
TRUNCATE TABLE siswa;
TRUNCATE TABLE mapel;
TRUNCATE TABLE `user`;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Data User (Admin, Guru, Siswa)
INSERT INTO `user` (id_user, username, password_hash, nama, role, is_active) VALUES
(1, 'admin',    '$2b$12$rn9VZc7UcRN7p1S585Z84.sU/IXrLebJeIYWuFH8pI.KPqxK.HM2C', 'Administrator TryCBT', 'Admin', 1),
(2, 'guru_pbo', '$2b$12$bvXYSbMyr5pyK3R1xfTuO.0FTPkTAhnr/uANHeCgvKKz5vVXb9P7C', 'Budi Santoso, S.Kom',  'Guru',  1),
(3, 'guru_bd',  '$2b$12$bvXYSbMyr5pyK3R1xfTuO.0FTPkTAhnr/uANHeCgvKKz5vVXb9P7C', 'Siti Aminah, M.Kom',   'Guru',  1),
(4, '2026001',  '$2b$12$motrScxhfusb/DsfhV8hsOyJfykqXTBjwNbf9oTrKRYx//dagb4dC', 'Andi Pratama',         'Siswa', 1),
(5, '2026002',  '$2b$12$motrScxhfusb/DsfhV8hsOyJfykqXTBjwNbf9oTrKRYx//dagb4dC', 'Dewi Lestari',         'Siswa', 1);

-- 2. Data Admin
INSERT INTO admin (id_admin, level_akses) VALUES
(1, 'superadmin');

-- 3. Data Mata Pelajaran
INSERT INTO mapel (id_mapel, kode_mapel, nama_mapel, kkm) VALUES
(1, 'PBO-11', 'Pemrograman Berorientasi Objek', 75.00),
(2, 'BD-11',  'Basis Data',                     75.00);

-- 4. Data Guru
INSERT INTO guru (id_guru, nip, id_mapel) VALUES
(2, '198501012010011001', 1),
(3, '198803152012022002', 2);

-- 5. Data Siswa
INSERT INTO siswa (id_siswa, nis, kelas) VALUES
(4, '2026001', 'XI RPL 1'),
(5, '2026002', 'XI RPL 1');

-- 6. Data Jadwal Ujian (dibuat sebelum soal agar FK soal.id_jadwal valid)
-- Jadwal 1 & 3 dibuat aktif relatif terhadap NOW() agar multi-ujian per mapel langsung bisa diuji siswa (2026001)
-- Jadwal 2 dibuat terjadwal untuk besok
INSERT INTO jadwal_ujian (id_jadwal, id_mapel, nama_ujian, waktu_mulai, waktu_selesai, durasi_menit, token) VALUES
(1, 1, 'Ujian Tengah Semester PBO',       DATE_SUB(NOW(), INTERVAL 1 HOUR), DATE_ADD(NOW(), INTERVAL 7 DAY), 60, 'PBO123'),
(2, 2, 'Ujian Akhir Semester Basis Data', DATE_ADD(NOW(), INTERVAL 1 DAY),  DATE_ADD(NOW(), INTERVAL 8 DAY), 90, 'BD2026'),
(3, 1, 'Ujian Harian 1 PBO',              DATE_SUB(NOW(), INTERVAL 1 HOUR), DATE_ADD(NOW(), INTERVAL 7 DAY), 45, 'PBOUH1');

-- 7. Data Bank Soal (mencakup PG, PG_KOMPLEKS, BENAR_SALAH, gambar_soal, serta id_jadwal)
INSERT INTO soal (id_soal, id_mapel, id_jadwal, jenis_soal, pertanyaan, gambar_soal, bobot, pembahasan) VALUES
(1, 1, 1, 'PG',
 'Konsep PBO yang bertujuan menyembunyikan detail implementasi internal objek dan membatasi akses langsung ke atribut disebut...',
 NULL,
 25.00,
 'Encapsulation (enkapsulasi) membungkus data dan method dalam satu kelas serta membatasi akses menggunakan access modifier.'),
(2, 1, 1, 'PG_KOMPLEKS',
 'Manakah di bawah ini yang termasuk pilar utama dalam Pemrograman Berorientasi Objek (pilih semua yang benar)?',
 NULL,
 50.00,
 'Empat pilar utama PBO adalah Encapsulation, Inheritance, Polymorphism, dan Abstraction.'),
(3, 1, 1, 'BENAR_SALAH',
 'Kelas abstrak (abstract class) di Python dapat diinstansiasi secara langsung menjadi objek tanpa subclass.',
 NULL,
 25.00,
 'Salah. Abstract class yang memiliki abstract method tidak dapat diinstansiasi langsung dan harus diturunkan ke subclass.'),
(4, 2, 2, 'PG',
 'Perintah SQL yang digunakan untuk mengambil data dari satu atau lebih tabel adalah...',
 NULL,
 100.00,
 'SELECT digunakan untuk membaca/mengambil data dari tabel di database relasional.'),
(5, 1, 3, 'PG',
 'Kata kunci di Python untuk mendefinisikan kelas baru adalah...',
 NULL,
 100.00,
 'Keyword class digunakan untuk mendefinisikan blueprint objek baru di Python.');

-- 8. Data Opsi Jawaban
INSERT INTO opsi_jawaban (id_opsi, id_soal, label_opsi, teks_opsi, gambar_opsi, is_kunci) VALUES
-- Opsi Soal 1 (PG)
(1,  1, 'A', 'Inheritance',   NULL, 0),
(2,  1, 'B', 'Encapsulation', NULL, 1),
(3,  1, 'C', 'Polymorphism',  NULL, 0),
(4,  1, 'D', 'Overloading',   NULL, 0),
-- Opsi Soal 2 (PG_KOMPLEKS -> kunci: A, B, D)
(5,  2, 'A', 'Inheritance',   NULL, 1),
(6,  2, 'B', 'Polymorphism',  NULL, 1),
(7,  2, 'C', 'Normalization', NULL, 0),
(8,  2, 'D', 'Encapsulation', NULL, 1),
-- Opsi Soal 3 (BENAR_SALAH -> kunci: B)
(9,  3, 'A', 'Benar', NULL, 0),
(10, 3, 'B', 'Salah', NULL, 1),
-- Opsi Soal 4 (PG -> kunci: A)
(11, 4, 'A', 'SELECT', NULL, 1),
(12, 4, 'B', 'INSERT', NULL, 0),
(13, 4, 'C', 'UPDATE', NULL, 0),
(14, 4, 'D', 'DELETE', NULL, 0),
-- Opsi Soal 5 (PG -> kunci: B)
(15, 5, 'A', 'def',    NULL, 0),
(16, 5, 'B', 'class',  NULL, 1),
(17, 5, 'C', 'struct', NULL, 0),
(18, 5, 'D', 'object', NULL, 0);

-- 9. Contoh Data Hasil Ujian (1 siswa sudah mengerjakan agar menu Riwayat & Cetak PDF bisa langsung diuji)
INSERT INTO hasil_ujian (id_hasil, id_jadwal, id_siswa, nilai_akhir, total_benar, total_salah, status_kelulusan, status_ujian, waktu_selesai) VALUES
(1, 1, 5, 75.00, 2, 1, 'LULUS', 'SELESAI', NOW());

-- 10. Contoh Detail Jawaban Siswa (untuk id_hasil = 1 / Dewi Lestari)
INSERT INTO jawaban_siswa (id_jawaban, id_hasil, id_soal, jawaban_siswa, is_benar, skor_diperoleh, waktu_dijawab) VALUES
(1, 1, 1, 'B',     1, 25.00, NOW()),
(2, 1, 2, 'A,B,D', 1, 50.00, NOW()),
(3, 1, 3, 'A',     0,  0.00, NOW());

COMMIT;
