"""Contract review endpoints: Redaction preview, analyze (+ optional v2 diff), and review metadata history."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.analyzer import analyze_contract, compute_contract_diff
from app.core.pdf_tools import extract_pages_from_docx, extract_pages_from_pdf
from app.core.security import (
    VaultCrypto,
    detect_and_validate_bytes,
    log_audit_event,
    sanitize_filename,
    scrub_pii,
    sha256_hex,
)
from app.database import get_db
from app.models import Playbook, ReviewRecord, VaultItem

router = APIRouter(prefix="/api", tags=["review"])


def _parse_keywords(raw: str) -> list[str]:
    return [k.strip() for k in (raw or "").replace("\n", ",").split(",") if k.strip()]


def _extract_contract_pages(data: bytes, filename: str, max_bytes: int, max_pages: int):
    kind = detect_and_validate_bytes(data, filename, max_bytes=max_bytes)
    if kind == "pdf":
        return extract_pages_from_pdf(data, max_pages=max_pages), kind
    if kind == "docx":
        return extract_pages_from_docx(data), kind
    raise ValueError("Contract review supports PDF or DOCX files. Convert other formats in Local PDF Tools first.")


@router.post("/review/redact-preview")
async def preview_redaction(
    file: UploadFile = File(...),
    custom_keywords: str = Form(""),
    redact_amounts: bool = Form(False),
    db: Session = Depends(get_db),
):
    """Extract text locally and show exactly what will be masked BEFORE any cloud AI call."""
    settings = get_settings()
    data = await file.read()
    safe_name = sanitize_filename(file.filename or "contract.pdf")
    try:
        pages, kind = _extract_contract_pages(data, safe_name, settings.max_upload_bytes, settings.max_pdf_pages)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    file_hash = sha256_hex(data)
    full_text = "\n\n".join(f"=== PAGE {p.page} ===\n{p.text}" for p in pages)
    redaction = scrub_pii(
        full_text,
        custom_keywords=_parse_keywords(custom_keywords),
        redact_amounts=redact_amounts,
    )
    log_audit_event(
        db,
        action="redact_preview",
        mode="local_only",
        file_sha256=file_hash,
        details={
            "filename": safe_name,
            "pages": len(pages),
            "redactions": redaction.total_redactions,
            "counts": redaction.counts,
        },
    )
    return {
        "filename": safe_name,
        "kind": kind,
        "sha256": file_hash,
        "page_count": len(pages),
        "word_count": len(full_text.split()),
        "total_redactions": redaction.total_redactions,
        "redaction_counts": redaction.counts,
        "masked_preview": redaction.masked_text[:12000],
        "truncated": len(redaction.masked_text) > 12000,
    }


@router.post("/review/analyze")
async def analyze_upload(
    file: UploadFile = File(...),
    file_v2: Optional[UploadFile] = File(None),
    playbook_id: str = Form("corporate_msa"),
    mode: str = Form("redacted_cloud"),
    custom_keywords: str = Form(""),
    redact_amounts: bool = Form(False),
    save_to_vault: bool = Form(False),
    db: Session = Depends(get_db),
):
    """Analyze contract PDF/DOCX (+ optional v2 draft) against a company playbook."""
    if mode not in {"local_only", "redacted_cloud", "direct_cloud"}:
        raise HTTPException(status_code=400, detail="Invalid processing mode.")
    settings = get_settings()
    playbook = db.query(Playbook).filter(Playbook.id == playbook_id).first()
    if not playbook:
        raise HTTPException(status_code=404, detail="Selected playbook not found.")
    rules = json.loads(playbook.rules_json or "[]")

    data = await file.read()
    safe_name = sanitize_filename(file.filename or "contract.pdf")
    try:
        pages_v1, kind_v1 = _extract_contract_pages(data, safe_name, settings.max_upload_bytes, settings.max_pdf_pages)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    file_hash = sha256_hex(data)
    kws = _parse_keywords(custom_keywords)

    analysis_v1, redaction_v1 = analyze_contract(
        pages_v1,
        rules,
        settings,
        filename=safe_name,
        mode=mode,
        custom_keywords=kws,
        redact_amounts=redact_amounts,
    )

    diff_result = None
    analysis_v2_dict = None
    has_v2 = False
    if file_v2 is not None and (file_v2.filename or "").strip():
        data_v2 = await file_v2.read()
        safe_v2 = sanitize_filename(file_v2.filename or "contract_v2.pdf")
        try:
            pages_v2, _ = _extract_contract_pages(data_v2, safe_v2, settings.max_upload_bytes, settings.max_pdf_pages)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"v2 file error: {exc}") from exc
        analysis_v2, _ = analyze_contract(
            pages_v2,
            rules,
            settings,
            filename=safe_v2,
            mode=mode,
            custom_keywords=kws,
            redact_amounts=redact_amounts,
        )
        diff_result = compute_contract_diff(pages_v1, pages_v2, analysis_v1, analysis_v2)
        analysis_v2_dict = asdict(analysis_v2)
        has_v2 = True

    vault_item_id = None
    if save_to_vault:
        crypto = VaultCrypto(settings.vault_key_bytes)
        encrypted = crypto.encrypt_bytes(data)
        item = VaultItem(
            filename=safe_name,
            sha256=file_hash,
            size_bytes=len(data),
            mime_type="application/pdf" if kind_v1 == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            enc_path="",
        )
        db.add(item)
        db.flush()
        enc_file = settings.vault_dir / f"{item.id}.enc"
        enc_file.write_bytes(encrypted)
        item.enc_path = str(enc_file)
        vault_item_id = item.id

    rec = ReviewRecord(
        filename=safe_name,
        file_sha256=file_hash,
        mode=mode,
        analysis_engine=analysis_v1.engine,
        playbook_id=playbook.id,
        playbook_name=playbook.name,
        risk_score=analysis_v1.risk_score,
        blocker_count=analysis_v1.blocker_count,
        warn_count=analysis_v1.warn_count,
        pass_count=analysis_v1.pass_count,
        redaction_count=redaction_v1.total_redactions if mode == "redacted_cloud" else 0,
        has_v2=has_v2,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    log_audit_event(
        db,
        action="contract_review",
        mode=mode,
        file_sha256=file_hash,
        details={
            "review_id": rec.id,
            "filename": safe_name,
            "playbook": playbook.name,
            "engine": analysis_v1.engine,
            "risk_score": analysis_v1.risk_score,
            "blockers": analysis_v1.blocker_count,
            "redactions": redaction_v1.total_redactions,
            "ephemeral_wiped": not save_to_vault,
            "has_v2": has_v2,
        },
    )

    return {
        "review_id": rec.id,
        "filename": safe_name,
        "sha256": file_hash,
        "page_count": len(pages_v1),
        "mode": mode,
        "ephemeral_zero_retention": not save_to_vault,
        "vault_item_id": vault_item_id,
        "playbook": {"id": playbook.id, "name": playbook.name, "jurisdiction": playbook.jurisdiction},
        "redaction_summary": {
            "total": redaction_v1.total_redactions,
            "counts": redaction_v1.counts,
            "applied_before_cloud": mode == "redacted_cloud",
        },
        "analysis": asdict(analysis_v1),
        "analysis_v2": analysis_v2_dict,
        "diff": diff_result,
    }


@router.get("/reviews")
def list_reviews(db: Session = Depends(get_db)):
    rows = db.query(ReviewRecord).order_by(ReviewRecord.created_at.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "filename": r.filename,
            "file_sha256": r.file_sha256,
            "mode": r.mode,
            "analysis_engine": r.analysis_engine,
            "playbook_name": r.playbook_name,
            "risk_score": r.risk_score,
            "blocker_count": r.blocker_count,
            "warn_count": r.warn_count,
            "pass_count": r.pass_count,
            "redaction_count": r.redaction_count,
            "has_v2": r.has_v2,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.delete("/reviews/{review_id}")
def delete_review(review_id: str, db: Session = Depends(get_db)):
    row = db.query(ReviewRecord).filter(ReviewRecord.id == review_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Review record not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": review_id}
