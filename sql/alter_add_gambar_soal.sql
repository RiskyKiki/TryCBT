-- ============================================================
-- MIGRASI: Dukungan upload gambar untuk soal & opsi jawaban
-- Jalankan pada database db_trycbt yang sudah ada sebelumya.
-- ============================================================

USE db_trycbt;

ALTER TABLE `soal`
  ADD COLUMN IF NOT EXISTS `gambar_soal` varchar(255) DEFAULT NULL AFTER `pertanyaan`;

ALTER TABLE `opsi_jawaban`
  ADD COLUMN IF NOT EXISTS `gambar_opsi` varchar(255) DEFAULT NULL AFTER `teks_opsi`;
