"""100% Local PDF Toolkit API routes (merge, organize/edit, true redact, convert, sanitize & lock)."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.pdf_tools import (
    convert_from_pdf,
    convert_to_pdf,
    merge_pdfs,
    organize_pdf,
    redact_pdf_permanently,
    sanitize_and_protect_pdf,
)
from app.core.security import (
    detect_and_validate_bytes,
    log_audit_event,
    sanitize_filename,
    sha256_hex,
)
from app.database import get_db

router = APIRouter(prefix="/api/pdf", tags=["pdf-tools"])


def _attachment_response(data: bytes, filename: str, media_type: str, extra_headers: dict | None = None) -> StreamingResponse:
    safe_name = sanitize_filename(filename, fallback="output.pdf")
    headers = {
        "Content-Disposition": f'attachment; filename="{safe_name}"',
        "X-ClauseGuard-SHA256": sha256_hex(data),
    }
    if extra_headers:
        headers.update(extra_headers)
    return StreamingResponse(io.BytesIO(data), media_type=media_type, headers=headers)


@router.post("/merge")
async def pdf_merge(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    blobs: list[bytes] = []
    for f in files:
        blob = await f.read()
        try:
            kind = detect_and_validate_bytes(blob, f.filename or "doc.pdf", max_bytes=settings.max_upload_bytes)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if kind != "pdf":
            raise HTTPException(status_code=400, detail=f"'{f.filename}' is not a valid PDF file.")
        blobs.append(blob)
    try:
        merged = merge_pdfs(blobs, max_pages=settings.max_pdf_pages)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    log_audit_event(
        db,
        action="pdf_merge",
        mode="local_only",
        file_sha256=sha256_hex(merged),
        details={"input_count": len(blobs), "output_bytes": len(merged)},
    )
    return _attachment_response(merged, "merged_document.pdf", "application/pdf")


@router.post("/organize")
async def pdf_organize(
    file: UploadFile = File(...),
    keep_pages: str = Form(""),
    delete_pages: str = Form(""),
    rotate_deg: int = Form(0),
    watermark_text: str = Form(""),
    add_page_numbers: bool = Form(False),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    blob = await file.read()
    safe_name = sanitize_filename(file.filename or "document.pdf")
    try:
        kind = detect_and_validate_bytes(blob, safe_name, max_bytes=settings.max_upload_bytes)
        if kind != "pdf":
            raise ValueError("Please upload a valid PDF file.")
        out = organize_pdf(
            blob,
            keep_pages=keep_pages,
            delete_pages=delete_pages,
            rotate_deg=rotate_deg,
            watermark_text=watermark_text,
            add_page_numbers=add_page_numbers,
            max_pages=settings.max_pdf_pages,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    stem = Path(safe_name).stem
    log_audit_event(
        db,
        action="pdf_organize",
        mode="local_only",
        file_sha256=sha256_hex(out),
        details={"filename": safe_name, "rotate_deg": rotate_deg, "watermarked": bool(watermark_text.strip())},
    )
    return _attachment_response(out, f"{stem}_edited.pdf", "application/pdf")


@router.post("/redact")
async def pdf_redact(
    file: UploadFile = File(...),
    terms: str = Form(""),
    redact_emails: bool = Form(True),
    redact_phones: bool = Form(True),
    redact_mykad: bool = Form(True),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    blob = await file.read()
    safe_name = sanitize_filename(file.filename or "document.pdf")
    parsed_terms = [t.strip() for t in (terms or "").replace("\n", ",").split(",") if t.strip()]
    try:
        kind = detect_and_validate_bytes(blob, safe_name, max_bytes=settings.max_upload_bytes)
        if kind != "pdf":
            raise ValueError("Please upload a valid PDF file.")
        out, hit_count = redact_pdf_permanently(
            blob,
            terms=parsed_terms,
            redact_emails=redact_emails,
            redact_phones=redact_phones,
            redact_mykad=redact_mykad,
            max_pages=settings.max_pdf_pages,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    stem = Path(safe_name).stem
    log_audit_event(
        db,
        action="pdf_true_redact",
        mode="local_only",
        file_sha256=sha256_hex(out),
        details={"filename": safe_name, "redacted_regions": hit_count},
    )
    return _attachment_response(
        out,
        f"{stem}_redacted.pdf",
        "application/pdf",
        extra_headers={"X-ClauseGuard-Redactions": str(hit_count)},
    )


@router.post("/convert")
async def pdf_convert(
    files: list[UploadFile] = File(...),
    target_format: str = Form("pdf"),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    validated: list[tuple[str, str, bytes]] = []
    for f in files:
        blob = await f.read()
        safe = sanitize_filename(f.filename or "file")
        try:
            kind = detect_and_validate_bytes(blob, safe, max_bytes=settings.max_upload_bytes)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        validated.append((safe, kind, blob))

    fmt = target_format.lower().strip()
    try:
        if fmt == "pdf":
            out = convert_to_pdf(validated)
            stem = Path(validated[0][0]).stem
            out_name, mime = f"{stem}.pdf", "application/pdf"
        else:
            if len(validated) != 1 or validated[0][1] != "pdf":
                raise ValueError("Converting from PDF requires exactly one PDF file.")
            out, mime, ext = convert_from_pdf(validated[0][2], fmt, max_pages=settings.max_pdf_pages)
            stem = Path(validated[0][0]).stem
            out_name = f"{stem}.{ext}"
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    log_audit_event(
        db,
        action=f"pdf_convert_{fmt}",
        mode="local_only",
        file_sha256=sha256_hex(out),
        details={"input_count": len(validated), "target_format": fmt},
    )
    return _attachment_response(out, out_name, mime)


@router.post("/sanitize")
async def pdf_sanitize(
    file: UploadFile = File(...),
    password: str = Form(""),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    blob = await file.read()
    safe_name = sanitize_filename(file.filename or "document.pdf")
    try:
        kind = detect_and_validate_bytes(blob, safe_name, max_bytes=settings.max_upload_bytes)
        if kind != "pdf":
            raise ValueError("Please upload a valid PDF file.")
        out, stats = sanitize_and_protect_pdf(blob, password=password, max_pages=settings.max_pdf_pages)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    stem = Path(safe_name).stem
    log_audit_event(
        db,
        action="pdf_sanitize",
        mode="local_only",
        file_sha256=sha256_hex(out),
        details={"filename": safe_name, **stats},
    )
    return _attachment_response(
        out,
        f"{stem}_sanitized.pdf",
        "application/pdf",
        extra_headers={
            "X-ClauseGuard-Meta-Removed": str(stats.get("metadata_fields", 0)),
            "X-ClauseGuard-Actions-Removed": str(stats.get("js_or_actions", 0)),
            "X-ClauseGuard-Encrypted": str(stats.get("encrypted_aes256", 0)),
        },
    )
