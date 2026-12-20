"""Security & 100% local PDF toolkit tests (true redaction byte removal, sanitization, AES-256 vault, audit chain, magic bytes)."""

from __future__ import annotations

import pymupdf as fitz
import pytest

from app.config import get_settings, reset_settings_cache
from app.core.pdf_tools import (
    convert_from_pdf,
    convert_to_pdf,
    merge_pdfs,
    organize_pdf,
    redact_pdf_permanently,
    sanitize_and_protect_pdf,
)
from app.core.security import (
    VaultCrypto,
    detect_and_validate_bytes,
    log_audit_event,
    scrub_pii,
    verify_audit_chain,
)
from app.database import get_session_factory, init_db, reset_db_cache
from app.models import AuditEvent


def _make_pdf(text_pages: list[str], *, metadata: dict | None = None, add_js: bool = False) -> bytes:
    doc = fitz.open()
    for txt in text_pages:
        page = doc.new_page()
        page.insert_text((50, 80), txt, fontsize=11)
    if metadata:
        doc.set_metadata(metadata)
    if add_js:
        cat = doc.pdf_catalog()
        js_xref = doc.get_new_xref()
        doc.update_object(js_xref, "<< /S /JavaScript /JS (app.alert('xss')) >>")
        doc.xref_set_key(cat, "OpenAction", f"{js_xref} 0 R")
    out = doc.tobytes()
    doc.close()
    return out


def test_magic_byte_validation_rejects_spoofed_pdf():
    with pytest.raises(ValueError, match="Unsupported or mismatched"):
        detect_and_validate_bytes(b"NOT_A_PDF_EXECUTABLE", "contract.pdf", max_bytes=1024 * 1024)
    valid = _make_pdf(["Hello"])
    assert detect_and_validate_bytes(valid, "fake.txt", max_bytes=1024 * 1024) == "pdf"


def test_pii_scrubber_and_rehydrate_round_trip():
    raw = (
        "Contact legal@acmepay.com or +60 12-345 6789. "
        "MyKad: 900102-14-5521. Account No: MBB1234567890. "
        "Between Acme Sdn Bhd and Beta Corp. Fee: RM 50,000.00."
    )
    res = scrub_pii(raw, custom_keywords=["Acme Sdn Bhd", "Beta Corp"], redact_amounts=True)
    assert "legal@acmepay.com" not in res.masked_text
    assert "900102-14-5521" not in res.masked_text
    assert "Acme Sdn Bhd" not in res.masked_text
    assert "RM 50,000.00" not in res.masked_text
    assert res.total_redactions >= 6
    assert res.rehydrate(res.masked_text) == raw


def test_true_redaction_permanently_removes_underlying_bytes():
    secret = "PROJECT_FALCON_9988"
    pdf = _make_pdf([
        f"Confidential Deal: {secret}\nEmail: ceo@secret.my\nMyKad: 880506-10-4321\nKeep this public line."
    ], metadata={"author": "Hidden Exec", "title": "Secret Deal"})
    redacted, hits = redact_pdf_permanently(
        pdf,
        terms=[secret],
        redact_emails=True,
        redact_mykad=True,
    )
    assert hits >= 3
    with fitz.open(stream=redacted, filetype="pdf") as doc:
        extracted = doc[0].get_text("text")
        assert secret not in extracted
        assert "ceo@secret.my" not in extracted
        assert "880506-10-4321" not in extracted
        assert "Keep this public line." in extracted
        assert not (doc.metadata or {}).get("author")
    assert secret.encode("utf-8") not in redacted


def test_sanitize_strips_metadata_and_openaction_js_and_encrypts():
    pdf = _make_pdf(["Clean body text"], metadata={"author": "Alice", "subject": "Draft"}, add_js=True)
    clean, stats = sanitize_and_protect_pdf(pdf)
    assert stats["metadata_fields"] >= 2
    assert stats["js_or_actions"] >= 1
    with fitz.open(stream=clean, filetype="pdf") as doc:
        assert not (doc.metadata or {}).get("author")
        assert doc.xref_get_key(doc.pdf_catalog(), "OpenAction")[0] == "null"

    locked, lstats = sanitize_and_protect_pdf(pdf, password="TopSecret!23")
    assert lstats["encrypted_aes256"] == 1
    with fitz.open(stream=locked, filetype="pdf") as doc:
        assert bool(doc.needs_pass) is True
        assert doc.authenticate("TopSecret!23") > 0


def test_merge_organize_and_convert_roundtrip():
    p1 = _make_pdf(["Page One"])
    p2 = _make_pdf(["Page Two", "Page Three"])
    merged = merge_pdfs([p1, p2])
    with fitz.open(stream=merged, filetype="pdf") as doc:
        assert doc.page_count == 3

    edited = organize_pdf(merged, keep_pages="1,3", rotate_deg=90, watermark_text="CONFIDENTIAL", add_page_numbers=True)
    with fitz.open(stream=edited, filetype="pdf") as doc:
        assert doc.page_count == 2
        assert doc[0].rotation == 90

    txt_pdf = convert_to_pdf([("notes.md", "md", b"# Heading\n\nClause line here.")])
    docx_bytes, mime, ext = convert_from_pdf(txt_pdf, "docx")
    assert ext == "docx" and "wordprocessingml" in mime and len(docx_bytes) > 500
    zip_bytes, zmime, zext = convert_from_pdf(txt_pdf, "png_zip")
    assert zext == "zip" and zmime == "application/zip" and zip_bytes.startswith(b"PK")


def test_vault_aes256_gcm_roundtrip_and_tamper_rejection():
    key = b"\x11" * 32
    crypto = VaultCrypto(key)
    ct = crypto.encrypt_bytes(b"Secret NDA contents")
    assert b"Secret NDA" not in ct
    assert crypto.decrypt_bytes(ct) == b"Secret NDA contents"

    # Flip one byte -> GCM tag rejects tampering
    tampered = bytearray(ct)
    tampered[-1] ^= 0xFF
    with pytest.raises(Exception):
        crypto.decrypt_bytes(bytes(tampered))


def test_hash_chained_audit_log_detects_tampering(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_PATH", str(tmp_path / "storage"))
    reset_settings_cache()
    reset_db_cache()
    init_db()
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        log_audit_event(db, action="upload", mode="local_only", file_sha256="aaa", details={"pages": 2})
        ev2 = log_audit_event(db, action="redact", mode="local_only", file_sha256="bbb", details={"hits": 4})
        assert verify_audit_chain(db)["valid"] is True

        # Tamper row directly in SQLite
        row = db.query(AuditEvent).filter(AuditEvent.id == ev2.id).first()
        row.details_json = '{"hits": 0}'
        db.commit()
        res = verify_audit_chain(db)
        assert res["valid"] is False
        assert res["broken_at_id"] == ev2.id

    reset_db_cache()
    reset_settings_cache()
    assert get_settings() is not None
