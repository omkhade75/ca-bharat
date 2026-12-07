# PHASE 01 — CA Bharat AI Local Database & Permanent Storage Report

**Completion Date:** 2026-12-07  
**Scope Completed:** Phase 01 (Local Database, Configurable Private Storage, Secure Upload & Versioning, Local-Only Residency, Acceptance & Regression Verification)  
**Deadline:** Thursday, 10 December 2026

---

## 1. Actual Local Database & Storage Locations

All customer records, tax cases, document binaries, extracted JSON artifacts, and pre-migration SQLite backups now reside strictly on the local Windows machine under `CA_BHARAT_DATA_ROOT`:

- **Configurable Data Root (`CA_BHARAT_DATA_ROOT`):** `D:/CA_Bharat_Local_Data` (`D:\CA_Bharat_Local_Data`)
- **Actual SQLite Database Path (`DATABASE_URL`):** `D:/CA_Bharat_Local_Data/database/ca_bharat.db` (`sqlite:///D:/CA_Bharat_Local_Data/database/ca_bharat.db`, size `1,277,952 bytes`)
- **Live `/health/db` Check:** `status = CONNECTED`, `dialect = sqlite`, `supabase_configured = false`, `tables_count = 23`, `migrations_applied = 11`
- **Actual Customer Storage Root:** `D:\CA_Bharat_Local_Data\firms`
- **Pre-Migration & Legacy Backups (`D:\CA_Bharat_Local_Data\backups`):**
  - `ca_bharat_pre_phase01_20261207_173146.db` (`1,085,440 bytes`)
  - `ca_bharat_legacy_backup_20261207_120735.db` (`1,085,440 bytes`)
  - `ca_bharat.pre_migration.bak` (`1,085,440 bytes`)

---

## 2. Files Added & Modified

### Governance, Setup & Migration Scripts
- [CORE_BACKEND_EXECUTION_PLAN.md](file:///D:/projects/ca%20Bharat/CORE_BACKEND_EXECUTION_PLAN.md) — Recorded mandatory laptop-local residency, zero external AI transmission, no fabricated extraction, and approval gates for all upcoming phases.
- [LOCAL_SETUP_AND_RECOVERY.md](file:///D:/projects/ca%20Bharat/LOCAL_SETUP_AND_RECOVERY.md) — Documented Windows local-only setup, environment variables, startup workflow, and local SQLite/vault backup & recovery commands.
- [start_local.ps1](file:///D:/projects/ca%20Bharat/start_local.ps1) — One-command Windows local startup launching FastAPI (`127.0.0.1:8000`) and Vite (`127.0.0.1:5173`) with `LOCAL_ONLY_MODE=true` and `DISABLE_EXTERNAL_AI=true`.
- [.env.example](file:///D:/projects/ca%20Bharat/.env.example) & [backend/.env.example](file:///D:/projects/ca%20Bharat/backend/.env.example) — Local-first configuration templates (`CA_BHARAT_DATA_ROOT=D:/CA_Bharat_Local_Data`, `LOCAL_ONLY_MODE=true`, `DISABLE_EXTERNAL_AI=true`, no Render default).
- [.gitignore](file:///D:/projects/ca%20Bharat/.gitignore) — Ignores runtime `.env.local`, `backend/.env`, `CA_Bharat_Local_Data/`, `local_data/`, `backups/`, and `.db*`/`.sqlite*` files.
- [backend/scripts/migrate_to_local_data_root.py](file:///D:/projects/ca%20Bharat/backend/scripts/migrate_to_local_data_root.py) — Safe idempotent migration script copying the legacy database and private vault files into `CA_BHARAT_DATA_ROOT` with SHA-256 verification and JSON artifact backfilling.

### Backend Architecture, Storage, Database & API Routes
- [backend/app/config.py](file:///D:/projects/ca%20Bharat/backend/app/config.py) — Added `CA_BHARAT_DATA_ROOT`, `LOCAL_ONLY_MODE=True`, `DISABLE_EXTERNAL_AI=True`, and `DATABASE_URL` defaults.
- [backend/app/db/session.py](file:///D:/projects/ca%20Bharat/backend/app/db/session.py) — Implemented `is_local_only_mode()`, `get_local_data_root()`, local SQLite routing in `get_database_url()` (blocking Supabase/cloud DB URLs unless explicitly opted in via `ALLOW_SUPABASE=true`), SQLite WAL & foreign-key pragmas, and backup redirection to `<CA_BHARAT_DATA_ROOT>/backups/`.
- [backend/app/db/models.py](file:///D:/projects/ca%20Bharat/backend/app/db/models.py) — Extended `DBClientProfile` (`storage_folder_slug`, `storage_folder_path`), `DBTaxCase` (`storage_case_path`), `DBUploadedDocument` (`original_filename`, `version_number`, `parent_document_id`, `is_latest_version`, `is_duplicate`, `duplicate_of_doc_id`, `extracted_json_path`), and added `DBDocumentVersion`, `DBExtractionJob`, and `DBGeneratedArtifact`.
- [backend/app/db/migrations.py](file:///D:/projects/ca%20Bharat/backend/app/db/migrations.py) — Added versioned migration `011_phase1_local_storage_and_versions` adding columns cleanly and backfilling existing `uploaded_documents` rows.
- [backend/app/services/storage_service.py](file:///D:/projects/ca%20Bharat/backend/app/services/storage_service.py) — Unified private storage around `<CA_BHARAT_DATA_ROOT>/firms/<firm_id>/<customer_id>_<sanitized_name>/AY_<YYYY_YY>/` with all 8 canonical stage subdirectories (`01_original_documents` through `08_financial_insights`), PAN/Aadhaar scrubbing from folder slugs (`build_customer_folder_slug`), `ensure_customer_case_directories()`, `save_stage_artifact()`, atomic writes, path-traversal confinement, and updated `BackupRecoveryService.EXPORT_MODELS`.
- [backend/app/db/repository.py](file:///D:/projects/ca%20Bharat/backend/app/db/repository.py) — Preserved immutable customer `storage_folder_slug`/`storage_folder_path` across renames; added case-scoped duplicate detection (`find_duplicate_in_case`), category version tracking (`get_latest_category_document`), FK-safe `record_document_version_and_job()`, and clean dependent cleanup in `delete_document()`.
- [backend/app/services/tenant_resolver.py](file:///D:/projects/ca%20Bharat/backend/app/services/tenant_resolver.py) — Updated `ensure_tax_case_for_client()` to provision customer/AY directory trees and persist storage paths on `DBClientProfile` and `DBTaxCase`.
- [backend/app/models/client_models.py](file:///D:/projects/ca%20Bharat/backend/app/models/client_models.py) & [backend/app/models/document_models.py](file:///D:/projects/ca%20Bharat/backend/app/models/document_models.py) — Made `ClientProfile.id` optional for server-side opaque customer ID generation; added versioning/duplicate metadata fields on `DocumentRecord`.
- [backend/app/api/routes_clients.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_clients.py) — Generates unique opaque customer IDs (`cli-<hex>`) when omitted, provisions customer/AY directory structures on onboarding, ensures directory slugs exclude PAN/Aadhaar, and cascades child cleanup on delete.
- [backend/app/api/routes_documents.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_documents.py), [backend/app/api/routes_portal.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_portal.py), [backend/app/api/routes_demo.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_demo.py) — Routed CA uploads, Client Portal uploads, and Upload Link uploads through `persist_document_with_versioning()` with SHA-256 duplicate checks (`reject_duplicates` -> `409`), immutable version chaining (`v1` -> `v2` without overwriting originals), `02_extracted_json/` persistence, and DB row cleanup.
- [backend/app/parsers/hybrid_extractor.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/hybrid_extractor.py) — Blocked outbound HTTP calls to external LLM providers (Gemini/Groq) in `_layer1_optional_llm()` whenever `LOCAL_ONLY_MODE` or `DISABLE_EXTERNAL_AI` is enabled.

### Frontend & Test Harness
- [src/services/apiClient.js](file:///D:/projects/ca%20Bharat/src/services/apiClient.js) — Removed fallback to remote Render backend (`ca-bharat-ai.onrender.com`); defaults strictly to `http://localhost:8000` (with `VITE_API_URL` override, e.g. `http://localhost:8000` or `http://127.0.0.1:8000`).
- [backend/tests/conftest.py](file:///D:/projects/ca%20Bharat/backend/tests/conftest.py) — Isolated pytest `CA_BHARAT_DATA_ROOT`, `STORAGE_ROOT`, and `DATABASE_URL` inside temporary directories per session so tests never mutate `D:/CA_Bharat_Local_Data/`.
- [backend/tests/test_phase1_local_storage_acceptance.py](file:///D:/projects/ca%20Bharat/backend/tests/test_phase1_local_storage_acceptance.py) — End-to-end Phase 01 acceptance suite covering identical customer names, folder layout, PDF/XLSX/CSV upload, SHA-256 duplicate detection, non-overwriting versions, cross-customer/cross-firm access control, path traversal blocking, customer rename preservation, DB persistence across fresh engine/session reload, and local-only AI/DB blocking.

---

## 3. Database Migration & Migrated Customer Evidence

- **Applied Schema Migrations (11/11):**
  `001_part1_baseline_schema`, `002_phase1_multi_firm_tenancy`, `003_phase2_canonical_tax_workbench`, `004_phase3_governance_and_lifecycle`, `005_phase4_ops_storage_and_retention`, `006_phase4_hardening_verification_retention`, `007_phase4_regulatory_handoff_evidence`, `008_normalize_legacy_verified_lifecycle`, `009_investor_demo_flags`, `010_fix_sqlite_taxpayer_pan_index`, `011_phase1_local_storage_and_versions`.
- **Preserved Real/Migrated Customer Data in `D:/CA_Bharat_Local_Data/database/ca_bharat.db`:**
  - `taxpayer_profiles`: `1` (`id = client-gov-emp-20l`, `name = Vikram Kulkarni`, `storage_folder_slug = client-gov-emp-20l_Vikram_Kulkarni`)
  - `tax_cases`: `1` (`id = case-client-gov-emp-20l-202627-68d688`, `assessment_year = 2026-27`)
  - `uploaded_documents`: `25` (all `25/25` verified via `PrivateStorageService.read_private_file()` with SHA-256 checksum match, `0` missing/corrupt)
  - `document_versions`: `25`
  - `extraction_jobs`: `25`
  - `generated_artifacts`: `25`
- **Verified Physical Directory Tree Under `D:\CA_Bharat_Local_Data`:**
  - `D:\CA_Bharat_Local_Data\backups`
  - `D:\CA_Bharat_Local_Data\database`
  - `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\01_original_documents`
  - `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\02_extracted_json`
  - `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\03_extracted_excel`
  - `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\04_validation`
  - `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\05_reconciliation`
  - `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\06_tax_computation`
  - `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\07_itr_preparation`
  - `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\08_financial_insights`

---

## 4. Acceptance & Regression Test Results

All checks below ran after the final edit:

| Check | Command | Result |
| --- | --- | --- |
| Full Backend Suite (incl. Phase 01 Acceptance Tests) | `python -m pytest backend/tests -q` | **115 passed, 0 failed** in `71.86s` |
| Frontend Test Suite | `npm test` (`vitest run`) | **14 test files passed (47 tests), 0 failed** in `18.11s` |
| Frontend Production Bundle | `npm run build` (`vite build`) | **Succeeded cleanly** (`608 modules transformed`, built in `900ms`) |
| Live Local Storage & DB Health Verification | Direct `TestClient(app)` + `SessionLocal()` check against `D:\CA_Bharat_Local_Data` | `/health` `200`, `/health/db` `CONNECTED` (`sqlite`, `23` tables, `11` migrations), `25/25` migrated docs verified |

Key acceptance behaviours verified by [test_phase1_local_storage_acceptance.py](file:///D:/projects/ca%20Bharat/backend/tests/test_phase1_local_storage_acceptance.py):
- Creating two customers both named `Rahul Sharma` generates two distinct opaque customer IDs and two separate `firms/<firm_id>/<client_id>_Rahul_Sharma/AY_2026_27/...` directory trees with zero PAN/Aadhaar strings in folder names.
- Uploading `.pdf`, `.xlsx`, and `.csv` stores immutable originals in `01_original_documents/`, computes SHA-256, writes extracted JSON artifacts in `02_extracted_json/`, and persists `DBDocumentVersion`, `DBExtractionJob`, and `DBGeneratedArtifact`.
- Re-uploading the identical SHA-256 inside the same case returns `409 Conflict` when `reject_duplicates=true` (and flags `is_duplicate=True` without overwriting bytes when allowed).
- Uploading an updated statement for the same category creates `version_number=2` while preserving `v1` on disk and in `document_versions`.
- Renaming customer 1 (`Rahul Sharma` -> `Rahul K. Sharma`) preserves the immutable folder slug so all previously uploaded downloads still succeed.
- Cross-firm and unassigned access attempts receive `403 Forbidden`; path traversal in uploaded filenames is sanitized to bare filenames confined inside the firm/customer root.
- Disposing the SQLAlchemy engine and opening a fresh session confirms persisted clients, cases, documents, versions, extraction jobs, and artifacts survive backend restarts.
- `HybridTwoLayerExtractor._layer1_optional_llm()` makes zero external HTTP calls (`httpx.post` never invoked) under `LOCAL_ONLY_MODE=true` / `DISABLE_EXTERNAL_AI=true`, and cloud PostgreSQL/Supabase URLs fall back to local SQLite.

---

## 5. Remaining Limitations & Notes for Future Phases

1. **Legacy Pre-Phase-01 Repo Artifacts Retained Safely:** The original `backend/ca_bharat.db` and `backend/data/private_vault/` files remain untouched on disk as a read-only pre-migration snapshot alongside the verified backups in `D:\CA_Bharat_Local_Data\backups\`; they can be archived or cleaned manually after owner sign-off.
2. **Stage Folders `03`–`08` Provisioned Ahead of Downstream Phases:** All eight stage subdirectories (`01_original_documents` through `08_financial_insights`) are automatically created per customer/AY case and supported by `PrivateStorageService.save_stage_artifact()`; downstream Excel/Validation/Reconciliation/Tax/ITR/Insights writers will wire into stages `03`–`08` in their respective upcoming phases.
3. **Uncommitted Local Workspace Changes:** Per Phase 01 governance rules, changes have **not** been committed or pushed to GitHub (`git status` confirms local runtime `.env.local`, `backend/.env`, and `D:\CA_Bharat_Local_Data` remain ignored).
