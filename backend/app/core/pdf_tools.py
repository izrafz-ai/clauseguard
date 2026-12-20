"""100% Local PDF Toolkit built on PyMuPDF, python-docx, Pillow, and ReportLab (zero external uploads)."""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from typing import Sequence

import pymupdf as fitz  # PyMuPDF
from docx import Document as DocxDocument
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


@dataclass
class ExtractedPage:
    page: int
    text: str


def _ensure_page_limit(doc: fitz.Document, max_pages: int) -> None:
    if doc.page_count > max_pages:
        raise ValueError(f"PDF has {doc.page_count} pages, exceeding the security cap ({max_pages}).")


def extract_pages_from_pdf(data: bytes, *, max_pages: int = 200) -> list[ExtractedPage]:
    """Extract page-numbered text locally from PDF bytes."""
    with fitz.open(stream=data, filetype="pdf") as doc:
        if doc.needs_pass:
            raise ValueError("PDF is password-protected. Unlock it first in Local PDF Tools.")
        _ensure_page_limit(doc, max_pages)
        return [ExtractedPage(page=i + 1, text=page.get_text("text") or "") for i, page in enumerate(doc)]


def extract_pages_from_docx(data: bytes, *, chars_per_page: int = 2600) -> list[ExtractedPage]:
    """Extract text from DOCX paragraphs and tables, chunked into pseudo-pages for citations."""
    doc = DocxDocument(io.BytesIO(data))
    blocks: list[str] = []
    for p in doc.paragraphs:
        if p.text.strip():
            blocks.append(p.text.strip())
    for table in doc.tables:
        for row in table.rows:
            line = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
            if line:
                blocks.append(line)

    pages: list[ExtractedPage] = []
    buf: list[str] = []
    cur_len = 0
    page_no = 1
    for blk in blocks:
        if cur_len + len(blk) > chars_per_page and buf:
            pages.append(ExtractedPage(page=page_no, text="\n".join(buf)))
            page_no += 1
            buf = [blk]
            cur_len = len(blk)
        else:
            buf.append(blk)
            cur_len += len(blk)
    if buf:
        pages.append(ExtractedPage(page=page_no, text="\n".join(buf)))
    return pages or [ExtractedPage(page=1, text="")]


def parse_page_ranges(spec: str, total_pages: int) -> list[int]:
    """Parse human page selection like '1-3, 5, 8-10' into sorted unique 0-based indices."""
    raw = (spec or "").strip()
    if not raw:
        return list(range(total_pages))
    indices: list[int] = []
    for part in raw.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            bounds = token.split("-", 1)
            if len(bounds) != 2 or not bounds[0].strip().isdigit() or not bounds[1].strip().isdigit():
                raise ValueError(f"Invalid page range '{token}'. Use format like 1-3, 5.")
            start, end = int(bounds[0].strip()), int(bounds[1].strip())
            if start < 1 or end < start or end > total_pages:
                raise ValueError(f"Page range '{token}' is outside 1–{total_pages}.")
            indices.extend(range(start - 1, end))
        elif token.isdigit():
            p = int(token)
            if p < 1 or p > total_pages:
                raise ValueError(f"Page {p} is outside 1–{total_pages}.")
            indices.append(p - 1)
        else:
            raise ValueError(f"Invalid page token '{token}'.")
    # Preserve user order while deduplicating
    seen: set[int] = set()
    ordered: list[int] = []
    for idx in indices:
        if idx not in seen:
            seen.add(idx)
            ordered.append(idx)
    return ordered


def _scrub_metadata_and_actions(doc: fitz.Document) -> dict[str, int]:
    """Strip document metadata, XMP XML, embedded files, JavaScript, and auto-open actions."""
    removed = {"metadata_fields": 0, "embedded_files": 0, "js_or_actions": 0}
    meta = doc.metadata or {}
    removed["metadata_fields"] = sum(1 for v in meta.values() if v)
    doc.set_metadata({})
    try:
        doc.del_xml_metadata()
    except Exception:
        pass

    try:
        emb_names = doc.embfile_names()
        for name in emb_names:
            doc.embfile_del(name)
            removed["embedded_files"] += 1
    except Exception:
        pass

    # Strip catalog-level JavaScript / OpenAction / AA triggers
    cat_xref = doc.pdf_catalog()
    for key in ("OpenAction", "AA", "Names", "AcroForm"):
        try:
            key_info = doc.xref_get_key(cat_xref, key)
            if key_info and key_info[0] != "null":
                # Only clear Names if it references JavaScript or EmbeddedFiles
                if key == "Names":
                    val_str = str(key_info[1])
                    if "JavaScript" in val_str or "EmbeddedFiles" in val_str:
                        doc.xref_set_key(cat_xref, key, "null")
                        removed["js_or_actions"] += 1
                elif key == "OpenAction" or key == "AA":
                    doc.xref_set_key(cat_xref, key, "null")
                    removed["js_or_actions"] += 1
        except Exception:
            pass

    # Strip page-level AA / JavaScript link actions
    for page in doc:
        try:
            p_xref = page.xref
            aa_info = doc.xref_get_key(p_xref, "AA")
            if aa_info and aa_info[0] != "null":
                doc.xref_set_key(p_xref, "AA", "null")
                removed["js_or_actions"] += 1
        except Exception:
            pass
        for link in page.get_links() or []:
            if link.get("kind") == fitz.LINK_LAUNCH or str(link.get("uri", "")).lower().startswith("javascript:"):
                try:
                    page.delete_link(link)
                    removed["js_or_actions"] += 1
                except Exception:
                    pass

    return removed


def merge_pdfs(pdf_blobs: Sequence[bytes], *, max_pages: int = 200) -> bytes:
    """Merge 2 or more PDF files in order into a single clean PDF."""
    if len(pdf_blobs) < 2:
        raise ValueError("Please upload at least 2 PDF files to merge.")
    out = fitz.open()
    try:
        total = 0
        for blob in pdf_blobs:
            with fitz.open(stream=blob, filetype="pdf") as src:
                if src.needs_pass:
                    raise ValueError("One of the PDFs is password-protected. Unlock it first.")
                total += src.page_count
                if total > max_pages:
                    raise ValueError(f"Merged PDF would exceed the {max_pages}-page security limit.")
                out.insert_pdf(src)
        return out.tobytes(garbage=4, deflate=True)
    finally:
        out.close()


def organize_pdf(
    pdf_bytes: bytes,
    *,
    keep_pages: str = "",
    delete_pages: str = "",
    rotate_deg: int = 0,
    watermark_text: str = "",
    add_page_numbers: bool = False,
    max_pages: int = 200,
) -> bytes:
    """Reorder/extract pages, delete pages, rotate, stamp watermark, and add page numbers."""
    with fitz.open(stream=pdf_bytes, filetype="pdf") as src:
        if src.needs_pass:
            raise ValueError("PDF is password-protected.")
        _ensure_page_limit(src, max_pages)

        selected = parse_page_ranges(keep_pages, src.page_count)
        if delete_pages.strip():
            to_drop = set(parse_page_ranges(delete_pages, src.page_count))
            selected = [i for i in selected if i not in to_drop]
        if not selected:
            raise ValueError("No pages remain after filtering. Check your keep/delete page ranges.")

        out = fitz.open()
        try:
            for idx in selected:
                out.insert_pdf(src, from_page=idx, to_page=idx)

            norm_rot = rotate_deg % 360
            for i, page in enumerate(out):
                if norm_rot in (90, 180, 270):
                    page.set_rotation((page.rotation + norm_rot) % 360)

                rect = page.rect
                if watermark_text.strip():
                    wm = watermark_text.strip()[:48]
                    cx, cy = rect.width / 2.0, rect.height / 2.0
                    point = fitz.Point(max(24, cx - len(wm) * 10), cy)
                    page.insert_text(
                        point,
                        wm,
                        fontsize=36,
                        color=(0.78, 0.22, 0.22),
                        fill_opacity=0.22,
                        rotate=35 if norm_rot == 0 else 0,
                        overlay=True,
                    )
                if add_page_numbers:
                    label = f"Page {i + 1} of {out.page_count}"
                    page.insert_text(
                        fitz.Point(rect.width / 2.0 - 32, rect.height - 20),
                        label,
                        fontsize=9,
                        color=(0.35, 0.40, 0.48),
                        overlay=True,
                    )

            return out.tobytes(garbage=4, deflate=True)
        finally:
            out.close()


def redact_pdf_permanently(
    pdf_bytes: bytes,
    *,
    terms: list[str] | None = None,
    redact_emails: bool = False,
    redact_phones: bool = False,
    redact_mykad: bool = False,
    max_pages: int = 200,
) -> tuple[bytes, int]:
    """TRUE redaction using PyMuPDF apply_redactions() — permanently removes underlying text bytes."""
    cleaned_terms = [t.strip() for t in (terms or []) if t and t.strip()]
    regexes: list[re.Pattern[str]] = []
    if redact_emails:
        regexes.append(re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"))
    if redact_phones:
        regexes.append(re.compile(r"(?:\+?60[\s\-]?\d{1,2}[\s\-]?\d{3,4}[\s\-]?\d{3,4}|\+\d{1,3}[\s\-]\d{2,4}[\s\-]\d{3,4}[\s\-]\d{3,4})"))
    if redact_mykad:
        regexes.append(re.compile(r"\b\d{6}-\d{2}-\d{4}\b"))

    if not cleaned_terms and not regexes:
        raise ValueError("Enter at least one phrase or enable a PII pattern to redact.")

    total_hits = 0
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        if doc.needs_pass:
            raise ValueError("PDF is password-protected.")
        _ensure_page_limit(doc, max_pages)

        for page in doc:
            targets: list[str] = list(cleaned_terms)
            if regexes:
                page_txt = page.get_text("text") or ""
                for rx in regexes:
                    targets.extend(rx.findall(page_txt))
            # Deduplicate while preserving search order
            seen: set[str] = set()
            for term in targets:
                if term in seen or not term.strip():
                    continue
                seen.add(term)
                rects = page.search_for(term)
                for r in rects:
                    page.add_redact_annot(r, fill=(0.06, 0.08, 0.12))
                    total_hits += 1
            if total_hits > 0:
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)

        _scrub_metadata_and_actions(doc)
        return doc.tobytes(garbage=4, deflate=True, clean=True), total_hits


def sanitize_and_protect_pdf(
    pdf_bytes: bytes,
    *,
    password: str = "",
    max_pages: int = 200,
) -> tuple[bytes, dict[str, int]]:
    """Strip metadata, XMP, JS/open actions, and embedded files; optionally encrypt with AES-256."""
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        if doc.needs_pass:
            raise ValueError("PDF is already password-protected.")
        _ensure_page_limit(doc, max_pages)
        stats = _scrub_metadata_and_actions(doc)
        if password.strip():
            perms = int(fitz.PDF_PERM_PRINT | fitz.PDF_PERM_COPY | fitz.PDF_PERM_ACCESSIBILITY)
            out = doc.tobytes(
                garbage=4,
                deflate=True,
                clean=True,
                encryption=fitz.PDF_ENCRYPT_AES_256,
                owner_pw=password.strip(),
                user_pw=password.strip(),
                permissions=perms,
            )
            stats["encrypted_aes256"] = 1
            return out, stats
        return doc.tobytes(garbage=4, deflate=True, clean=True), stats


def _text_to_pdf_bytes(text: str, title: str = "Document") -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=title,
    )
    styles = getSampleStyleSheet()
    story = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 8))
            continue
        escaped = (
            line.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        if line.startswith("# "):
            story.append(Paragraph(escaped[2:], styles["Heading1"]))
        elif line.startswith("## "):
            story.append(Paragraph(escaped[3:], styles["Heading2"]))
        elif line.startswith("### "):
            story.append(Paragraph(escaped[4:], styles["Heading3"]))
        else:
            story.append(Paragraph(escaped, styles["BodyText"]))
        story.append(Spacer(1, 4))
    if not story:
        story.append(Paragraph("(Empty document)", styles["BodyText"]))
    doc.build(story)
    return buf.getvalue()


def convert_to_pdf(files: Sequence[tuple[str, str, bytes]]) -> bytes:
    """Convert DOCX, TXT, MD, PNG, or JPG files locally into a single PDF."""
    if not files:
        raise ValueError("Upload at least one file to convert to PDF.")

    kind_set = {k for _, k, _ in files}
    if kind_set.issubset({"png", "jpeg"}):
        out = fitz.open()
        try:
            for _, _, blob in files:
                img = Image.open(io.BytesIO(blob))
                if img.mode in ("RGBA", "LA", "P"):
                    img = img.convert("RGB")
                img_buf = io.BytesIO()
                img.save(img_buf, format="JPEG", quality=92)
                w, h = img.size
                page = out.new_page(width=float(w), height=float(h))
                page.insert_image(fitz.Rect(0, 0, float(w), float(h)), stream=img_buf.getvalue())
            return out.tobytes(garbage=4, deflate=True)
        finally:
            out.close()

    # Text / Markdown / DOCX -> PDF (merges multiple if provided)
    parts: list[str] = []
    for fname, kind, blob in files:
        if kind == "docx":
            pages = extract_pages_from_docx(blob)
            parts.append(f"# {fname}\n\n" + "\n\n".join(p.text for p in pages))
        elif kind in {"txt", "md"}:
            parts.append(blob.decode("utf-8", errors="replace"))
        else:
            raise ValueError(f"Cannot mix image and text file '{fname}' in one conversion batch.")
    return _text_to_pdf_bytes("\n\n".join(parts), title=files[0][0])


def convert_from_pdf(
    pdf_bytes: bytes,
    target_format: str,
    *,
    max_pages: int = 200,
) -> tuple[bytes, str, str]:
    """Convert PDF locally into 'txt', 'md', 'docx', or 'png_zip'. Returns (bytes, mime, ext)."""
    pages = extract_pages_from_pdf(pdf_bytes, max_pages=max_pages)
    fmt = target_format.lower().strip()

    if fmt == "txt":
        body = "\n\n".join(f"--- Page {p.page} ---\n{p.text.strip()}" for p in pages)
        return body.encode("utf-8"), "text/plain; charset=utf-8", "txt"

    if fmt == "md":
        body = "\n\n".join(f"## Page {p.page}\n\n{p.text.strip()}" for p in pages)
        return body.encode("utf-8"), "text/markdown; charset=utf-8", "md"

    if fmt == "docx":
        doc = DocxDocument()
        for idx, p in enumerate(pages):
            doc.add_heading(f"Page {p.page}", level=2)
            for line in p.text.splitlines():
                if line.strip():
                    doc.add_paragraph(line.strip())
            if idx < len(pages) - 1:
                doc.add_page_break()
        buf = io.BytesIO()
        doc.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "docx",
        )

    if fmt == "png_zip":
        buf = io.BytesIO()
        with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
            _ensure_page_limit(pdf, max_pages)
            with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for i, page in enumerate(pdf):
                    pix = page.get_pixmap(dpi=150)
                    zf.writestr(f"page_{i + 1:03d}.png", pix.tobytes("png"))
        return buf.getvalue(), "application/zip", "zip"

    raise ValueError(f"Unsupported output format '{target_format}'. Use txt, md, docx, or png_zip.")
