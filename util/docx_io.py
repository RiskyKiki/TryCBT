from __future__ import annotations

from dataclasses import dataclass, field
import io
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Optional, Union
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import zipfile

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
V_NS = "urn:schemas-microsoft-com:vml"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"

MAX_DOCX_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_XML_BYTES = 20 * 1024 * 1024   # 20 MB
MAX_IMAGE_BYTES = 6 * 1024 * 1024  # 6 MB

DocxSource = Union[str, Path, bytes, bytearray, BinaryIO]


@dataclass
class DocxImage:
    """Representasi gambar tertanam di dalam sel dokumen Word (.docx)."""

    filename: str
    data: bytes


@dataclass
class DocxCell:
    """Representasi isi satu sel tabel Word (teks + daftar gambar tertanam)."""

    text: str = ""
    images: list[DocxImage] = field(default_factory=list)


@dataclass
class DocxTable:
    """Representasi satu tabel pada dokumen Word (.docx)."""

    rows: list[list[DocxCell]] = field(default_factory=list)


def _read_source_bytes(source: DocxSource) -> bytes:
    if isinstance(source, (str, Path)):
        path_asal = Path(source)
        if not path_asal.is_file():
            raise ValueError(f"File dokumen '{source}' tidak ditemukan.")
        raw = path_asal.read_bytes()
    elif isinstance(source, (bytes, bytearray)):
        raw = bytes(source)
    elif hasattr(source, "read"):
        if hasattr(source, "seek"):
            try:
                source.seek(0)
            except Exception:
                pass
        data = source.read()
        if not isinstance(data, (bytes, bytearray)):
            raise ValueError("Stream file harus mengembalikan data biner (bytes).")
        raw = bytes(data)
    else:
        raise ValueError("Sumber file .docx tidak didukung.")

    if not raw:
        raise ValueError("File .docx kosong.")
    if len(raw) > MAX_DOCX_BYTES:
        batas_mb = MAX_DOCX_BYTES / (1024 * 1024)
        raise ValueError(f"Ukuran file .docx melebihi batas maksimal ({batas_mb:.0f} MB).")
    return raw


def _normalize_zip_target(target: str) -> Optional[str]:
    clean = (target or "").strip().replace("\\", "/")
    if not clean or "://" in clean:
        return None
    if clean.startswith("/"):
        joined = PurePosixPath(clean.lstrip("/"))
    else:
        joined = PurePosixPath("word") / clean

    parts: list[str] = []
    for part in joined.parts:
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(part)
    return "/".join(parts) if parts else None


def _parse_relationships(zf: zipfile.ZipFile) -> dict[str, str]:
    rels_path = "word/_rels/document.xml.rels"
    if rels_path not in zf.namelist():
        return {}
    info = zf.getinfo(rels_path)
    if info.file_size > MAX_XML_BYTES:
        raise ValueError("Metadata relasi dokumen .docx terlalu besar.")

    raw_rels = zf.read(rels_path)
    try:
        root = ET.fromstring(raw_rels)
    except ET.ParseError as exc:
        raise ValueError("Metadata relasi dokumen .docx tidak valid.") from exc

    mapping: dict[str, str] = {}
    for rel in root:
        if rel.tag.endswith("Relationship"):
            rel_id = rel.attrib.get("Id", "").strip()
            target = rel.attrib.get("Target", "").strip()
            norm = _normalize_zip_target(target)
            if rel_id and norm:
                mapping[rel_id] = norm
    return mapping


def _extract_paragraph_text(p_elem: ET.Element) -> str:
    parts: list[str] = []
    for elem in p_elem.iter():
        tag = elem.tag
        if tag == f"{{{W_NS}}}t" and elem.text:
            parts.append(elem.text)
        elif tag == f"{{{W_NS}}}tab":
            parts.append(" ")
        elif tag in (f"{{{W_NS}}}br", f"{{{W_NS}}}cr"):
            parts.append("\n")
    return "".join(parts)


def _extract_cell_images(
    tc_elem: ET.Element,
    zf: zipfile.ZipFile,
    rels_map: dict[str, str],
    zip_names: set[str],
) -> list[DocxImage]:
    images: list[DocxImage] = []
    seen_rids: list[str] = []

    for elem in tc_elem.iter():
        rid: Optional[str] = None
        if elem.tag == f"{{{A_NS}}}blip":
            rid = elem.attrib.get(f"{{{R_NS}}}embed") or elem.attrib.get(f"{{{R_NS}}}link")
        elif elem.tag == f"{{{V_NS}}}imagedata":
            rid = elem.attrib.get(f"{{{R_NS}}}id") or elem.attrib.get("id")
        if rid and rid not in seen_rids:
            seen_rids.append(rid)

    for rid in seen_rids:
        member = rels_map.get(rid)
        if not member or member not in zip_names:
            continue
        info = zf.getinfo(member)
        if info.file_size > MAX_IMAGE_BYTES:
            raise ValueError(
                f"Gambar '{Path(member).name}' di dalam .docx melebihi batas ukuran (6 MB)."
            )
        img_bytes = zf.read(member)
        if len(img_bytes) > MAX_IMAGE_BYTES:
            raise ValueError(
                f"Gambar '{Path(member).name}' di dalam .docx melebihi batas ukuran (6 MB)."
            )
        images.append(DocxImage(filename=Path(member).name, data=img_bytes))
    return images


def _collect_top_level_tables(container: ET.Element, found: list[ET.Element]) -> None:
    for child in container:
        if child.tag == f"{{{W_NS}}}tbl":
            found.append(child)
        elif child.tag != f"{{{W_NS}}}tc":
            _collect_top_level_tables(child, found)


def read_docx_tables(source: DocxSource) -> list[DocxTable]:
    """Membaca seluruh tabel beserta teks dan gambar tertanam dari dokumen Word (.docx)."""
    raw = _read_source_bytes(source)

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw), "r")
    except zipfile.BadZipFile as exc:
        raise ValueError("File bukan dokumen Word (.docx) yang valid atau berkas rusak.") from exc

    with zf:
        zip_names = set(zf.namelist())
        if "word/document.xml" not in zip_names:
            raise ValueError("Struktur dokumen Word (.docx) tidak valid: word/document.xml tidak ditemukan.")

        doc_info = zf.getinfo("word/document.xml")
        if doc_info.file_size > MAX_XML_BYTES:
            raise ValueError("Ukuran konten XML dokumen .docx melebihi batas maksimal.")

        doc_bytes = zf.read("word/document.xml")
        try:
            doc_root = ET.fromstring(doc_bytes)
        except ET.ParseError as exc:
            raise ValueError("Konten XML pada dokumen .docx rusak atau tidak valid.") from exc

        rels_map = _parse_relationships(zf)
        body = doc_root.find(f"{{{W_NS}}}body")
        if body is None:
            return []

        tbl_elems: list[ET.Element] = []
        _collect_top_level_tables(body, tbl_elems)

        tables: list[DocxTable] = []
        for tbl_elem in tbl_elems:
            rows: list[list[DocxCell]] = []
            for tr in tbl_elem.findall(f"{{{W_NS}}}tr"):
                row_cells: list[DocxCell] = []
                for tc in tr.findall(f"{{{W_NS}}}tc"):
                    paragraphs = [_extract_paragraph_text(p) for p in tc.findall(f"{{{W_NS}}}p")]
                    cell_text = "\n".join(paragraphs).strip()
                    cell_images = _extract_cell_images(tc, zf, rels_map, zip_names)
                    row_cells.append(DocxCell(text=cell_text, images=cell_images))
                if row_cells:
                    rows.append(row_cells)
            if rows:
                tables.append(DocxTable(rows=rows))
        return tables


def _xml_paragraph(text: str, *, bold: bool = False, size_half_pt: int = 20, color: str = "1E293B", space_after: int = 100) -> str:
    safe = escape(text)
    bold_xml = "<w:b/>" if bold else ""
    return (
        f'<w:p><w:pPr><w:spacing w:after="{space_after}"/></w:pPr>'
        f'<w:r><w:rPr>{bold_xml}<w:color w:val="{color}"/><w:sz w:val="{size_half_pt}"/><w:szCs w:val="{size_half_pt}"/></w:rPr>'
        f'<w:t xml:space="preserve">{safe}</w:t></w:r></w:p>'
    )


def _xml_inline_drawing(rid: str, doc_pr_id: int, filename: str, cx: int = 1800000, cy: int = 1200000) -> str:
    safe_name = escape(filename)
    return (
        "<w:p><w:r>"
        "<w:drawing>"
        '<wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{cx}" cy="{cy}"/>'
        f'<wp:docPr id="{doc_pr_id}" name="{safe_name}"/>'
        '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        "<pic:nvPicPr>"
        f'<pic:cNvPr id="{doc_pr_id}" name="{safe_name}"/>'
        "<pic:cNvPicPr/>"
        "</pic:nvPicPr>"
        "<pic:blipFill>"
        f'<a:blip r:embed="{rid}"/>'
        "<a:stretch><a:fillRect/></a:stretch>"
        "</pic:blipFill>"
        "<pic:spPr>"
        f'<a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        "</pic:spPr>"
        "</pic:pic>"
        "</a:graphicData>"
        "</a:graphic>"
        "</wp:inline>"
        "</w:drawing>"
        "</w:r></w:p>"
    )


def build_docx_document(
    title: str,
    intro_lines: list[str],
    tables: list[list[list[str]]],
    table_titles: Optional[list[str]] = None,
    first_row_header: bool = True,
    col_widths_dxa: Optional[list[int]] = None,
    cell_images: Optional[dict[tuple[int, int, int], list[tuple[str, bytes]]]] = None,
) -> bytes:
    """Membuat file Word (.docx) valid berisi judul, petunjuk, dan tabel berbingkai."""
    body_parts: list[str] = [_xml_paragraph(title, bold=True, size_half_pt=30, color="1E3A8A", space_after=140)]
    for line in intro_lines:
        body_parts.append(_xml_paragraph(line, bold=False, size_half_pt=20, color="475569", space_after=80))

    media_entries: list[tuple[str, str, bytes]] = []  # (rid, zip_path, bytes)
    rid_counter = 1
    doc_pr_counter = 1

    for t_idx, rows in enumerate(tables):
        if table_titles and t_idx < len(table_titles) and table_titles[t_idx]:
            body_parts.append(
                _xml_paragraph(table_titles[t_idx], bold=True, size_half_pt=22, color="1D4ED8", space_after=80)
            )

        num_cols = max((len(r) for r in rows), default=1)
        widths = col_widths_dxa if (col_widths_dxa and len(col_widths_dxa) == num_cols) else [
            max(1400, 9000 // num_cols) for _ in range(num_cols)
        ]

        grid_cols = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        tbl_rows_xml: list[str] = []

        for r_idx, row in enumerate(rows):
            is_header = first_row_header and r_idx == 0
            cells_xml: list[str] = []
            for c_idx in range(num_cols):
                val = row[c_idx] if c_idx < len(row) else ""
                w = widths[c_idx]
                shd_xml = '<w:shd w:val="clear" w:color="auto" w:fill="E0E7FF"/>' if is_header else ""
                tc_pr = (
                    f'<w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shd_xml}'
                    '<w:tcMar><w:top w:w="80" w:type="dxa"/><w:left w:w="120" w:type="dxa"/>'
                    '<w:bottom w:w="80" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tcMar>'
                    "</w:tcPr>"
                )
                paragraphs_xml: list[str] = []
                lines = val.split("\n") if val else [""]
                for ln in lines:
                    paragraphs_xml.append(
                        _xml_paragraph(
                            ln,
                            bold=is_header or (c_idx == 0 and not first_row_header),
                            size_half_pt=20,
                            color="0F172A",
                            space_after=40,
                        )
                    )

                if cell_images and (t_idx, r_idx, c_idx) in cell_images:
                    for img_name, img_bytes in cell_images[(t_idx, r_idx, c_idx)]:
                        ext = Path(img_name).suffix.lower() or ".png"
                        rid = f"rId{rid_counter}"
                        rid_counter += 1
                        zip_media = f"word/media/image_{rid_counter}{ext}"
                        media_entries.append((rid, zip_media, img_bytes))
                        paragraphs_xml.append(_xml_inline_drawing(rid, doc_pr_counter, img_name))
                        doc_pr_counter += 1

                cells_xml.append(f"<w:tc>{tc_pr}{''.join(paragraphs_xml)}</w:tc>")
            tbl_rows_xml.append(f"<w:tr>{''.join(cells_xml)}</w:tr>")

        tbl_pr = (
            "<w:tblPr>"
            '<w:tblW w:w="9000" w:type="dxa"/>'
            "<w:tblBorders>"
            '<w:top w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>'
            '<w:left w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>'
            '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>'
            '<w:right w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            "</w:tblBorders>"
            "</w:tblPr>"
        )
        body_parts.append(f"<w:tbl>{tbl_pr}<w:tblGrid>{grid_cols}</w:tblGrid>{''.join(tbl_rows_xml)}</w:tbl>")
        body_parts.append(_xml_paragraph("", space_after=120))

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}" xmlns:wp="{WP_NS}" '
        f'xmlns:a="{A_NS}" xmlns:pic="{PIC_NS}" xmlns:v="{V_NS}">'
        "<w:body>"
        f"{''.join(body_parts)}"
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>'
        "</w:body></w:document>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        '<Default Extension="jpg" ContentType="image/jpeg"/>'
        '<Default Extension="jpeg" ContentType="image/jpeg"/>'
        '<Default Extension="webp" ContentType="image/webp"/>'
        '<Default Extension="gif" ContentType="image/gif"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{REL_NS}">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )

    doc_rels_items = "".join(
        f'<Relationship Id="{rid}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
        f'Target="{zip_path[len("word/"):]}"/>'
        for rid, zip_path, _ in media_entries
    )
    doc_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{REL_NS}">{doc_rels_items}</Relationships>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels_xml.encode("utf-8"))
        zf.writestr("word/_rels/document.xml.rels", doc_rels_xml.encode("utf-8"))
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))
        for _, zip_path, img_bytes in media_entries:
            zf.writestr(zip_path, img_bytes)
    return buf.getvalue()
