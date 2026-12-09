from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import time
from typing import Any, Optional
from uuid import uuid4

from model.guru import Guru
from model.mata_pelajaran import MataPelajaran
from model.opsi_jawaban import OpsiJawaban
from service.exceptions import AuthorizationError, NotFoundError, ServiceError, ValidationError
from service.master_data_service import MasterDataService
from service.soal_service import SoalService
from util.docx_io import DocxCell, DocxTable, build_docx_document, read_docx_tables
from util.media_storage import MediaStorage


class DocxImportService:
    """Service impor massal Bank Soal, Data Siswa, dan Data Guru melalui file Word (.docx) dengan preview."""

    _OPSI_LABELS: tuple[str, ...] = ("A", "B", "C", "D", "E")
    _TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")
    _FILENAME_RE = re.compile(r"^[a-zA-Z0-9_.-]+$")

    def __init__(
        self,
        media_storage: Optional[MediaStorage] = None,
        staging_ttl_seconds: int = 7200,
    ) -> None:
        self._media_storage = media_storage or MediaStorage()
        self._staging_root = (self._media_storage.upload_root / "_import_staging").resolve()
        self._ttl = max(60, int(staging_ttl_seconds))

    # ------------------------------------------------------------------
    # Manajemen Staging & Keamanan Token Preview
    # ------------------------------------------------------------------
    def _purge_expired_staging(self) -> None:
        if not self._staging_root.is_dir():
            return
        batas = time.time() - self._ttl
        for item in self._staging_root.iterdir():
            if not item.is_dir():
                continue
            try:
                if item.stat().st_mtime < batas:
                    shutil.rmtree(item, ignore_errors=True)
            except OSError:
                continue

    def _resolve_staging_dir(self, token: str) -> Path:
        bersih = (token or "").strip().lower()
        if not self._TOKEN_RE.fullmatch(bersih):
            raise NotFoundError("Sesi preview import tidak ditemukan atau tidak valid.")
        target = (self._staging_root / bersih).resolve()
        if self._staging_root not in target.parents:
            raise NotFoundError("Sesi preview import tidak valid.")
        if not target.is_dir():
            raise NotFoundError("Sesi preview import sudah kedaluwarsa atau telah selesai diproses.")
        return target

    def _create_staging_dir(self) -> tuple[str, Path]:
        self._purge_expired_staging()
        self._staging_root.mkdir(parents=True, exist_ok=True)
        token = uuid4().hex
        staging_dir = (self._staging_root / token).resolve()
        staging_dir.mkdir(parents=True, exist_ok=True)
        return token, staging_dir

    def _write_manifest(self, staging_dir: Path, manifest: dict[str, Any]) -> None:
        (staging_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load_preview(
        self,
        token: str,
        owner_user_id: int,
        owner_role: str,
        import_type: str,
    ) -> dict[str, Any]:
        """Memuat manifest preview dari staging dan memverifikasi kepemilikan sesi."""
        staging_dir = self._resolve_staging_dir(token)
        manifest_path = staging_dir / "manifest.json"
        if not manifest_path.is_file():
            raise NotFoundError("Data preview import tidak ditemukan.")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise NotFoundError("Data preview import rusak atau tidak dapat dibaca.") from exc

        if manifest.get("import_type") != import_type:
            raise NotFoundError("Tipe sesi preview import tidak sesuai.")
        if manifest.get("owner_user_id") != owner_user_id or manifest.get("owner_role") != owner_role:
            raise AuthorizationError("Anda tidak berhak mengakses sesi preview import ini.")
        return manifest

    def get_preview_image_path(
        self,
        token: str,
        filename: str,
        owner_user_id: int,
        owner_role: str,
    ) -> Path:
        """Mengembalikan path gambar staging untuk ditampilkan pada halaman preview soal."""
        self.load_preview(
            token=token,
            owner_user_id=owner_user_id,
            owner_role=owner_role,
            import_type="soal",
        )
        bersih = (filename or "").strip()
        if not self._FILENAME_RE.fullmatch(bersih) or bersih == "manifest.json":
            raise NotFoundError("Nama file media preview tidak valid.")
        staging_dir = self._resolve_staging_dir(token)
        target = (staging_dir / bersih).resolve()
        if target.parent != staging_dir or not target.is_file():
            raise NotFoundError("Gambar preview tidak ditemukan.")
        return target

    def cancel_preview(
        self,
        token: str,
        owner_user_id: int,
        owner_role: str,
        import_type: str,
    ) -> None:
        """Membatalkan sesi preview dan menghapus seluruh berkas staging sementara."""
        self.load_preview(
            token=token,
            owner_user_id=owner_user_id,
            owner_role=owner_role,
            import_type=import_type,
        )
        staging_dir = self._resolve_staging_dir(token)
        shutil.rmtree(staging_dir, ignore_errors=True)

    # ------------------------------------------------------------------
    # Generator Template Word (.docx)
    # ------------------------------------------------------------------
    def generate_template_soal(self) -> bytes:
        """Menghasilkan file template Word (.docx) untuk impor bank soal (PG, PGK, Benar/Salah)."""
        intro = [
            "Petunjuk Pengisian:",
            "1. Setiap 1 tabel mewakili 1 butir soal. Salin tabel di bawah untuk menambah soal baru.",
            "2. Jenis soal: PG (1 kunci benar), PGK (minimal 2 kunci benar), atau BS / BENAR_SALAH (2 opsi A & B, 1 kunci benar).",
            "3. Pertanyaan dan Opsi A-E boleh berisi teks saja, gambar saja (paste/sisipkan gambar langsung di kolom Isi), atau kombinasi teks dan gambar.",
            "4. Kunci jawaban: tulis huruf opsi (misal: B untuk PG/BS, atau A,B,D untuk PGK).",
        ]
        tables = [
            [
                ["Field", "Isi (Contoh 1: Pilihan Ganda Tunggal)"],
                ["Jenis", "PG"],
                ["Bobot", "25"],
                ["Pertanyaan", "Konsep PBO yang menyembunyikan detail implementasi internal objek disebut..."],
                ["Opsi A", "Inheritance"],
                ["Opsi B", "Encapsulation"],
                ["Opsi C", "Polymorphism"],
                ["Opsi D", "Abstraction"],
                ["Opsi E", ""],
                ["Kunci", "B"],
                ["Pembahasan", "Encapsulation membungkus atribut dan method serta membatasi akses langsung."],
            ],
            [
                ["Field", "Isi (Contoh 2: Pilihan Ganda Kompleks / PGK)"],
                ["Jenis", "PGK"],
                ["Bobot", "50"],
                ["Pertanyaan", "Pilih pernyataan yang termasuk pilar utama Pemrograman Berorientasi Objek!"],
                ["Opsi A", "Inheritance"],
                ["Opsi B", "Polymorphism"],
                ["Opsi C", "Normalization"],
                ["Opsi D", "Encapsulation"],
                ["Opsi E", ""],
                ["Kunci", "A, B, D"],
                ["Pembahasan", "Empat pilar utama PBO adalah Encapsulation, Inheritance, Polymorphism, dan Abstraction."],
            ],
            [
                ["Field", "Isi (Contoh 3: Benar / Salah)"],
                ["Jenis", "BENAR_SALAH"],
                ["Bobot", "25"],
                ["Pertanyaan", "Abstract class di Python dapat langsung diinstansiasi tanpa subclass."],
                ["Opsi A", "Benar"],
                ["Opsi B", "Salah"],
                ["Opsi C", ""],
                ["Opsi D", ""],
                ["Opsi E", ""],
                ["Kunci", "B"],
                ["Pembahasan", "Salah. Abstract class yang memiliki abstract method harus diturunkan ke subclass."],
            ],
        ]
        return build_docx_document(
            title="Template Import Bank Soal — TryCBT",
            intro_lines=intro,
            tables=tables,
            table_titles=["Contoh Soal 1 (PG)", "Contoh Soal 2 (PGK)", "Contoh Soal 3 (Benar / Salah)"],
            first_row_header=True,
            col_widths_dxa=[2200, 6800],
        )

    def generate_template_siswa(self) -> bytes:
        """Menghasilkan file template Word (.docx) untuk impor massal data siswa."""
        intro = [
            "Petunjuk Pengisian:",
            "1. Isi data akun siswa pada baris tabel di bawah header (hapus/ganti baris contoh terlebih dahulu).",
            "2. Kolom wajib: Nama Lengkap, NIS, Kelas, dan Password.",
            "3. Jika kolom Username dikosongkan, sistem otomatis menggunakan NIS sebagai username login.",
            "4. Kolom Status diisi Aktif atau Nonaktif (kosong = Aktif).",
        ]
        rows = [
            ["No", "Nama Lengkap", "NIS", "Kelas", "Username", "Password", "Status"],
            ["1", "Andi Pratama", "2026101", "5A", "2026101", "siswa123", "Aktif"],
            ["2", "Siti Rahma", "2026102", "5A", "", "siswa123", "Aktif"],
        ]
        return build_docx_document(
            title="Template Import Data Siswa — TryCBT",
            intro_lines=intro,
            tables=[rows],
            first_row_header=True,
            col_widths_dxa=[500, 2200, 1200, 1000, 1300, 1400, 1400],
        )

    def generate_template_guru(self, daftar_mapel: Optional[list[MataPelajaran]] = None) -> bytes:
        """Menghasilkan file template Word (.docx) untuk impor massal data guru."""
        intro = [
            "Petunjuk Pengisian:",
            "1. Isi data akun guru pada baris tabel di bawah header (hapus/ganti baris contoh terlebih dahulu).",
            "2. Kolom wajib: Nama Lengkap, NIP, Kode Mapel, dan Password.",
            "3. Jika kolom Username dikosongkan, sistem otomatis menggunakan NIP sebagai username login.",
            "4. Kolom Status diisi Aktif atau Nonaktif (kosong = Aktif).",
        ]
        if daftar_mapel:
            daftar_kode = ", ".join(f"{m.kode_mapel} ({m.nama_mapel})" for m in daftar_mapel)
            intro.append(f"Daftar Kode Mapel terdaftar saat ini: {daftar_kode}")

        kode_contoh_1 = daftar_mapel[0].kode_mapel if daftar_mapel else "PBO-11"
        kode_contoh_2 = (
            daftar_mapel[1].kode_mapel
            if daftar_mapel and len(daftar_mapel) > 1
            else kode_contoh_1
        )
        rows = [
            ["No", "Nama Lengkap", "NIP", "Kode Mapel", "Username", "Password", "Status"],
            ["1", "Budi Santoso, S.Kom", "198501012010011001", kode_contoh_1, "guru_budi", "guru123", "Aktif"],
            ["2", "Siti Aminah, M.Kom", "198803152012022002", kode_contoh_2, "", "guru123", "Aktif"],
        ]
        return build_docx_document(
            title="Template Import Data Guru — TryCBT",
            intro_lines=intro,
            tables=[rows],
            first_row_header=True,
            col_widths_dxa=[500, 2000, 1600, 1300, 1300, 1200, 1100],
        )

    # ------------------------------------------------------------------
    # Parser & Preview Bank Soal (.docx)
    # ------------------------------------------------------------------
    @staticmethod
    def _validate_docx_filename(filename: Optional[str]) -> str:
        nama = (filename or "dokumen.docx").strip()
        if filename and not nama.lower().endswith(".docx"):
            raise ValidationError("Format file harus berupa dokumen Word (.docx).")
        return nama

    @staticmethod
    def _normalize_key(raw: str) -> str:
        return re.sub(r"\s+", " ", (raw or "").strip().rstrip(":").lower())

    @staticmethod
    def _normalize_jenis_soal(raw: str) -> Optional[str]:
        val = re.sub(r"[\s_\-/]+", " ", (raw or "").strip().upper())
        if val in {"PG", "PILIHAN GANDA", "PILIHAN GANDA TUNGGAL"}:
            return "PG"
        if val in {"PGK", "PG KOMPLEKS", "PILIHAN GANDA KOMPLEKS"}:
            return "PG_KOMPLEKS"
        if val in {"BS", "B S", "BENAR SALAH"}:
            return "BENAR_SALAH"
        return None

    @staticmethod
    def _parse_kunci_tokens(raw: str) -> list[str]:
        if not raw:
            return []
        tokens = [t.strip().upper() for t in re.split(r"[,;/\s]+", raw) if t.strip()]
        hasil: list[str] = []
        for tok in tokens:
            if tok not in hasil:
                hasil.append(tok)
        return hasil

    def _stage_image(
        self,
        cell: DocxCell,
        staging_dir: Path,
        prefix: str,
        errors: list[str],
        konteks_label: str,
    ) -> Optional[str]:
        if not cell.images:
            return None
        img = cell.images[0]
        try:
            ext = self._media_storage._validasi_dan_tentukan_ekstensi(img.data, img.filename)
        except ValueError as exc:
            errors.append(f"Gambar {konteks_label} tidak valid: {exc}")
            return None
        staged_name = f"{prefix}{ext}"
        (staging_dir / staged_name).write_bytes(img.data)
        return staged_name

    @staticmethod
    def _map_soal_table_rows(table: DocxTable) -> dict[str, DocxCell]:
        mapped: dict[str, DocxCell] = {}
        alias_map = {
            "jenis": "jenis",
            "jenis soal": "jenis",
            "tipe": "jenis",
            "tipe soal": "jenis",
            "bobot": "bobot",
            "skor": "bobot",
            "poin": "bobot",
            "pertanyaan": "pertanyaan",
            "soal": "pertanyaan",
            "teks soal": "pertanyaan",
            "kunci": "kunci",
            "kunci jawaban": "kunci",
            "jawaban": "kunci",
            "pembahasan": "pembahasan",
            "penjelasan": "pembahasan",
        }
        for lbl in ("a", "b", "c", "d", "e"):
            alias_map[f"opsi {lbl}"] = f"opsi_{lbl.upper()}"
            alias_map[f"pilihan {lbl}"] = f"opsi_{lbl.upper()}"
            alias_map[lbl] = f"opsi_{lbl.upper()}"

        for row in table.rows:
            if len(row) < 2:
                continue
            key_norm = DocxImportService._normalize_key(row[0].text)
            canonical = alias_map.get(key_norm)
            if canonical:
                mapped[canonical] = row[1]
        return mapped

    def preview_soal(
        self,
        file_bytes: bytes | bytearray,
        filename: Optional[str],
        guru: Guru,
        id_jadwal: Optional[int] = None,
        jadwal_nama: Optional[str] = None,
    ) -> dict[str, Any]:
        """Membaca file .docx bank soal, memvalidasi tiap butir, dan menyimpannya ke staging preview."""
        nama_file = self._validate_docx_filename(filename)
        try:
            tables = read_docx_tables(file_bytes)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        if not tables:
            raise ValidationError("Dokumen .docx tidak memiliki tabel soal.")

        token, staging_dir = self._create_staging_dir()
        items: list[dict[str, Any]] = []
        soal_nomor = 0

        try:
            for tbl in tables:
                fields = self._map_soal_table_rows(tbl)
                if not any(k in fields for k in ("jenis", "pertanyaan", "kunci", "opsi_A")):
                    continue

                soal_nomor += 1
                errors: list[str] = []

                raw_jenis = fields["jenis"].text if "jenis" in fields else ""
                jenis = self._normalize_jenis_soal(raw_jenis)
                if jenis is None:
                    errors.append(
                        f"Jenis soal '{raw_jenis or '(kosong)'}' tidak dikenali. Gunakan PG, PGK, atau BENAR_SALAH."
                    )
                    jenis_display = (raw_jenis or "TIDAK VALID").strip().upper()
                else:
                    jenis_display = jenis

                raw_bobot = (fields["bobot"].text if "bobot" in fields else "").strip().replace(",", ".")
                bobot = 10.0
                if raw_bobot:
                    try:
                        bobot = float(raw_bobot)
                    except ValueError:
                        errors.append(f"Bobot '{raw_bobot}' bukan angka yang valid.")
                        bobot = 0.0
                if bobot <= 0:
                    errors.append("Bobot soal harus lebih besar dari 0.")

                cell_tanya = fields.get("pertanyaan", DocxCell())
                pertanyaan = cell_tanya.text.strip()
                gambar_soal_staged = self._stage_image(
                    cell_tanya,
                    staging_dir,
                    f"soal_{soal_nomor}",
                    errors,
                    "pertanyaan",
                )
                if not pertanyaan and not gambar_soal_staged:
                    errors.append("Teks pertanyaan atau gambar soal wajib diisi.")

                pembahasan = fields["pembahasan"].text.strip() if "pembahasan" in fields else ""

                opsi_raw: dict[str, dict[str, Any]] = {}
                for lbl in self._OPSI_LABELS:
                    cell_opsi = fields.get(f"opsi_{lbl}", DocxCell())
                    teks_opsi = cell_opsi.text.strip()
                    gambar_opsi_staged = self._stage_image(
                        cell_opsi,
                        staging_dir,
                        f"opsi_{soal_nomor}_{lbl}",
                        errors,
                        f"opsi {lbl}",
                    )
                    opsi_raw[lbl] = {
                        "label_opsi": lbl,
                        "teks_opsi": teks_opsi,
                        "gambar_staged": gambar_opsi_staged,
                        "is_kunci": False,
                    }

                if jenis == "BENAR_SALAH":
                    for extra_lbl in ("C", "D", "E"):
                        if opsi_raw[extra_lbl]["teks_opsi"] or opsi_raw[extra_lbl]["gambar_staged"]:
                            errors.append(
                                f"Soal BENAR_SALAH hanya menggunakan Opsi A dan B (Opsi {extra_lbl} harus kosong)."
                            )
                    if (
                        not opsi_raw["A"]["teks_opsi"]
                        and not opsi_raw["A"]["gambar_staged"]
                        and not opsi_raw["B"]["teks_opsi"]
                        and not opsi_raw["B"]["gambar_staged"]
                    ):
                        opsi_raw["A"]["teks_opsi"] = "Benar"
                        opsi_raw["B"]["teks_opsi"] = "Salah"

                    opsi_aktif = [opsi_raw["A"], opsi_raw["B"]]
                    for o in opsi_aktif:
                        if not o["teks_opsi"] and not o["gambar_staged"]:
                            errors.append(f"Opsi {o['label_opsi']} pada soal BENAR_SALAH wajib diisi.")
                else:
                    opsi_aktif = [
                        opsi_raw[lbl]
                        for lbl in self._OPSI_LABELS
                        if lbl in ("A", "B") or opsi_raw[lbl]["teks_opsi"] or opsi_raw[lbl]["gambar_staged"]
                    ]
                    for o in opsi_aktif:
                        if not o["teks_opsi"] and not o["gambar_staged"]:
                            errors.append(f"Opsi {o['label_opsi']} wajib diisi teks atau gambar.")

                if len(opsi_aktif) < 2:
                    errors.append("Soal wajib memiliki minimal 2 opsi jawaban.")

                raw_kunci = fields["kunci"].text if "kunci" in fields else ""
                kunci_tokens = self._parse_kunci_tokens(raw_kunci)
                if jenis == "BENAR_SALAH":
                    mapped_tokens: list[str] = []
                    for tok in kunci_tokens:
                        if tok in {"BENAR", "TRUE", "B"} and not any(
                            o["label_opsi"] == "B" and o["teks_opsi"].strip().lower() == "benar"
                            for o in opsi_aktif
                        ):
                            mapped = "A" if tok in {"BENAR", "TRUE"} else "B"
                        elif tok in {"SALAH", "FALSE"}:
                            mapped = "B"
                        else:
                            mapped = tok
                        if mapped not in mapped_tokens:
                            mapped_tokens.append(mapped)
                    kunci_tokens = mapped_tokens

                active_labels = {o["label_opsi"] for o in opsi_aktif}
                invalid_labels = [tok for tok in kunci_tokens if tok not in active_labels]
                if invalid_labels:
                    errors.append(
                        f"Kunci jawaban '{', '.join(invalid_labels)}' tidak merujuk pada opsi yang tersedia."
                    )

                for o in opsi_aktif:
                    o["is_kunci"] = o["label_opsi"] in kunci_tokens

                jumlah_kunci = sum(1 for o in opsi_aktif if o["is_kunci"])
                if jenis in {"PG", "BENAR_SALAH"} and jumlah_kunci != 1:
                    errors.append(f"Soal {jenis} wajib memiliki tepat 1 kunci jawaban.")
                elif jenis == "PG_KOMPLEKS" and jumlah_kunci < 2:
                    errors.append("Soal PG_KOMPLEKS wajib memiliki minimal 2 kunci jawaban.")

                items.append(
                    {
                        "nomor": soal_nomor,
                        "jenis_soal": jenis_display,
                        "bobot": bobot,
                        "pertanyaan": pertanyaan,
                        "gambar_staged": gambar_soal_staged,
                        "pembahasan": pembahasan or None,
                        "opsi": opsi_aktif,
                        "kunci_tokens": kunci_tokens,
                        "valid": len(errors) == 0,
                        "errors": errors,
                    }
                )

            if not items:
                raise ValidationError(
                    "Tidak ditemukan tabel berformat bank soal pada dokumen .docx. "
                    "Gunakan template resmi Word (.docx) yang disediakan."
                )

            valid_count = sum(1 for item in items if item["valid"])
            manifest = {
                "token": token,
                "import_type": "soal",
                "owner_user_id": guru.id_user,
                "owner_role": guru.role,
                "filename": nama_file,
                "id_mapel": guru.id_mapel,
                "id_jadwal": id_jadwal,
                "jadwal_nama": jadwal_nama,
                "items": items,
                "total": len(items),
                "valid_count": valid_count,
                "invalid_count": len(items) - valid_count,
            }
            self._write_manifest(staging_dir, manifest)
            return manifest
        except Exception:
            shutil.rmtree(staging_dir, ignore_errors=True)
            raise

    def confirm_soal(
        self,
        token: str,
        guru: Guru,
        soal_service: SoalService,
    ) -> dict[str, Any]:
        """Menyimpan seluruh butir soal berstatus valid dari sesi preview ke database."""
        manifest = self.load_preview(
            token=token,
            owner_user_id=guru.id_user or 0,
            owner_role=guru.role,
            import_type="soal",
        )
        staging_dir = self._resolve_staging_dir(token)

        saved_count = 0
        skipped_count = int(manifest.get("invalid_count", 0))
        runtime_errors: list[str] = []
        id_jadwal = manifest.get("id_jadwal")

        try:
            for item in manifest.get("items", []):
                if not item.get("valid"):
                    continue

                uploaded_opsi_paths: list[str] = []
                try:
                    opsi_objects: list[OpsiJawaban] = []
                    for o in item.get("opsi", []):
                        gambar_opsi_perm: Optional[str] = None
                        staged_opsi = o.get("gambar_staged")
                        if staged_opsi:
                            img_path = staging_dir / staged_opsi
                            gambar_opsi_perm = soal_service.upload_gambar_opsi(
                                img_path.read_bytes(),
                                filename=staged_opsi,
                                guru=guru,
                                id_mapel=guru.id_mapel,
                            )
                            uploaded_opsi_paths.append(gambar_opsi_perm)

                        opsi_objects.append(
                            OpsiJawaban(
                                label_opsi=o["label_opsi"],
                                teks_opsi=o.get("teks_opsi") or "",
                                gambar_opsi=gambar_opsi_perm,
                                is_kunci=bool(o.get("is_kunci")),
                            )
                        )

                    staged_soal = item.get("gambar_staged")
                    file_soal_bytes = (staging_dir / staged_soal).read_bytes() if staged_soal else None

                    soal_service.tambah_soal(
                        id_mapel=guru.id_mapel,
                        jenis_soal=item["jenis_soal"],
                        pertanyaan=item.get("pertanyaan") or "",
                        bobot=float(item["bobot"]),
                        opsi_list=opsi_objects,
                        pembahasan=item.get("pembahasan"),
                        guru=guru,
                        file_gambar_soal=file_soal_bytes,
                        nama_file_gambar=staged_soal,
                        id_jadwal=id_jadwal,
                    )
                    saved_count += 1
                except (ServiceError, OSError, ValueError) as exc:
                    for path in uploaded_opsi_paths:
                        soal_service.hapus_gambar(path)
                    skipped_count += 1
                    runtime_errors.append(f"Soal #{item.get('nomor')}: {exc}")
        finally:
            shutil.rmtree(staging_dir, ignore_errors=True)

        return {
            "saved_count": saved_count,
            "skipped_count": skipped_count,
            "runtime_errors": runtime_errors,
            "id_jadwal": id_jadwal,
        }

    # ------------------------------------------------------------------
    # Parser & Preview Data Siswa / Guru (.docx) untuk Admin
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_status_aktif(raw: str) -> tuple[bool, Optional[str]]:
        val = (raw or "").strip().lower()
        if not val or val in {"aktif", "active", "ya", "y", "1", "true"}:
            return True, None
        if val in {"nonaktif", "non-aktif", "tidak aktif", "inactive", "tidak", "t", "0", "false"}:
            return False, None
        return True, f"Status '{raw}' tidak dikenali (gunakan Aktif/Nonaktif)."

    @staticmethod
    def _find_header_table(
        tables: list[DocxTable],
        column_aliases: dict[str, str],
        required_keys: set[str],
    ) -> tuple[DocxTable, dict[str, int]]:
        for tbl in tables:
            if len(tbl.rows) < 2:
                continue
            header_row = tbl.rows[0]
            col_map: dict[str, int] = {}
            for idx, cell in enumerate(header_row):
                norm = DocxImportService._normalize_key(cell.text)
                canon = column_aliases.get(norm)
                if canon and canon not in col_map:
                    col_map[canon] = idx
            if required_keys.issubset(col_map.keys()):
                return tbl, col_map
        raise ValidationError(
            "Tabel dengan kolom header yang sesuai tidak ditemukan di dalam dokumen .docx. "
            "Unduh dan gunakan template resmi Word (.docx) yang disediakan."
        )

    @staticmethod
    def _cell_text(row: list[DocxCell], col_map: dict[str, int], key: str) -> str:
        idx = col_map.get(key)
        if idx is None or idx >= len(row):
            return ""
        return row[idx].text.strip()

    def preview_siswa(
        self,
        file_bytes: bytes | bytearray,
        filename: Optional[str],
        admin_user: Any,
        master_service: MasterDataService,
    ) -> dict[str, Any]:
        """Membaca file .docx data siswa, memvalidasi tiap baris, dan menyimpannya ke staging preview."""
        nama_file = self._validate_docx_filename(filename)
        try:
            tables = read_docx_tables(file_bytes)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        aliases = {
            "no": "no",
            "nomor": "no",
            "nama": "nama",
            "nama lengkap": "nama",
            "nama siswa": "nama",
            "nis": "nis",
            "nisn": "nis",
            "nis / nisn": "nis",
            "kelas": "kelas",
            "rombel": "kelas",
            "username": "username",
            "username login": "username",
            "password": "password",
            "kata sandi": "password",
            "status": "status",
        }
        tbl, col_map = self._find_header_table(tables, aliases, {"nama", "nis", "kelas"})

        existing_siswa = master_service.daftar_siswa()
        existing_guru = master_service.daftar_guru()
        used_nis = {(s.nis or "").strip().lower() for s in existing_siswa if s.nis}
        used_usernames = {
            *(u.username.strip().lower() for u in existing_siswa if u.username),
            *(u.username.strip().lower() for u in existing_guru if u.username),
        }

        seen_nis: set[str] = set()
        seen_usernames: set[str] = set()
        rows_preview: list[dict[str, Any]] = []

        for row_idx, row in enumerate(tbl.rows[1:], start=1):
            nama = self._cell_text(row, col_map, "nama")
            nis = self._cell_text(row, col_map, "nis")
            kelas = self._cell_text(row, col_map, "kelas")
            username_raw = self._cell_text(row, col_map, "username")
            password = self._cell_text(row, col_map, "password")
            status_raw = self._cell_text(row, col_map, "status")

            if not any((nama, nis, kelas, username_raw, password, status_raw)):
                continue

            errors: list[str] = []
            if not nama:
                errors.append("Nama lengkap wajib diisi.")
            if not nis:
                errors.append("NIS wajib diisi.")
            if not kelas:
                errors.append("Kelas wajib diisi.")
            if not password:
                errors.append("Password wajib diisi.")

            username = username_raw or nis
            nis_key = nis.lower()
            user_key = username.lower()

            if nis:
                if nis_key in used_nis:
                    errors.append(f"NIS '{nis}' sudah terdaftar di database.")
                elif nis_key in seen_nis:
                    errors.append(f"NIS '{nis}' duplikat di dalam dokumen.")
                seen_nis.add(nis_key)

            if username:
                if user_key in used_usernames:
                    errors.append(f"Username '{username}' sudah digunakan akun lain.")
                elif user_key in seen_usernames:
                    errors.append(f"Username '{username}' duplikat di dalam dokumen.")
                seen_usernames.add(user_key)

            is_active, status_err = self._parse_status_aktif(status_raw)
            if status_err:
                errors.append(status_err)

            rows_preview.append(
                {
                    "baris": row_idx,
                    "nama": nama,
                    "nis": nis,
                    "kelas": kelas,
                    "username": username,
                    "password": password,
                    "is_active": is_active,
                    "valid": len(errors) == 0,
                    "errors": errors,
                }
            )

        if not rows_preview:
            raise ValidationError("Tabel data siswa pada dokumen .docx tidak memiliki baris data.")

        token, staging_dir = self._create_staging_dir()
        valid_count = sum(1 for r in rows_preview if r["valid"])
        manifest = {
            "token": token,
            "import_type": "siswa",
            "owner_user_id": admin_user.id_user,
            "owner_role": admin_user.role,
            "filename": nama_file,
            "items": rows_preview,
            "total": len(rows_preview),
            "valid_count": valid_count,
            "invalid_count": len(rows_preview) - valid_count,
        }
        self._write_manifest(staging_dir, manifest)
        return manifest

    def confirm_siswa(
        self,
        token: str,
        admin_user: Any,
        master_service: MasterDataService,
    ) -> dict[str, Any]:
        """Menyimpan seluruh data siswa berstatus valid dari sesi preview ke database."""
        manifest = self.load_preview(
            token=token,
            owner_user_id=admin_user.id_user or 0,
            owner_role=admin_user.role,
            import_type="siswa",
        )
        staging_dir = self._resolve_staging_dir(token)

        saved_count = 0
        skipped_count = int(manifest.get("invalid_count", 0))
        runtime_errors: list[str] = []

        try:
            for item in manifest.get("items", []):
                if not item.get("valid"):
                    continue
                try:
                    master_service.tambah_siswa(
                        nama=item["nama"],
                        nis=item["nis"],
                        kelas=item["kelas"],
                        password=item["password"],
                        username=item["username"],
                        is_active=bool(item["is_active"]),
                    )
                    saved_count += 1
                except ServiceError as exc:
                    skipped_count += 1
                    runtime_errors.append(f"Baris #{item.get('baris')} ({item.get('nama')}): {exc}")
        finally:
            shutil.rmtree(staging_dir, ignore_errors=True)

        return {
            "saved_count": saved_count,
            "skipped_count": skipped_count,
            "runtime_errors": runtime_errors,
        }

    def preview_guru(
        self,
        file_bytes: bytes | bytearray,
        filename: Optional[str],
        admin_user: Any,
        master_service: MasterDataService,
    ) -> dict[str, Any]:
        """Membaca file .docx data guru, memvalidasi tiap baris dan kode mapel, lalu menyimpan ke staging preview."""
        nama_file = self._validate_docx_filename(filename)
        try:
            tables = read_docx_tables(file_bytes)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        aliases = {
            "no": "no",
            "nomor": "no",
            "nama": "nama",
            "nama lengkap": "nama",
            "nama guru": "nama",
            "nama lengkap & gelar": "nama",
            "nip": "nip",
            "nuptk": "nip",
            "nip / nuptk": "nip",
            "kode mapel": "mapel",
            "mapel": "mapel",
            "mata pelajaran": "mapel",
            "username": "username",
            "username login": "username",
            "password": "password",
            "kata sandi": "password",
            "status": "status",
        }
        tbl, col_map = self._find_header_table(tables, aliases, {"nama", "nip", "mapel"})

        daftar_mapel = master_service.daftar_mapel()
        mapel_by_kode = {m.kode_mapel.strip().lower(): m for m in daftar_mapel if m.kode_mapel}
        mapel_by_nama = {m.nama_mapel.strip().lower(): m for m in daftar_mapel if m.nama_mapel}

        existing_guru = master_service.daftar_guru()
        existing_siswa = master_service.daftar_siswa()
        used_nip = {(g.nip or "").strip().lower() for g in existing_guru if g.nip}
        used_usernames = {
            *(u.username.strip().lower() for u in existing_guru if u.username),
            *(u.username.strip().lower() for u in existing_siswa if u.username),
        }

        seen_nip: set[str] = set()
        seen_usernames: set[str] = set()
        rows_preview: list[dict[str, Any]] = []

        for row_idx, row in enumerate(tbl.rows[1:], start=1):
            nama = self._cell_text(row, col_map, "nama")
            nip = self._cell_text(row, col_map, "nip")
            mapel_raw = self._cell_text(row, col_map, "mapel")
            username_raw = self._cell_text(row, col_map, "username")
            password = self._cell_text(row, col_map, "password")
            status_raw = self._cell_text(row, col_map, "status")

            if not any((nama, nip, mapel_raw, username_raw, password, status_raw)):
                continue

            errors: list[str] = []
            if not nama:
                errors.append("Nama lengkap guru wajib diisi.")
            if not nip:
                errors.append("NIP wajib diisi.")
            if not password:
                errors.append("Password wajib diisi.")

            mapel_obj = mapel_by_kode.get(mapel_raw.lower()) or mapel_by_nama.get(mapel_raw.lower())
            if not mapel_raw:
                errors.append("Kode / nama mata pelajaran wajib diisi.")
            elif mapel_obj is None or mapel_obj.id_mapel is None:
                errors.append(f"Mata pelajaran '{mapel_raw}' tidak ditemukan di Data Master.")

            username = username_raw or nip
            nip_key = nip.lower()
            user_key = username.lower()

            if nip:
                if nip_key in used_nip:
                    errors.append(f"NIP '{nip}' sudah terdaftar di database.")
                elif nip_key in seen_nip:
                    errors.append(f"NIP '{nip}' duplikat di dalam dokumen.")
                seen_nip.add(nip_key)

            if username:
                if user_key in used_usernames:
                    errors.append(f"Username '{username}' sudah digunakan akun lain.")
                elif user_key in seen_usernames:
                    errors.append(f"Username '{username}' duplikat di dalam dokumen.")
                seen_usernames.add(user_key)

            is_active, status_err = self._parse_status_aktif(status_raw)
            if status_err:
                errors.append(status_err)

            rows_preview.append(
                {
                    "baris": row_idx,
                    "nama": nama,
                    "nip": nip,
                    "mapel_input": mapel_raw,
                    "id_mapel": mapel_obj.id_mapel if mapel_obj else None,
                    "mapel_label": f"{mapel_obj.kode_mapel} — {mapel_obj.nama_mapel}" if mapel_obj else mapel_raw,
                    "username": username,
                    "password": password,
                    "is_active": is_active,
                    "valid": len(errors) == 0,
                    "errors": errors,
                }
            )

        if not rows_preview:
            raise ValidationError("Tabel data guru pada dokumen .docx tidak memiliki baris data.")

        token, staging_dir = self._create_staging_dir()
        valid_count = sum(1 for r in rows_preview if r["valid"])
        manifest = {
            "token": token,
            "import_type": "guru",
            "owner_user_id": admin_user.id_user,
            "owner_role": admin_user.role,
            "filename": nama_file,
            "items": rows_preview,
            "total": len(rows_preview),
            "valid_count": valid_count,
            "invalid_count": len(rows_preview) - valid_count,
        }
        self._write_manifest(staging_dir, manifest)
        return manifest

    def confirm_guru(
        self,
        token: str,
        admin_user: Any,
        master_service: MasterDataService,
    ) -> dict[str, Any]:
        """Menyimpan seluruh data guru berstatus valid dari sesi preview ke database."""
        manifest = self.load_preview(
            token=token,
            owner_user_id=admin_user.id_user or 0,
            owner_role=admin_user.role,
            import_type="guru",
        )
        staging_dir = self._resolve_staging_dir(token)

        saved_count = 0
        skipped_count = int(manifest.get("invalid_count", 0))
        runtime_errors: list[str] = []

        try:
            for item in manifest.get("items", []):
                if not item.get("valid"):
                    continue
                try:
                    master_service.tambah_guru(
                        nama=item["nama"],
                        nip=item["nip"],
                        id_mapel=int(item["id_mapel"]),
                        password=item["password"],
                        username=item["username"],
                        is_active=bool(item["is_active"]),
                    )
                    saved_count += 1
                except ServiceError as exc:
                    skipped_count += 1
                    runtime_errors.append(f"Baris #{item.get('baris')} ({item.get('nama')}): {exc}")
        finally:
            shutil.rmtree(staging_dir, ignore_errors=True)

        return {
            "saved_count": saved_count,
            "skipped_count": skipped_count,
            "runtime_errors": runtime_errors,
        }
