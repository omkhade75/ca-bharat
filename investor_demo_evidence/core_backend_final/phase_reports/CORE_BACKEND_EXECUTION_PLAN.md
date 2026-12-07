# CA Bharat AI — Core Backend Execution Plan & Mandatory Rules

**Project Deadline:** Thursday, 10 December 2026  
**Scope:** Local-First Deterministic Tax & Document Intelligence Backend  
**Created:** 2026-12-07 (Phase 01 Baseline)

---

## Mandatory Global Rules (All Phases)

Every phase of backend and storage engineering MUST strictly obey the following invariants without exception:

1. **Laptop-Local Data Residency:** All customer financial data, documents, extracted records, reconciliations, tax computations, and audit logs must remain strictly on the owner's laptop.
2. **Local Database & File Storage Only:** Use local SQLite (`WAL` mode, foreign keys enforced) and local filesystem storage (`CA_BHARAT_DATA_ROOT`, default `D:/CA_Bharat_Local_Data/`).
3. **Zero Cloud Storage or External DBs:** No Supabase, Firebase, external PostgreSQL cloud services, Amazon S3, Cloudflare R2, or third-party object storage.
4. **Zero External AI Transmission:** Customer documents, extracted text, PAN/Aadhaar, financial figures, or prompts must **never** be transmitted to external LLM/cloud AI APIs (`GEMINI_API_KEY`, `GROQ_API_KEY`, OpenAI, etc. disabled in local-only mode).
5. **100% Local Processing:** All PDF/CSV/XLSX/OCR extraction, schema validation, 3-way reconciliation, tax calculation, ITR preparation, and Excel/JSON/PDF report generation must execute locally in deterministic Python.
6. **Preserve Existing Functionality:** Keep the existing landing page, light/dark themes, authenticated workspace, RBAC boundaries, and passing regression test suites intact across every phase.
7. **No Fabricated Extraction:** Never invent, hallucinate, mock, or backfill extracted document fields. Every field must come directly from deterministic parsing of the stored file or explicit CA correction.
8. **Strict QA Data Isolation:** Never use QA expected-answer files (`qa_expected/`, synthetic expected JSONs) as runtime financial data or parser shortcuts.
9. **Never Coerce Unknown to Zero:** Missing, unreadable, or unverified financial values must remain `null`/`None` with explicit missing-field status — never silently converted to `0` or `0.0`.
10. **Strict Git & Deployment Gate:** Never commit, push, or deploy changes without explicit approval from the project owner.
11. **Zero Confidential Data in Git:** Never commit customer records, private vault documents, or runtime `.db`/`.bak` files to source control.
12. **Explicit Unsupported Boundaries:** Unsupported statutory forms, unverified schedules, or unreadable image scans without OCR must remain explicitly marked unsupported / manual-review-required.

---

## Phased Architecture Plan

### Phase 01 — Local Database & Permanent Storage (Active)
- Centralize storage under configurable `CA_BHARAT_DATA_ROOT` (`D:/CA_Bharat_Local_Data/`):
  - `database/ca_bharat.db`
  - `firms/<firm_id>/<customer_id>_<sanitized_name>/AY_<YYYY_YY>/{01_original_documents..08_financial_insights}/`
  - `backups/`
- Migrate existing SQLite records (`firms`, `users`, `taxpayer_profiles`, `tax_cases`, `uploaded_documents`, `reconciliation_items`, `tax_computations`, `canonical_*`, `audit_logs`) and existing vault binaries safely without data loss.
- Enforce atomic file writes (`temp` + `fsync` + `os.replace`), SHA-256 verification, duplicate-within-case detection, immutable version history (`document_versions`), extraction job tracking (`extraction_jobs`), generated artifact registry (`generated_artifacts`), and local-only mode blocking external AI & Render/Supabase defaults.
- Verify with Phase 01 acceptance tests and full regression suite, documented in `PHASE_01_LOCAL_STORAGE_REPORT.md`.

### Subsequent Phases (Pending Owner Instruction)
- Do **not** begin Phase 02+ until Phase 01 is reviewed and approved by the owner.
