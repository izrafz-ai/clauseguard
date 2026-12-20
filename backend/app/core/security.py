"""Security primitives: magic-byte validation, filename sanitization, AES-256-GCM vault, PII scrubber, and hash-chained audit log."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy.orm import Session

from app.models import AuditEvent

GENESIS_HASH = "0" * 64


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sanitize_filename(name: str, fallback: str = "document.pdf") -> str:
    """Strip path traversal, null bytes, and unsafe characters from uploaded/downloaded filenames."""
    base = Path(name or fallback).name
    base = re.sub(r"[\x00-\x1f\x7f<>:\"/\\|?*]", "_", base).strip(". ")
    if not base:
        base = fallback
    return base[:160]


def detect_and_validate_bytes(data: bytes, filename: str, *, max_bytes: int) -> str:
    """Validate upload size and magic bytes (never trusts extension alone). Returns canonical kind."""
    if not data:
        raise ValueError("Uploaded file is empty.")
    if len(data) > max_bytes:
        raise ValueError(f"File exceeds the maximum allowed size ({max_bytes // (1024 * 1024)} MB).")

    ext = Path(filename or "").suffix.lower()
    head = data[:16]

    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"PK\x03\x04"):
        # Confirm ZIP really contains DOCX XML structure
        try:
            with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
                names = set(zf.namelist())
            if "word/document.xml" in names:
                return "docx"
        except zipfile.BadZipFile:
            pass
        raise ValueError("ZIP archive is not a valid DOCX document.")
    if ext in {".txt", ".md", ".markdown"}:
        # Ensure UTF-8 decodable plain text without excessive binary null bytes
        if b"\x00" in data[:4096]:
            raise ValueError("Text file contains binary null bytes and was rejected.")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Text/Markdown file must be valid UTF-8.") from exc
        return "md" if ext in {".md", ".markdown"} else "txt"

    raise ValueError(
        f"Unsupported or mismatched file signature for '{sanitize_filename(filename)}'. "
        "Allowed: PDF, DOCX, PNG, JPG, TXT, MD."
    )


class VaultCrypto:
    """AES-256-GCM authenticated encryption for optional local vault storage."""

    def __init__(self, key_bytes: bytes) -> None:
        if len(key_bytes) != 32:
            raise ValueError("AES-256-GCM requires a 32-byte key.")
        self._aead = AESGCM(key_bytes)

    def encrypt_bytes(self, plaintext: bytes) -> bytes:
        nonce = os.urandom(12)
        ciphertext = self._aead.encrypt(nonce, plaintext, None)
        return b"CGV1" + nonce + ciphertext

    def decrypt_bytes(self, blob: bytes) -> bytes:
        if len(blob) < 16 or not blob.startswith(b"CGV1"):
            raise ValueError("Invalid encrypted vault blob header.")
        nonce = blob[4:16]
        ciphertext = blob[16:]
        return self._aead.decrypt(nonce, ciphertext, None)


@dataclass
class RedactionResult:
    masked_text: str
    token_map: dict[str, str] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def total_redactions(self) -> int:
        return sum(self.counts.values())

    def rehydrate(self, text: str) -> str:
        """Restore masked tokens back into original strings locally (in-memory only)."""
        out = text
        # Longest token first so [ENTITY_10] never collides with [ENTITY_1]
        for token in sorted(self.token_map.keys(), key=len, reverse=True):
            out = out.replace(token, self.token_map[token])
        return out


# Patterns ordered carefully from most specific to broader
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_MYKAD_RE = re.compile(r"\b\d{6}-\d{2}-\d{4}\b")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_URL_RE = re.compile(r"\bhttps?://[^\s<>\"')]+", re.IGNORECASE)
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?60[\s\-]?\d{1,2}[\s\-]?\d{3,4}[\s\-]?\d{3,4}|\+\d{1,3}[\s\-]\(?\d{2,4}\)?[\s\-]?\d{3,4}[\s\-]?\d{3,4})(?!\w)"
)
_BANK_RE = re.compile(
    r"(?i)(\b(?:account|acct|iban|routing|swift|bank)\s*(?:no\.?|number|#|:)?\s{0,3})([A-Z0-9][A-Z0-9\-]{6,22}[A-Z0-9])"
)
_AMOUNT_RE = re.compile(
    r"\b(?:MYR|RM|USD|SGD|EUR|GBP|AUD)\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?\b|\$\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?\b"
)


def scrub_pii(
    text: str,
    *,
    custom_keywords: list[str] | None = None,
    redact_amounts: bool = False,
) -> RedactionResult:
    """Deterministically scrub confidential entities before optional cloud AI analysis."""
    token_map: dict[str, str] = {}
    value_to_token: dict[tuple[str, str], str] = {}
    counts: dict[str, int] = {}

    def _assign(category: str, original: str) -> str:
        key = (category, original.strip().lower())
        if key in value_to_token:
            return value_to_token[key]
        counts[category] = counts.get(category, 0) + 1
        token = f"[{category}_{counts[category]}]"
        value_to_token[key] = token
        token_map[token] = original
        return token

    masked = text

    # 1. Custom company/party keywords first (longest first to prevent partial overlap)
    cleaned_kws = sorted(
        {kw.strip() for kw in (custom_keywords or []) if kw and len(kw.strip()) >= 2},
        key=len,
        reverse=True,
    )
    for kw in cleaned_kws:
        pattern = re.compile(re.escape(kw), re.IGNORECASE)
        masked = pattern.sub(lambda m: _assign("ENTITY", m.group(0)), masked)

    # 2. Structured PII patterns
    masked = _EMAIL_RE.sub(lambda m: _assign("EMAIL", m.group(0)), masked)
    masked = _URL_RE.sub(lambda m: _assign("URL", m.group(0)), masked)
    masked = _MYKAD_RE.sub(lambda m: _assign("MYKAD", m.group(0)), masked)
    masked = _SSN_RE.sub(lambda m: _assign("TAX_ID", m.group(0)), masked)
    masked = _PHONE_RE.sub(lambda m: _assign("PHONE", m.group(0)), masked)
    masked = _BANK_RE.sub(lambda m: f"{m.group(1)}{_assign('BANK_ACCT', m.group(2))}", masked)
    if redact_amounts:
        masked = _AMOUNT_RE.sub(lambda m: _assign("AMOUNT", m.group(0)), masked)

    return RedactionResult(masked_text=masked, token_map=token_map, counts=counts)


def _compute_entry_hash(
    prev_hash: str,
    timestamp: str,
    action: str,
    mode: str,
    file_sha256: str,
    details_json: str,
) -> str:
    payload = f"{prev_hash}|{timestamp}|{action}|{mode}|{file_sha256}|{details_json}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def log_audit_event(
    db: Session,
    *,
    action: str,
    mode: str = "local_only",
    file_sha256: str = "",
    details: dict | None = None,
) -> AuditEvent:
    """Append a tamper-evident SHA-256 hash-chained audit record (never stores raw document text)."""
    last = db.query(AuditEvent).order_by(AuditEvent.id.desc()).first()
    prev_hash = last.entry_hash if last else GENESIS_HASH
    ts = datetime.now(timezone.utc).isoformat()
    safe_details = json.dumps(details or {}, sort_keys=True)
    entry_hash = _compute_entry_hash(prev_hash, ts, action, mode, file_sha256, safe_details)
    ev = AuditEvent(
        timestamp=ts,
        action=action,
        mode=mode,
        file_sha256=file_sha256,
        details_json=safe_details,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


def verify_audit_chain(db: Session) -> dict:
    """Verify integrity of every row in the audit log hash chain."""
    rows = db.query(AuditEvent).order_by(AuditEvent.id.asc()).all()
    expected_prev = GENESIS_HASH
    for row in rows:
        if row.prev_hash != expected_prev:
            return {
                "valid": False,
                "total_events": len(rows),
                "broken_at_id": row.id,
                "reason": "prev_hash mismatch — row missing or reordered.",
            }
        recomputed = _compute_entry_hash(
            row.prev_hash,
            row.timestamp,
            row.action,
            row.mode,
            row.file_sha256,
            row.details_json,
        )
        if recomputed != row.entry_hash:
            return {
                "valid": False,
                "total_events": len(rows),
                "broken_at_id": row.id,
                "reason": "entry_hash mismatch — row content was altered.",
            }
        expected_prev = row.entry_hash
    return {
        "valid": True,
        "total_events": len(rows),
        "broken_at_id": None,
        "latest_hash": expected_prev,
    }
