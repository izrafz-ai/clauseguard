"""Health diagnostics, playbooks CRUD, encrypted vault management, and hash-chained audit log endpoints."""

from __future__ import annotations

import io
import json
import sys
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.security import VaultCrypto, log_audit_event, sanitize_filename, verify_audit_chain
from app.database import get_db
from app.models import AuditEvent, Playbook, VaultItem
from app.schemas import PlaybookOut, PlaybookPayload

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/health")
def health():
    settings = get_settings()
    deps = {}
    for mod in ("fitz", "docx", "reportlab", "PIL", "cryptography", "google.genai"):
        try:
            __import__(mod)
            deps[mod.replace(".", "_")] = True
        except ImportError:
            deps[mod.replace(".", "_")] = False
    return {
        "status": "ok",
        "python": sys.version.split()[0],
        "pymupdf": deps["fitz"],
        "python_docx": deps["docx"],
        "reportlab": deps["reportlab"],
        "pillow": deps["PIL"],
        "cryptography": deps["cryptography"],
        "google_genai": deps["google_genai"],
        "gemini_configured": bool(settings.gemini_api_key),
        "gemini_model": settings.gemini_model,
        "vault_encryption": "AES-256-GCM",
        "vault_key_persistent": not settings.vault_key_ephemeral,
        "ephemeral_default": settings.ephemeral_default,
        "max_upload_mb": settings.max_upload_mb,
        "max_pdf_pages": settings.max_pdf_pages,
        "storage_dir": str(settings.storage_dir),
    }


def _pb_out(pb: Playbook) -> PlaybookOut:
    return PlaybookOut(
        id=pb.id,
        name=pb.name,
        description=pb.description,
        jurisdiction=pb.jurisdiction,
        rules=json.loads(pb.rules_json or "[]"),
        is_builtin=pb.is_builtin,
        created_at=pb.created_at,
        updated_at=pb.updated_at,
    )


@router.get("/playbooks", response_model=list[PlaybookOut])
def list_playbooks(db: Session = Depends(get_db)):
    rows = db.query(Playbook).order_by(Playbook.is_builtin.desc(), Playbook.name.asc()).all()
    return [_pb_out(r) for r in rows]


@router.post("/playbooks", response_model=PlaybookOut)
def create_playbook(payload: PlaybookPayload, db: Session = Depends(get_db)):
    pb = Playbook(
        id=f"custom_{uuid.uuid4().hex[:12]}",
        name=payload.name.strip(),
        description=payload.description.strip(),
        jurisdiction=payload.jurisdiction.strip(),
        rules_json=json.dumps([r.model_dump() for r in payload.rules]),
        is_builtin=False,
    )
    db.add(pb)
    db.commit()
    db.refresh(pb)
    log_audit_event(db, action="playbook_created", mode="local_only", details={"playbook_id": pb.id, "name": pb.name})
    return _pb_out(pb)


@router.put("/playbooks/{playbook_id}", response_model=PlaybookOut)
def update_playbook(playbook_id: str, payload: PlaybookPayload, db: Session = Depends(get_db)):
    pb = db.query(Playbook).filter(Playbook.id == playbook_id).first()
    if not pb:
        raise HTTPException(status_code=404, detail="Playbook not found.")
    pb.name = payload.name.strip()
    pb.description = payload.description.strip()
    pb.jurisdiction = payload.jurisdiction.strip()
    pb.rules_json = json.dumps([r.model_dump() for r in payload.rules])
    db.commit()
    db.refresh(pb)
    log_audit_event(db, action="playbook_updated", mode="local_only", details={"playbook_id": pb.id, "name": pb.name})
    return _pb_out(pb)


@router.delete("/playbooks/{playbook_id}")
def delete_playbook(playbook_id: str, db: Session = Depends(get_db)):
    pb = db.query(Playbook).filter(Playbook.id == playbook_id).first()
    if not pb:
        raise HTTPException(status_code=404, detail="Playbook not found.")
    if pb.is_builtin:
        raise HTTPException(status_code=400, detail="Built-in playbooks cannot be deleted (edit or duplicate instead).")
    db.delete(pb)
    db.commit()
    log_audit_event(db, action="playbook_deleted", mode="local_only", details={"playbook_id": playbook_id})
    return {"deleted": True, "id": playbook_id}


@router.get("/audit")
def list_audit_events(db: Session = Depends(get_db)):
    rows = db.query(AuditEvent).order_by(AuditEvent.id.desc()).limit(200).all()
    return [
        {
            "id": r.id,
            "timestamp": r.timestamp,
            "action": r.action,
            "mode": r.mode,
            "file_sha256": r.file_sha256,
            "details": json.loads(r.details_json or "{}"),
            "prev_hash": r.prev_hash,
            "entry_hash": r.entry_hash,
        }
        for r in rows
    ]


@router.get("/audit/verify")
def verify_audit(db: Session = Depends(get_db)):
    return verify_audit_chain(db)


@router.get("/vault")
def list_vault(db: Session = Depends(get_db)):
    rows = db.query(VaultItem).order_by(VaultItem.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "filename": r.filename,
            "sha256": r.sha256,
            "size_bytes": r.size_bytes,
            "mime_type": r.mime_type,
            "encrypted": True,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/vault/{item_id}/download")
def download_vault_item(item_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    row = db.query(VaultItem).filter(VaultItem.id == item_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Vault item not found.")
    enc_path = Path(row.enc_path)
    if not enc_path.is_file():
        raise HTTPException(status_code=404, detail="Encrypted blob is missing from disk.")
    crypto = VaultCrypto(settings.vault_key_bytes)
    plaintext = crypto.decrypt_bytes(enc_path.read_bytes())
    log_audit_event(db, action="vault_download", mode="local_only", file_sha256=row.sha256, details={"vault_id": row.id})
    safe_name = sanitize_filename(row.filename)
    return StreamingResponse(
        io.BytesIO(plaintext),
        media_type=row.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@router.delete("/vault/{item_id}")
def delete_vault_item(item_id: str, db: Session = Depends(get_db)):
    row = db.query(VaultItem).filter(VaultItem.id == item_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Vault item not found.")
    enc_path = Path(row.enc_path)
    if enc_path.is_file():
        # Overwrite bytes briefly before unlink (best-effort shred on flash storage)
        size = enc_path.stat().st_size
        try:
            enc_path.write_bytes(b"\x00" * min(size, 65536))
        except OSError:
            pass
        enc_path.unlink(missing_ok=True)
    sha = row.sha256
    db.delete(row)
    db.commit()
    log_audit_event(db, action="vault_shred_item", mode="local_only", file_sha256=sha, details={"vault_id": item_id})
    return {"shredded": True, "id": item_id}


@router.post("/vault/shred")
def shred_all_vault(db: Session = Depends(get_db)):
    rows = db.query(VaultItem).all()
    count = 0
    for row in rows:
        enc_path = Path(row.enc_path)
        if enc_path.is_file():
            try:
                enc_path.write_bytes(b"\x00" * min(enc_path.stat().st_size, 65536))
            except OSError:
                pass
            enc_path.unlink(missing_ok=True)
        db.delete(row)
        count += 1
    db.commit()
    log_audit_event(db, action="vault_shred_all", mode="local_only", details={"shredded_count": count})
    return {"shredded_count": count}
