# ClauseGuard

**Confidential-first AI Vendor Contract Reviewer & 100% Local PDF Toolkit** — built for procurement, finance, legal ops, and corporate teams that handle sensitive agreements (including **Malaysia PDPA 2024** readiness).

---

## Why ClauseGuard Exists

Mid-size and large companies routinely sign vendor MSAs, SaaS renewals, and NDAs under time pressure — risking hidden **auto-renewal traps, Net-90 payment terms, uncapped liability, and PDPA/privacy gaps**, while staff also upload confidential PDFs to shady free online converters/mergers.

ClauseGuard solves both locally:
1. **Confidential-First Contract Review** with **3 explicit data-handling modes**, deterministic PII/entity masking *before* cloud AI calls, page-level verbatim quotes, policy-as-code verdicts, redline counter-clauses, copy-ready negotiation emails, and **v1 ↔ v2 draft diffs**.
2. **100% Local PDF Toolkit** — merge, split/extract/delete pages, rotate, watermark, page numbers, **permanent byte-level redaction**, format conversion (`DOCX`/`TXT`/`MD`/`PNG`/`JPG` ↔ `PDF` / `PNG ZIP`), metadata/JS threat sanitization, and AES-256 PDF password encryption — **zero bytes leave your machine**.

---

## Security & Confidentiality Controls

- **3 Processing Modes:**
  - **Local-Only (Air-Gapped):** Deterministic regex extraction + policy rule engine. Zero outbound calls.
  - **Redacted Cloud AI (Default for Gemini):** Locally scrubs emails, phone numbers, Malaysia MyKad/NRIC, tax IDs, bank account numbers, URLs, optional RM/USD amounts, and custom company keywords into tokens (`[ENTITY_1]`, `[EMAIL_1]`) **before** sending to Gemini, then re-hydrates quotes locally in-memory. Includes an inspectable **Preview Redaction** modal before any API call.
  - **Direct Cloud AI:** Opt-in only, with an explicit warning reminding users that **Gemini Free Tier** permits data use for product improvement — use Paid API / Vertex AI for real confidential documents.
- **Zero-Retention Default & AES-256-GCM Vault:** Temp files are wiped immediately after processing. Optional vault saves encrypt files at rest with AES-256-GCM (`CLAUSEGUARD_VAULT_KEY`) and provide a one-click **Shred All Vault Files** button.
- **True Byte-Level Redaction:** Uses PyMuPDF `apply_redactions(images=PDF_REDACT_IMAGE_PIXELS)` so underlying PDF text bytes are permanently destroyed (never fake black boxes drawn on top).
- **PDF & Prompt-Injection Defenses:** Magic-byte MIME validation, size/page caps, metadata/XMP/JS/`OpenAction`/attachment stripping, `<UNTRUSTED_CONTRACT>` isolation, Pydantic JSON schema, and **deterministic policy rule evaluation** (hidden text inside a vendor PDF cannot override PASS/WARN/BLOCKER verdicts).
- **Tamper-Evident Audit Log:** Append-only SHA-256 hash-chained SQLite log (`GET /api/audit/verify`) recording timestamps, file SHA-256 hashes, and redaction counts — **never raw contract text**.

---

## Quick Setup

### 1. Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 2. Frontend
```bash
cd frontend
npm install
```

### 3. Configure `.env`
Copy `.env.example` to `.env` in the repo root:
- `GEMINI_API_KEY` *(optional — leave blank for 100% offline Local-Only Mode)*
- `CLAUSEGUARD_VAULT_KEY` *(generate 32-byte base64 key with Python `secrets.token_bytes(32)`)*
- Default ports: Frontend `:3001`, Backend `:8001` *(distinct from ClipAgent so both can run side by side)*.

### 4. Run Both Servers (One Command)
```bash
python scripts/dev.py
```
Open **http://localhost:3001**.

---

## Running Tests & Eval Benchmark

```bash
cd backend && pytest -v
cd ../frontend && npm run typecheck && npm run lint && npm run build
```

A ready-to-enable GitHub Actions CI workflow template is included at [`docs/ci-workflow.yml`](docs/ci-workflow.yml).
