from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, StyleSheet1, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from model.hasil_ujian import HasilUjian
from report.laporan_generator import LaporanGenerator


class LaporanNilaiPDF(LaporanGenerator):
    """Generator laporan nilai hasil ujian siswa dalam format PDF (ReportLab)."""

    def __init__(
        self,
        judul: str = "Laporan Nilai Hasil Ujian Berdasarkan Siswa",
        subjudul: Optional[str] = None,
    ) -> None:
        self._judul = judul
        self._subjudul = subjudul
        self._styles: StyleSheet1 = getSampleStyleSheet()

    @staticmethod
    def _normalisasi_baris(item: Any) -> dict[str, Any]:
        """Menyeragamkan item HasilUjian atau dict menjadi dictionary siap cetak."""
        if isinstance(item, HasilUjian):
            return item.get_ringkasan()
        if isinstance(item, dict):
            return dict(item)
        raise TypeError("Setiap item data laporan harus berupa dict atau HasilUjian.")

    @staticmethod
    def _format_waktu(waktu: Any) -> str:
        if isinstance(waktu, datetime):
            return waktu.strftime("%d-%m-%Y %H:%M")
        if waktu is None:
            return "-"
        return str(waktu)

    def _ringkasan_statistik(self, data: list[dict[str, Any]]) -> dict[str, Any]:
        """Menghitung statistik ringkas nilai hasil ujian."""
        if not data:
            return {
                "total_data": 0,
                "jumlah_siswa": 0,
                "rata_rata": 0.0,
                "nilai_tertinggi": 0.0,
                "nilai_terendah": 0.0,
                "jumlah_lulus": 0,
                "jumlah_tidak_lulus": 0,
            }

        nilai_list = [float(row.get("nilai_akhir", 0.0)) for row in data]
        identitas_siswa = {
            row.get("id_siswa") or row.get("nis") or row.get("nama_siswa")
            for row in data
            if row.get("id_siswa") or row.get("nis") or row.get("nama_siswa")
        }
        jumlah_lulus = sum(
            1
            for row in data
            if str(row.get("status_kelulusan", "")).strip().upper() == "LULUS"
        )
        total_data = len(data)
        return {
            "total_data": total_data,
            "jumlah_siswa": len(identitas_siswa) if identitas_siswa else total_data,
            "rata_rata": round(sum(nilai_list) / total_data, 2),
            "nilai_tertinggi": round(max(nilai_list), 2),
            "nilai_terendah": round(min(nilai_list), 2),
            "jumlah_lulus": jumlah_lulus,
            "jumlah_tidak_lulus": total_data - jumlah_lulus,
        }

    def _buat_tabel(self, data: list[dict[str, Any]]) -> Table:
        """Membentuk objek Table ReportLab untuk daftar nilai hasil ujian siswa."""
        cell_style = ParagraphStyle(
            "TabelCell",
            parent=self._styles["Normal"],
            fontSize=8.5,
            leading=11,
        )
        header_style = ParagraphStyle(
            "TabelHeader",
            parent=self._styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.white,
        )

        headers = [
            "No",
            "NIS",
            "Nama Siswa",
            "Kelas",
            "Ujian / Mapel",
            "Benar/Salah",
            "Nilai",
            "Status",
            "Waktu Selesai",
        ]
        rows: list[list[Any]] = [[Paragraph(h, header_style) for h in headers]]

        for idx, row in enumerate(data, start=1):
            nis = str(row.get("nis") or row.get("id_siswa") or "-")
            nama_siswa = str(row.get("nama_siswa") or f"Siswa #{row.get('id_siswa', '-')}")
            kelas = str(row.get("kelas") or "-")
            nama_ujian = str(row.get("nama_ujian") or f"Jadwal #{row.get('id_jadwal', '-')}")
            nama_mapel = row.get("nama_mapel")
            label_ujian = f"{nama_ujian}<br/><i>{nama_mapel}</i>" if nama_mapel else nama_ujian

            total_benar = int(row.get("total_benar", 0))
            total_salah = int(row.get("total_salah", 0))
            nilai_akhir = f"{float(row.get('nilai_akhir', 0.0)):.2f}"
            status = str(row.get("status_kelulusan", "-"))
            waktu = self._format_waktu(row.get("waktu_selesai"))

            rows.append(
                [
                    str(idx),
                    nis,
                    Paragraph(nama_siswa, cell_style),
                    kelas,
                    Paragraph(label_ujian, cell_style),
                    f"{total_benar} / {total_salah}",
                    nilai_akhir,
                    status,
                    waktu,
                ]
            )

        col_widths = [
            10 * mm,
            24 * mm,
            45 * mm,
            24 * mm,
            66 * mm,
            24 * mm,
            18 * mm,
            28 * mm,
            32 * mm,
        ]
        table = Table(rows, colWidths=col_widths, repeatRows=1)
        table_style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 1), (-1, -1), 8.5),
            ("ALIGN", (0, 0), (0, -1), "CENTER"),
            ("ALIGN", (1, 0), (1, -1), "CENTER"),
            ("ALIGN", (3, 0), (3, -1), "CENTER"),
            ("ALIGN", (5, 0), (8, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]

        for row_idx, row in enumerate(data, start=1):
            status = str(row.get("status_kelulusan", "")).strip().upper()
            if status == "LULUS":
                table_style.append(("TEXTCOLOR", (7, row_idx), (7, row_idx), colors.HexColor("#15803D")))
                table_style.append(("FONTNAME", (7, row_idx), (7, row_idx), "Helvetica-Bold"))
            elif status == "TIDAK LULUS":
                table_style.append(("TEXTCOLOR", (7, row_idx), (7, row_idx), colors.HexColor("#B91C1C")))
                table_style.append(("FONTNAME", (7, row_idx), (7, row_idx), "Helvetica-Bold"))

        table.setStyle(TableStyle(table_style))
        return table

    def generate(self, data: list[Any], path: str) -> bool:
        """Membuat dokumen PDF laporan nilai hasil ujian siswa ke path tujuan."""
        if not path:
            raise ValueError("Path output file PDF tidak boleh kosong.")

        normalized_data = [self._normalisasi_baris(item) for item in data]
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=landscape(A4),
            leftMargin=13 * mm,
            rightMargin=13 * mm,
            topMargin=14 * mm,
            bottomMargin=14 * mm,
            title=self._judul,
        )

        title_style = ParagraphStyle(
            "JudulLaporan",
            parent=self._styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=18,
            alignment=1,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=4,
        )
        subtitle_style = ParagraphStyle(
            "SubjudulLaporan",
            parent=self._styles["Normal"],
            fontSize=9.5,
            leading=12,
            alignment=1,
            textColor=colors.HexColor("#475569"),
            spaceAfter=10,
        )
        section_style = ParagraphStyle(
            "SectionHeading",
            parent=self._styles["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            textColor=colors.HexColor("#1E3A5F"),
            spaceBefore=10,
            spaceAfter=4,
        )

        elements: list[Any] = [Paragraph(self._judul, title_style)]
        waktu_cetak = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
        subjudul_teks = (
            f"{self._subjudul} | Dicetak: {waktu_cetak}"
            if self._subjudul
            else f"Dicetak pada: {waktu_cetak}"
        )
        elements.append(Paragraph(subjudul_teks, subtitle_style))
        elements.append(Spacer(1, 4))

        if not normalized_data:
            elements.append(
                Paragraph("Belum ada data hasil ujian yang tersedia untuk ditampilkan.", self._styles["Normal"])
            )
        else:
            elements.append(self._buat_tabel(normalized_data))
            stats = self._ringkasan_statistik(normalized_data)
            elements.append(Paragraph("Ringkasan Statistik", section_style))

            summary_rows = [
                ["Jumlah Siswa", str(stats["jumlah_siswa"]), "Rata-rata Nilai", f"{stats['rata_rata']:.2f}"],
                ["Total Ujian Dikerjakan", str(stats["total_data"]), "Nilai Tertinggi", f"{stats['nilai_tertinggi']:.2f}"],
                ["Lulus", str(stats["jumlah_lulus"]), "Nilai Terendah", f"{stats['nilai_terendah']:.2f}"],
                ["Tidak Lulus", str(stats["jumlah_tidak_lulus"]), "", ""],
            ]
            summary_table = Table(summary_rows, colWidths=[45 * mm, 28 * mm, 45 * mm, 28 * mm], hAlign="LEFT")
            summary_table.setStyle(
                TableStyle(
                    [
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            elements.append(summary_table)

        doc.build(elements)
        return output_path.exists() and output_path.stat().st_size > 0
