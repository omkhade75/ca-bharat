# CA BHARAT AI — PHASE 5A: COMPREHENSIVE CODEBASE AUDIT & BASELINE FREEZE

**Audit Date:** 2026-12-01  
**Target Workspace:** `d:\projects\ca Bharat`  
**Audit Scope:** Full-stack codebase inspection, repository/Git hygiene, security & tenant isolation review, canonical data consistency, official CBDT ITR-1..ITR-4 filing validation, filing lifecycle state machine, and isolated baseline execution.  
**Operational Mode:** **Read-Only Audit & Baseline Freeze** — zero application source code files modified, zero Git commits created, zero pushes, and zero deployments executed.

---

## 1. Executive Summary

CA Bharat AI has progressed substantially beyond its initial frontend prototype into a full-stack multi-tenant Chartered Accountant platform (React 19 + Vite 8 + Tailwind v4 frontend; FastAPI + SQLAlchemy + Pydantic v2 backend; deterministic PyMuPDF/pdfplumber parsers; versioned canonical tax snapshots; pinned CBDT Draft-04 schema validation; OpenPyXL 7-sheet audit workpapers; Fernet-encrypted private document storage and backup archives; and a 16-state external filing & e-verification lifecycle).

### Historical Claims vs. Verified Phase 5A Reality
| Metric / Claim | Historical Phase 4 Report Claim | Phase 5A Independently Verified Baseline | Delta / Verification Note |
|---|---|---|---|
| Backend Pytest Suite | 85 passed | **91 passed, 0 failed, 0 skipped** (`65.12s`, 1 `fitz` warning) | **+6 tests verified** (regulatory handoff boundary tests included; isolated via `conftest.py`) |
| Frontend Vitest Suite | 30 tests / 10 files | **31 passed across 10 files, 0 failed, 0 skipped** (`13.80s`) | **+1 test verified** (`VERIFIED_LATE` / offline disclaimer test included) |
| Frontend Vite Build | 565 modules transformed | **565 modules transformed**, built in **532ms** | Verified; single main JS chunk `1,336.94 kB` (`> 500 kB` warning) |
| Playwright E2E Suite | Listed in tech context | **Not configured / Not installed in repo** | `node_modules/.bin/playwright` missing; no Playwright spec files or `playwright.config.*` exist (`package.json` omits `@playwright/test`) |
| Static Linter (`oxlint`) | `.oxlintrc.json` present | **Binary not installed** (`node_modules/.bin/oxlint` missing) | Config present without CLI runner installed |
| Grafana k6 Smoke (`GET /health`) | Not listed in Phase 4 summary | **30/30 requests succeeded (`0.00%` failed), `p95 = 11.93ms`** | Executed locally on `2 VUs x 15s` against isolated temp FastAPI server (`k6 v2.2.0`) |
| `X-Backup-Encryption-Key` HTTP Header | Previously accepted via HTTP header | **Blocked with `HTTP 400`** (`routes_storage.py:37-50`) | Previously insecure raw HTTP header transport has already been remediated locally |
| Desktop Utility / Portal Acceptance | Unverified | **Remains unverified (`portal_acceptance_verified = false`)** | No CI or live `incometax.gov.in` / `ITDe-Filing-2026` import proof exists |

### Key Structural Conclusion
The codebase is **locally green across automated unit/integration tests (91/91 Pytest, 31/31 Vitest)** and **structurally sound across core multi-tenancy, canonical versioning, and e-verification evidence tracking**, **but is NOT yet production-ready** due to unconfigured distributed infrastructure (ClamAV malware scanning, Redis rate limiting, PostgreSQL/Alembic migration discipline, KMS envelope unwrapping), legacy `case_manager` RAM fallbacks, incomplete ITR-2/ITR-3/ITR-4 sub-schedule population, mixed mock client state (`cli-003`/`cli-004`) in default-firm UI sync, and Git workspace hygiene gaps (`backend/data/` untracked outside `.gitignore`, 45 modified + 24 untracked paths awaiting systematic commits).

---

## 2. Current Repository & Git Status (Including Systematic GitHub Plan)

### 2.1 Git & Workspace Telemetry
- **Active Branch:** `main`
- **Latest Commit (`HEAD`):** `afd099b` — *feat: add 2-layer extraction cross-check, customer-specific checklists (incl. 44AD shopkeeper), regional i18n, and reconciliation/UI polish*
- **Recent History (`git log -5 --oneline`):**
  - `afd099b` feat: add 2-layer extraction cross-check...
  - `a6e6c12` fix(e2e): sync new clients to backend DB, validate PAN, fix Rule 12 & filing parity
  - `ac849c9` feat(ux): add direct upload docs buttons, rule 12 auto-detect intake option, sample test docs, and updated README
  - `18a0580` fix(auth): enable demo auth on Render by default and derive host-bound signing secret if omitted
  - `17dc854` feat(part-1): complete deterministic ITR selection, filing preparation, minimal UI, and leadership demo auth
- **Staged Changes (`git diff --cached --stat`):** None (0 files staged).
- **Unstaged Modifications (`git diff --stat`):** **45 modified files** (`+6,172 insertions / -1,121 deletions`) across `backend/` and `src/`.
- **Untracked Paths (`git status --short -uall`):**
  - **New Backend Modules:** `backend/app/api/{routes_firm.py,routes_portal.py,routes_storage.py,routes_workbench.py}`, `backend/app/db/migrations.py`, `backend/app/models/canonical_models.py`, `backend/app/registry/{__init__.py,itr_schedule_registry.py,official_schema_registry.py,statutory_versions.py}`, `backend/app/services/{canonical_service.py,filing_lifecycle.py,official_schema_validator.py,storage_service.py,tenant_resolver.py}`.
  - **12 Official CBDT Draft-04 JSON Schemas:** `backend/app/schemas/official_cbdt/{ay_2024_25,ay_2025_26,ay_2026_27}/ITR-{1..4}_*.json`.
  - **New Backend Tests:** `backend/tests/{test_part_a_security_audit.py,test_phase1_identity_rbac_portal.py,test_phase2_canonical_workbench.py,test_phase3_schema_validation_governance.py,test_phase4_final_hardening.py,test_phase4_operational_e2e_and_recovery.py}`.
  - **New Frontend Portal, Workbench & Tests:** `src/components/modules/portal/{AcceptInvitePage.jsx,ClientPortalDashboard.jsx,ClientPortalLayout.jsx}`, `src/components/modules/tax-reconciliation/ITRWorkbenchPanel.jsx`, and 4 Vitest integration test suites (`Phase1PortalAndRbac`, `Phase2WorkbenchAndPortal`, `Phase3GovernanceAndLifecycle`, `Phase4ClientJourneyAndOps`).
  - **Runtime Polluting Artifacts Untracked (Gap):**
    - `backend/data/acknowledgements/firm-a6d612b38b/...` & `firm-c78f220545/...` (leftover PDFs created when `backend/data/` was not ignored).
    - Local `.gitignore`-excluded SQLite databases & pre-migration backups present in two directories: `ca_bharat.db` (`933,888 B`) + 2 `.bak` files in repo root, and `backend/ca_bharat.db` (`4,739,072 B`) + 10 `.bak` files in `backend/`.
- **Sensitive Tracked File Check (`git ls-files`):** Zero `.env`, private key, certificate, database, or taxpayer upload files are currently tracked by Git (`backend/.env.example` and `backend/app/storage/uploads/.gitkeep` only).
- **`.gitignore` Gaps (`.gitignore:40-46`):** `.gitignore` ignores `*.db`, `*.sqlite*`, `*.bak`, and `backend/app/storage/uploads/*`, **but does NOT ignore `backend/data/` or `backend/ca_bharat.db*` explicitly at folder level**, risking accidental commit of local vault/acknowledgement PDFs under `backend/data/`.

### 2.2 Recommended Systematic GitHub Commit & Push Plan (For Post-Review Execution — NOT Executed Now)
To commit and push local work cleanly without bundling runtime clutter or mixing concerns:
1. **Step 1 — Ignore & Clean Runtime Artifacts First:** Add `backend/data/` (`!backend/data/.gitkeep` if needed) to `.gitignore`; delete stale test PDFs in `backend/data/acknowledgements/` and consolidate/remove obsolete `.pre_migration_*.bak` files outside Git.
2. **Step 2 — Atomic Commit Grouping:**
   - **Commit 1 (`chore(git,config): ...`)**: `.gitignore`, `backend/.env.example`, `backend/requirements.txt`, `backend/app/db/session.py`, `backend/app/db/models.py`, `backend/app/db/migrations.py`, `backend/app/db/repository.py`, `backend/app/db/seed.py`.
   - **Commit 2 (`feat(auth,tenancy): ...`)**: `auth_context.py`, `routes_auth.py`, `routes_firm.py`, `routes_portal.py`, `tenant_resolver.py`, `routes_clients.py`, `routes_audit.py`, `routes_documents.py`, `routes_extract.py`, `main.py`, plus `test_part_a_security_audit.py` and `test_phase1_identity_rbac_portal.py`.
   - **Commit 3 (`feat(canonical,workbench): ...`)**: `canonical_models.py`, `statutory_versions.py`, `itr_schedule_registry.py`, `canonical_service.py`, `routes_workbench.py`, `tax_calculator.py`, `itr_selector.py`, `reconciliation_engine.py`, `routes_calculate.py`, `routes_itr.py`, `routes_reconcile.py`, plus `test_phase2_canonical_workbench.py`.
   - **Commit 4 (`feat(filing,schemas,lifecycle): ...`)**: `backend/app/schemas/official_cbdt/**`, `official_schema_registry.py`, `official_schema_validator.py`, `filing_preparation.py`, `filing_lifecycle.py`, `cbdt_json_generator.py`, `excel_generator.py`, `routes_filing.py`, `routes_export.py`, `storage_service.py`, `routes_storage.py`, plus Phase 3/4 backend tests.
   - **Commit 5 (`feat(frontend): ...`)**: `src/App.jsx`, `src/context/AppContext.jsx`, `src/services/apiClient.js`, portal/workbench/layout/workflow modules, `i18n`, `documentMapper.js`, and frontend Vitest suites.
   - **Commit 6 (`docs(audit): ...`)**: `PHASE_5A_BASELINE_AUDIT.md`.
3. **Step 3 — Pre-Push Verification Gate:** Re-run Pytest, Vitest, Vite build, and secret scan (`git diff --cached`) before pushing `main`.

---

## 3. Actual System Architecture

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ Frontend SPA (React 19.2, Vite 8.1, Tailwind CSS v4.2, React Router v6)    │
│  ├── Public Marketing / Workflow Showcase (/, /workflow, /landing)         │
│  ├── Client Self-Service Portal (/invite/:token, /portal, /portal/cases/*) │
│  └── CA Workspace (/dashboard, /firm-clients, /document-intelligence,      │
│                    /tax-reconciliation, /itr-workbench, /insights-delivery,│
│                    /settings, /help)                                       │
│      └── State: AppContext.jsx (localStorage preview fallback + apiClient) │
└──────────────────────────────────────┬─────────────────────────────────────┘
                                       │ HTTPS / Bearer HMAC-SHA256 JSON
┌──────────────────────────────────────▼─────────────────────────────────────┐
│ FastAPI Backend (Python 3.13, SQLAlchemy 2.x, Pydantic v2)                 │
│  ├── Security Middleware: Explicit CORS allow-list, X-Content-Type-Options, │
│  │                        X-Frame-Options, Referrer-Policy, Permissions     │
│  ├── 14 APIRouter Modules (auth, firm, portal, workbench, clients,         │
│  │   extract, documents, reconcile, calculate, itr, filing, export,        │
│  │   audit, storage)                                                       │
│  ├── Core Engines (Zero-LLM Deterministic):                                │
│  │   ├── Parsers: form16_parser, form26as_parser, ais_tis_parser,          │
│  │   │            hybrid_extractor (PyMuPDF + pdfplumber + optional Gemini)│
│  │   ├── Engine: reconciliation_engine, tax_calculator, itr_selector       │
│  │   ├── Governance & Filing: canonical_service -> official_schema_validator│
│  │   │     -> filing_preparation -> filing_lifecycle -> excel_generator    │
│  │   └── Vault & Recovery: PrivateStorageService + BackupRecoveryService   │
│  └── Persistence: SQLite (dev/pytest) / PostgreSQL target +                │
│                   Private Vault FS (STORAGE_ROOT, optional Fernet AES-128)  │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Module-by-Module Implementation Status (21 Subsystems)

| # | Subsystem | Primary Files (Paths) | Backend Endpoints | DB Models | Frontend Modules | Data Mode (Real vs Mock) | Key Tests & Observed Gaps |
|---|---|---|---|---|---|---|---|
| 1 | Authentication & Session Management | `auth_context.py`, `routes_auth.py` | `/api/auth/{login,session,register-firm,me,logout}` | `DBUser`, `DBFirm`, `DBRevokedToken` | `BackendAuthModal.jsx`, `Topbar.jsx` | Real DB auth + signed out demo modal | `test_part_a_security_audit.py`, `test_extraction_integration.py`. **Gap:** In-memory rate limits; local/Render demo password directory (`_get_prototype_directory`). |
| 2 | Firm-Level Tenant Isolation | `auth_context.py:368-429`, `tenant_resolver.py`, `routes_firm.py` | `/api/firm`, `/api/clients`, `/api/firm/*` | `DBFirm` + `firm_id` FK across tables | `FirmClientsModule.jsx`, `AppContext.jsx` | Real DB (`firm_id` filtered) | `test_phase1_identity_rbac_portal.py`. **Gap:** `routes_reconcile.py:576` omits `firm_id` on `add_audit_log`. |
| 3 | Partner, Staff & Client Authorization | `auth_context.py:356-429`, `routes_firm.py` | `/api/firm/{users,cases,cases/{id}/assign}`, approve/return/reject | `DBUser`, `DBCaseAssignment` | `FirmClientsModule.jsx`, `ITRWorkbenchPanel.jsx` | Real DB server-side scope hydration | `test_phase1_identity_rbac_portal.py`, `Phase1PortalAndRbac.test.jsx`. Strict Partner-only gates on approvals, staff ops, backups. |
| 4 | Client Invitation & Onboarding | `routes_firm.py:414-490`, `routes_auth.py:365-468`, `routes_clients.py` | `POST /api/firm/clients/{id}/invite`, `/api/auth/invitations/*` | `DBClientInvitation`, `DBClientProfile`, `DBTaxCase`, `DBDPDPConsent` | `AcceptInvitePage.jsx`, `FirmClientsModule.jsx` | Real DB; tokenized invite links (`token_hash` SHA-256) | `test_part_a_security_audit.py`, `OnboardingAndUploadFlow.test.jsx`. Prior pending invites superseded; atomic single-use update. |
| 5 | Tax Discovery & Intake | `routes_clients.py:190-262`, `routes_portal.py:626-759` | `/api/clients/{pan}/intake`, `/api/portal/cases/{id}/questionnaire` | `DBClientProfile.discovery_json`, `DBCanonicalFieldEntry` | `ClientTaxDiscoveryWorkspace.jsx`, `ClientPortalDashboard.jsx` | Real DB when signed in; local state in preview | `test_step1_personas.py`, `Phase4ClientJourneyAndOps.test.jsx`. Adaptive checklists + Sec 44AD/44ADA/44AE questions. |
| 6 | Document Upload & Private Storage | `routes_documents.py:668-1179`, `storage_service.py` | `/api/documents/{upload,client/{id},{id}/download,{id}}`, `/api/portal/cases/{id}/documents` | `DBUploadedDocument` | `DocumentIntelligenceModule.jsx`, `ClientPortalDashboard.jsx` | Real FS/Vault + DB; sample docs offline fallback | `test_document_collection.py`, `test_phase4_operational_e2e_and_recovery.py`. **Gap:** `routes_extract.py` lacks 25MB limit; no ClamAV AV integration. |
| 7 | Extraction & Verification | `form16_parser.py`, `form26as_parser.py`, `ais_tis_parser.py`, `hybrid_extractor.py`, `routes_documents.py`, `routes_extract.py` | `/api/documents/{id}/extract`, `/api/documents/extract-all`, `/api/documents/{id}/fields/{key}`, `/api/extract/*` | `DBUploadedDocument` (`extracted_data_json`, `corrected_fields_json`) | `DocumentIntelligenceModule.jsx`, `ExtractedDataReviewPanel.jsx`, `FieldCorrectionModal.jsx` | Deterministic PyMuPDF/pdfplumber + optional Gemini/Groq Layer 1 verified by Layer 2 | `test_parsers.py`, `test_hybrid_and_shopkeeper.py`, `test_extraction_integration.py`, `DocumentExtractionWorkflow.test.jsx`. |
| 8 | Canonical Tax Data | `canonical_service.py`, `canonical_models.py`, `routes_workbench.py` | `/api/workbench/{client/{id},cases/{id}}` | `DBCanonicalTaxCase`, `DBCanonicalFieldEntry` | `ITRWorkbenchPanel.jsx` | Real DB (populated from docs, recon, client profile/questionnaire) | `test_phase2_canonical_workbench.py`, `Phase2WorkbenchAndPortal.test.jsx`. Concurrency race fixed via nested savepoint (`canonical_service.py:211-235`). |
| 9 | Financial Reconciliation (3-Way) | `reconciliation_engine.py`, `routes_reconcile.py` | `/api/reconcile/client/{id}/*`, legacy `/api/reconcile/{run,{pan},resolve-item}` | `DBReconciliationItem` | `TaxReconciliationModule.jsx`, `DiscrepancyResolutionModal.jsx` | Real DB + deterministic matrix; plain-English variance guidance (`build_row_plain_guidance`) | `test_reconciliation.py`, `test_stage4_reconciliation_integration.py`, `TaxReconciliationWorkflow.test.jsx`. **Gap:** Legacy `/{pan}` hardcodes AY `2025-26`. |
| 10 | ITR Eligibility & Selection | `itr_selector.py`, `routes_itr.py` | `/api/itr/client/{id}`, `/evaluate`, `/confirm` | `DBTaxComputation.itr_selection_json` | `TaxReconciliationModule.jsx` | Real backend Rule 12 + AY 2026-27 matrix | `test_itr_selection_and_filing.py`, `test_phase4_final_hardening.py` (Scenarios 3 & 4). Enforces 44AE, 44AD/ADA 5% cash ceiling, 112A `<= 1.25L`, 2 HPs (AY 26-27) vs 1 HP. |
| 11 | Tax Calculation | `tax_calculator.py`, `statutory_versions.py`, `routes_calculate.py` | `/api/calculate/client/{id}/*`, legacy `/api/calculate/*` | `DBTaxComputation` | `TaxReconciliationModule.jsx`, `src/utils/taxCalculator.js` (preview fallback) | Backend DB-driven calculation when signed in; `utils/taxCalculator.js` in signed-out preview | `test_tax_calculator.py`, `test_stage4_reconciliation_integration.py`. **Gap:** Tax Year `2026-27` intentionally fails closed (`2025_TY2026_27`); 87A rebate vs special-rate CG needs CA review. |
| 12 | ITR Schedule Generation | `itr_schedule_registry.py`, `canonical_service.py`, `official_schema_validator.py` | `/api/workbench/registry/schedules`, `/api/workbench/cases/{id}` | `DBCanonicalFieldEntry`, `DBCanonicalTaxCase` | `ITRWorkbenchPanel.jsx` | Real DB canonical schedule view | `test_phase2_canonical_workbench.py`. **Gap:** Registry models field definitions, but ITR-2/ITR-3 official JSON builder leaves multiple schedules minimal/zero-filled. |
| 13 | CA Corrections & Audit Trail | `canonical_service.py`, `routes_workbench.py`, `routes_audit.py` | `PATCH /api/workbench/cases/{id}/fields`, `GET /api/audit/{logs,export/{case_id}}` | `DBCanonicalFieldAudit`, `DBAuditLog` | `ITRWorkbenchPanel.jsx`, `FieldCorrectionModal.jsx` | Real immutable audit tables | `test_phase2_canonical_workbench.py`, `test_phase4_operational_e2e_and_recovery.py`. Original value preserved; mandatory CA reason checked. |
| 14 | Snapshot Versioning | `canonical_service.py:850-915` | Triggered on field edit / recalc / clarification accept | `DBCanonicalTaxCase` (`snapshot_version`, `snapshot_hash`) | `ITRWorkbenchPanel.jsx` | SHA-256 hash over normalized inputs + tax outputs | `test_phase2_canonical_workbench.py`, `test_phase3_schema_validation_governance.py`. Locked against mutation once submitted/verified (`canonical_service.py:240-252`). |
| 15 | CA Partner Approval | `filing_lifecycle.py:920-1142`, `routes_workbench.py:401-501` | `/api/workbench/cases/{id}/{submit-for-review,approve,return,reject}` | `DBFilingApproval`, `DBTaxComputation` | `ITRWorkbenchPanel.jsx` | `CA_PARTNER`-only enforcement with mandatory remarks (`>=5` chars) | `test_phase3_schema_validation_governance.py`, `Phase3GovernanceAndLifecycle.test.jsx`. |
| 16 | Approval Invalidation | `filing_lifecycle.py:327-415`, `canonical_service.py:890-912` | Automatic hook on edit / form switch / recalc drift | `DBFilingApproval.invalidated_at`, `invalidation_reason` | `ITRWorkbenchPanel.jsx` | Active approvals auto-invalidated back to `DRAFT` (skipped if submitted/verified) | `test_phase3_schema_validation_governance.py` (`test_7_and_8...`). Fixed to use deterministic `CreationInfo` checksum basis. |
| 17 | Official JSON Validation | `official_schema_registry.py`, `official_schema_validator.py`, `filing_preparation.py` | `POST /api/workbench/cases/{id}/validate-package`, `POST /api/filing/cases/{id}/validate`, `GET /api/filing/schemas` | `DBCanonicalTaxCase.last_validation_report_json` | `ITRWorkbenchPanel.jsx` (`validation-scope-disclosure`) | Live Draft-04 validation against pinned `.json` files + local Category-A rules | `test_phase3_schema_validation_governance.py`, `test_phase4_final_hardening.py`. Separates schema, Category-A, vendor SW ID, & `portal_acceptance_verified=false`. |
| 18 | JSON & Excel Export | `excel_generator.py`, `cbdt_json_generator.py`, `official_schema_validator.py`, `routes_export.py`, `routes_filing.py` | `/api/export/{workpaper/{pan},cbdt-json/{pan}}`, `/api/filing/cases/{id}/export-offline-json`, `/api/filing/client/{id}/download-json` | `DBCanonicalTaxCase` | `ITRWorkbenchPanel.jsx`, `TaxReconciliationModule.jsx` | Consumes canonical snapshot bundle in `routes_export.py` | `test_excel_generator.py`, `test_phase3_schema_validation_governance.py`. **Gap:** `/api/filing/client/{id}/download-json` serves legacy prototype JSON instead of `official_cbdt_json`. |
| 19 | External Submission Tracking | `filing_lifecycle.py:1264-1391`, `routes_filing.py:355-382` | `POST /api/filing/cases/{id}/record-submission` | `DBFilingAcknowledgement`, `DBFilingLifecycleEvent` | `ITRWorkbenchPanel.jsx`, `ClientPortalDashboard.jsx` | Real DB; requires 15-digit numeric Ack No, ISO date, duplicate PAN+AY & case block (`409`) | `test_phase3_schema_validation_governance.py`, `test_phase4_final_hardening.py`. Export stops strictly at `EXPORTED_FOR_OFFLINE_UTILITY`. |
| 20 | Acknowledgement & e-Verification | `filing_lifecycle.py:143-273, 1392-1870`, `routes_filing.py:383-470` | `upload-acknowledgement`, `acknowledgement/download`, `record-verification` | `DBFilingAcknowledgement` (`pdf_cross_check_json`, `evidence_*`, `condonation_*`) | `ITRWorkbenchPanel.jsx`, `ClientPortalDashboard.jsx` | Real DB + `pymupdf` PDF text cross-check (PAN, Ack No, AY, Date) + 30-day deadline gate | `test_phase4_final_hardening.py` (Day 29/30/31 & PDF `422` tests). **Gap:** Legacy `_ACK_STORAGE_DIR` constant unused; 2 old PDFs left in `backend/data/acknowledgements/`. |
| 21 | Backup, Restore & Data Retention | `storage_service.py`, `routes_storage.py` | `/api/storage/{health,verify-integrity,backup,backup/verify,retention/policy,retention/cases/{id}}` | `DBFirm.retention_policy_json`, `legal_hold`, `retention_until` | `FirmClientsModule.jsx` (`storage-backup-card`) | Real ZIP/Fernet V2 export/verify + configurable category+AY retention | `test_phase4_operational_e2e_and_recovery.py`, `test_phase4_final_hardening.py`. Rejects raw key HTTP headers (`400`); server-side KMS unwrapper hook ready, unimplemented in cloud. |

---

## 5. Backend Endpoint Inventory (Observed Across `main.py` & 14 Routers)

- **Root (`main.py`):** `GET /`, `GET /health`
- **Auth (`routes_auth.py`, `/api/auth`):** `POST /session`, `POST /login`, `POST /register-firm`, `GET /invitations/{token}`, `POST /invitations/accept`, `GET /me`, `POST /logout`
- **Firm Ops (`routes_firm.py`, `/api/firm`):** `GET ""`, `GET /users`, `POST /users`, `PATCH /users/{user_id}`, `GET /cases`, `POST /cases`, `POST /cases/{case_id}/assign`, `POST /clients/{client_id}/invite`, `GET /operations/queue`
- **Client Portal (`routes_portal.py`, `/api/portal`):** `GET /me`, `GET /cases/{case_id}`, `PUT /cases/{case_id}/profile`, `PUT /cases/{case_id}/questionnaire`, `POST /cases/{case_id}/consent`, `PUT /cases/{case_id}/clarifications/{clarification_id}`, `PUT /cases/{case_id}/income-confirm`, `POST /cases/{case_id}/documents`, `GET /cases/{case_id}/documents/{doc_id}/download`
- **ITR Workbench (`routes_workbench.py`, `/api/workbench`):** `GET /registry/versions`, `GET /registry/schedules`, `GET /client/{client_id}`, `GET /cases/{case_id}`, `PATCH /cases/{case_id}/fields`, `POST /cases/{case_id}/recalculate`, `POST /cases/{case_id}/clarifications`, `POST /cases/{case_id}/clarifications/{clarification_id}/accept`, `POST /cases/{case_id}/validate-package`, `POST /cases/{case_id}/submit-for-review`, `POST /cases/{case_id}/approve`, `POST /cases/{case_id}/return`, `POST /cases/{case_id}/reject`
- **Clients (`routes_clients.py`, `/api/clients`):** `GET ""`, `GET /{pan}`, `POST ""`, `GET /{pan}/intake`, `PUT /{pan}/intake`
- **Documents (`routes_documents.py`, `/api/documents`):** `GET /client/{client_id}`, `POST /extract-all`, `POST /{doc_id}/extract`, `PATCH /{doc_id}/fields/{field_key}`, `PATCH /{doc_id}/fields/{field_key}/verify`, `POST /upload`, `PATCH /{doc_id}/status`, `POST /request-missing`, `GET /{doc_id}/download`, `DELETE /{doc_id}`, `GET /{pan}`
- **Legacy Extract (`routes_extract.py`, `/api/extract`):** `POST /form16`, `POST /form26as`, `POST /ais-tis`
- **Reconcile (`routes_reconcile.py`, `/api/reconcile`):** `POST /client/{client_id}/run`, `GET /client/{client_id}`, `PATCH /client/{client_id}/rows/{row_id}`, `POST /client/{client_id}/rows/{row_id}/clarify`, `POST /run`, `GET /{pan}`, `POST /resolve-item`
- **Calculate (`routes_calculate.py`, `/api/calculate`):** `POST /client/{client_id}/tax`, `GET /client/{client_id}`, `POST /client/{client_id}/sign-off`, `POST /client/{client_id}/return-for-correction`, `POST /client/{client_id}/reject`, `POST /tax`, `GET /{pan}`, `POST /ca-sign-off`
- **ITR Selection (`routes_itr.py`, `/api/itr`):** `GET /client/{client_id}`, `POST /client/{client_id}/evaluate`, `POST /client/{client_id}/confirm`
- **Filing & Lifecycle (`routes_filing.py`, `/api/filing`):** `GET /schemas`, `GET /client/{client_id}/package`, `POST /client/{client_id}/validate`, `GET /client/{client_id}/download-json`, `GET /cases/{case_id}/lifecycle`, `POST /cases/{case_id}/validate`, `POST /cases/{case_id}/ready-for-filing`, `POST /cases/{case_id}/export-offline-json`, `POST /cases/{case_id}/record-submission`, `POST /cases/{case_id}/upload-acknowledgement`, `GET /cases/{case_id}/acknowledgement/download`, `POST /cases/{case_id}/record-verification`
- **Exports (`routes_export.py`, `/api/export`):** `GET /workpaper/{pan}`, `GET /cbdt-json/{pan}`
- **Audit (`routes_audit.py`, `/api/audit`):** `GET /logs`, `GET /export/{case_id}`
- **Storage & Backup (`routes_storage.py`, `/api/storage`):** `GET /health`, `GET /verify-integrity`, `POST /backup`, `POST /backup/verify`, `GET /retention/policy`, `PUT /retention/policy`, `PATCH /retention/cases/{case_id}`

---

## 6. Frontend Module Inventory

- **Routing Shell (`src/App.jsx`):** `/` (`/workflow`, `/landing`) -> `WorkflowMainPage.jsx`; `/invite/:token` -> `AcceptInvitePage.jsx`; `/portal` (`/portal/cases/:caseId`) -> `ClientPortalLayout.jsx` + `ClientPortalDashboard.jsx`; CA Workspace (`AppLayout.jsx` + `Sidebar.jsx` + `Topbar.jsx`) -> `MainDashboard.jsx` (`/dashboard`), `FirmClientsModule.jsx` (`/firm-clients`), `DocumentIntelligenceModule.jsx` (`/document-intelligence`), `TaxReconciliationModule.jsx` (`/tax-reconciliation`, `/itr-workbench`), `InsightsDeliveryModule.jsx` (`/insights-delivery`), `SettingsModule.jsx` (`/settings`), `HelpModule.jsx` (`/help`).
- **Core Services & State:**
  - `src/context/AppContext.jsx` (2,121 lines): central workspace state, `localStorage` fallback (`src/utils/storage.js`), backend sync (`syncBackendWorkspace`, `ensureClientSynced`), notification/audit helpers.
  - `src/services/apiClient.js` (1,192 lines): HTTP fetch client managing Bearer JWT-like HMAC token in `localStorage`/`sessionStorage`, binary blob downloads, form uploads.
  - `src/utils/`: `documentMapper.js`, `taxCalculator.js`, `insightsHelper.js`, `workflowHelper.js`, `formatters.js`.
  - `src/data/`: `intakeSchema.js`, `statutoryTaxpayerTypes.js`, `mock{AuditLogs,Clients,Consents,Documents,Notifications,TaxCases,Team}.js`, `workflow*Data.js`.
  - **Showcase / Landing / Demo (`src/components/workflow/`, `landing/`):** Marketing landing & interactive walkthrough components.
- **Vitest Test Suites (10 files):** `apiClient.test.js`, `Phase1PortalAndRbac.test.jsx`, `Phase4ClientJourneyAndOps.test.jsx`, `OnboardingAndUploadFlow.test.jsx`, `AdaptiveChecklistAndLanguage.test.jsx`, `DocumentExtractionWorkflow.test.jsx`, `ITRSelectionAndFilingWorkflow.test.jsx`, `TaxReconciliationWorkflow.test.jsx`, `Phase2WorkbenchAndPortal.test.jsx`, `Phase3GovernanceAndLifecycle.test.jsx`.

---

## 7. Database Model Inventory (`backend/app/db/models.py` & `migrations.py`)

### 19 SQLAlchemy Models Observed (`models.py:25-554`)
1. `DBFirm` (`firms`) — multi-tenant root, `retention_policy_json`
2. `DBUser` (`users`) — bcrypt hashes (`rounds=12`), roles `CA_PARTNER` / `CA_STAFF` / `CLIENT`, `linked_client_id`, `is_active`
3. `DBRevokedToken` (`revoked_tokens`) — server-side `jti` blacklist on logout
4. `DBClientProfile` (`taxpayer_profiles`) — `UniqueConstraint("firm_id", "pan")`, entity/HUF/address/bank/discovery JSON
5. `DBTaxCase` (`tax_cases`) — `period_type`, `statutory_version_id`, `selected_itr_form`, `workflow_status`, `ca_review_status`
6. `DBCaseAssignment` (`case_assignments`) — `CA_STAFF` / `CA_PARTNER` case scoping
7. `DBClientInvitation` (`client_invitations`) — SHA-256 `token_hash`, expiry, single-use status
8. `DBUploadedDocument` (`uploaded_documents`) — SHA-256 hash, encrypted storage path, `legal_hold`, `retention_until`, extractions & field corrections
9. `DBReconciliationItem` (`reconciliation_items`) — 3-way Form 16 / 26AS / AIS variances & CA resolution
10. `DBTaxComputation` (`tax_computations`) — computed regime totals, `itr_selection_json`, CA sign-off metadata
11. `DBDPDPConsent` (`dpdp_consents`) — consent version & lifecycle status
12. `DBAuditLog` (`audit_logs`) — immutable practice/security audit events scoped by `firm_id`
13. `DBCanonicalTaxCase` (`canonical_tax_cases`) — `UniqueConstraint` / unique `case_id`, `snapshot_version`, `snapshot_hash`, `canonical_payload_json`, `filing_status`, `last_package_checksum`, approved snapshot tracking
14. `DBCanonicalFieldEntry` (`canonical_field_entries`) — original vs corrected vs effective JSON value, page/doc provenance, client confirmation & CA verification status
15. `DBCanonicalFieldAudit` (`canonical_field_audits`) — field-level edit provenance history
16. `DBClientClarification` (`client_clarifications`) — plain-English CA prompts & taxpayer portal responses
17. `DBFilingApproval` (`filing_approvals`) — Partner approve/return/reject bound to `snapshot_version` + `package_checksum` + `invalidated_at`
18. `DBFilingLifecycleEvent` (`filing_lifecycle_events`) — transition audit trail across lifecycle states
19. `DBFilingAcknowledgement` (`filing_acknowledgements`) — 15-digit Ack No, `verification_deadline_date`, `evidence_source`, `reviewed_by`, `evidence_checksum`, `pdf_cross_check_json`, `late_filing_consequences`, `condonation_decision*`, `legal_hold`

### Versioned Schema Migrations (`migrations.py:386-409`)
Custom idempotent DDL runner tracking applied steps in `schema_migrations` (`001_part1_baseline_schema` through `008_normalize_legacy_verified_lifecycle`). **Gap:** Not backed by Alembic transactional revisions or rollback scripts; creates pre-migration SQLite `.bak` copies inside CWD (`session.py`).

---

## 8. Canonical Tax-Data Consistency Findings

1. **Snapshot Alignment Across Exports (`routes_export.py`, `canonical_service.py`, `filing_preparation.py`):**
   - `routes_export.py:36-89` (`_load_validated_export_bundle`), `POST /api/workbench/cases/{id}/validate-package`, and `POST /api/filing/cases/{id}/export-offline-json` all read `DBCanonicalTaxCase` (`canonical_payload_json`, `snapshot_version`, `snapshot_hash`).
   - `filing_preparation.py:397-420` computes deterministic `package_checksum` (SHA-256) by excluding volatile timestamps (`Verification.CA_SignOff`, `VerificationDate`, `CreationInfo.JSONCreationDate`).
   - Approval invalidation (`filing_lifecycle.py:327-405` & `1144-1175`) blocks `ready-for-filing`, `export-offline-json`, and `record-submission` (`HTTP 409`) whenever `snapshot_version`, `snapshot_hash`, or `package_checksum` drifts from `DBFilingApproval`.
2. **Resolved Concurrency & Legacy Status Bugs (Observed in Recent Fixes):**
   - Concurrent initialization between `/api/workbench/client/{id}` and `/api/filing/client/{id}/package` is now guarded by nested SQLAlchemy savepoint + `IntegrityError` recovery (`canonical_service.py:211-235`).
   - Post-submission/verified cases are guarded from read-time recompute invalidation (`canonical_service.py:240-252` & `filing_lifecycle.py:339`).
3. **Remaining Canonical Consistency Gaps (Verified Evidence):**
   - **[P1] Default-Firm Mock Clients Merged Into Signed-In State (`AppContext.jsx:1326-1339`):** When `firm_id === 'firm-sharma-01'`, `syncBackendWorkspace` calls `mergeBackendClientsAndCases` keeping local `INITIAL_CLIENTS` (`cli-003` Harish HUF, `cli-004` Kavita Rao). Selecting them in signed-in Workbench triggers `HTTP 404` on `/api/workbench/client/cli-003` (observed live during browser verification).
   - **[P1] Legacy `Download JSON` Endpoint Mismatch (`routes_filing.py:232-260`):** `GET /api/filing/client/{client_id}/download-json` serializes `pkg.itr_json_payload` (non-official `PROTOTYPE_DEMO_ONLY` structure) instead of `pkg.official_cbdt_json` served by `/api/export/cbdt-json/{pan}` and `/api/filing/cases/{id}/export-offline-json`.
   - **[P1] Dual Calculator Path & Legacy PAN Route Hardcoding:** `routes_calculate.py:639` (`/api/calculate/{pan}`) and `routes_reconcile.py:508,526` (`/api/reconcile/{pan}`) hardcode `assessment_year="2025-26"` and `case_id=None`, bypassing multi-case AY resolution; `src/utils/taxCalculator.js` duplicates basic slab logic for signed-out preview mode.
   - **[P2] Pervasive `case_manager` RAM Dependency:** `case_manager` singleton is still referenced across 11 backend files for default-firm fallbacks and dual event logging.

---

## 9. Official ITR Generator & Validation Findings

### 9.1 Verified Schema Registry (`backend/app/registry/official_schema_registry.py`)
All 12 official CBDT Draft-04 `.json` schemas across **AY 2024-25**, **AY 2025-26**, and **AY 2026-27** for **ITR-1 through ITR-4** exist on disk and pass live SHA-256 digest verification (tested cleanly by `test_1_official_cbdt_schema_registry_and_unverified_itr5_honesty` & AY 2026-27 tests):
- **AY 2024-25:** `ITR-1_2024_Main_V1.4`, `ITR-2_2024_Main_V1.5`, `ITR-3_2024_Main_V1.4`, `ITR-4_2024_Main_V1.4`
- **AY 2025-26:** `ITR-1_2025_Main_V1.2`, `ITR-2_2025_Main_V1.2`, `ITR-3_2025_Main_V1.3`, `ITR-4_2025_Main_V1.3_0`
- **AY 2026-27:** `ITR-1_2026_Main_V1.1` (`148,921 B`), `ITR-2_2026_Main_V1.2` (`390,622 B`), `ITR-3_2026_Main_V1.1` (`1,060,874 B`), `ITR-4_2026_Main_V1.1` (`252,342 B`).
- **ITR-5, ITR-6, ITR-7:** Explicitly cataloged as published on `incometax.gov.in` (`ITR-5_2026_Main_V1.1`, `ITR-6_2026_Main_V1.0`, `ITR-7_2026_Main_V0.1`) while blocked (`supported_for_validation=False`, `UNSUPPORTED_ITR_FORM`) in CA Bharat AI until integrated & tested.
- **Tax-Law Versioning (`statutory_versions.py:117-233`):** Properly separates `1961_AY2026_27` (`Income-tax Act, 1961` + Finance Act 2025) from `2025_TY2026_27` (`Income-tax Act, 2025`, effective `2026-04-01`), failing closed (`UnsupportedStatutoryPeriodError`) on `Tax Year 2026-27`.

### 9.2 Validation Scope & Schedule Coverage Gaps
1. **Separated Honest Compliance Flags (`official_schema_validator.py`, `routes_export.py:224-228`):**
   - `schema_compliance_passed`: Local Draft-04 validation against JSON Schema.
   - `category_a_validation_passed`: Local deterministic parity/statutory engine checks (NOT CBDT offline utility Java runtime execution).
   - `software_id_registered` / `strict_portal_creation_info_passed`: Checks vendor `CBDT_REGISTERED_SOFTWARE_ID` (`^SW\d{8}$`, forbidding `SW10000001`/`SW00000000`); default builds emit `"UNREGISTERED_CA_BHARAT_LOCAL"` + warning `PORTAL_SOFTWARE_ID_UNREGISTERED`.
   - `portal_acceptance_verified`: Hardcoded `False` (`X-CBDT-Portal-Acceptance-Tested: false`). Direct desktop utility import (`ITDe-Filing-2026`) remains untested.
2. **Schedule Mapping Findings (Supported vs Partial):**
   - **ITR-1 (Strongest):** Maps `PersonalInfo`, `FilingStatus`, `ITR1_IncomeDeductions`, `ITR1_TaxComputation`, `TaxPaid`, `Refund`, `Verification`, conditional `TDSonSalaries` (when valid TAN exists), and conditional `LTCG112A` (`<= 1.25L` with `GrossTotIncomeIncLTCG112A` split for AY >= 2025-26).
   - **ITR-4:** Populates `ScheduleBP` (`44AD`, `44ADA`, `44AE` + `GoodsDtlsUs44AE`), validates `<= 10` carriages & 6%/8% floor & 5% cash ceiling. **Gap (`official_schema_validator.py:1078-1094`):** `FinanclPartclrOfBusiness` hardcodes `0` for `PartnerMemberOwnCapital`, `SecuredLoans`, `Inventories`, `SundryDebtors`, `BalWithBanks`, `CashInHand`, `TotalAssets` rather than binding canonical financial-particular fields.
   - **[P1] ITR-2 Incomplete Detailed Sub-Schedules (`official_schema_validator.py:1133-1228`):** Builds `PartA_GEN1`, `ScheduleCYLA` (`{}` zero-filled), `ScheduleBFLA` (`{}` zero-filled), `PartB-TI`, `PartB_TTI`, and `Verification`, **without generating `ScheduleS`, `ScheduleHP`, `ScheduleCG`, `ScheduleOS`, `ScheduleVIA`, `ScheduleTDS1`/`TDS2`, `ScheduleAL`, or `ScheduleFA`** — likely triggering portal Category-A schedule-sum vs `PartB-TI` rejection whenever salaried/HP/CG taxpayers upload ITR-2.
   - **[P1] ITR-3 Minimal Structural Build (`official_schema_validator.py:1229-1350`):** Zero-fills `PartA_GEN2` & `PARTA_BS`, populates only `NoBooksOfAccPL` inside `PARTA_PL`, `ITR3ScheduleBP`, `PartB-TI`, and `PartB_TTI` (missing `ScheduleS`/`HP`/`CG`/`OS`/`TDS`/Balance Sheet/Audit details), and line 1245 maps `"IncFrmBusOrProf"` for AY >= 2026-27 (needs verification against `ITR-3_2026_Main_V1.1.json` official `FilingStatus` schema).
   - **[P1] Section 87A Rebate & Special-Rate Income (`tax_calculator.py:80-89`):** `TaxCalculator.compute_new_regime` computes 87A rebate on overall `basic_tax` when `taxable_income <= threshold` (₹12L AY 2026-27 / ₹7L AY 2025-26) without separating special-rate capital gains (`STCG u/s 111A`, `LTCG u/s 112A`) which statutory law excludes from Section 87A rebate — **must be flagged for independent tax-CA review before real capital-gains filing**.

---

## 10. Filing Lifecycle Findings (`filing_lifecycle.py`)

- **State Machine Coverage (`lines 42-139`):** 16 explicit states: `DRAFT`, `VALIDATION_PENDING`, `VALIDATION_FAILED`, `READY_FOR_CA_REVIEW`, `CA_APPROVED`, `READY_FOR_FILING`, `EXPORTED_FOR_OFFLINE_UTILITY`, `EXTERNALLY_SUBMITTED`, `AWAITING_VERIFICATION`, `VERIFICATION_OVERDUE`, `CONDONATION_PENDING`, `DEFECTIVE_RETURN`, `INVALID_UNVERIFIED`, `VERIFIED_ON_TIME`, `VERIFIED_LATE`, `REJECTED`.
- **Key Safeguards Verified:**
  - Export stops at `EXPORTED_FOR_OFFLINE_UTILITY` (`eri_submission_enabled: false`).
  - Ambiguous `"VERIFIED"` rejected (`HTTP 400`, line 1551).
  - Enforces 30-day statutory deadline (`VERIFICATION_DEADLINE_DAYS = 30`) across Day 29 / Day 30 / Day 31 boundaries (`test_regulatory_handoff_everification_day29_day30_day31_and_separate_condonation_decision`).
  - `VERIFIED_LATE` (`> 30` days) requires recorded `late_filing_consequences` OR separate approved Section 119(2)(b) condonation (`condonation_decision`, `condonation_decision_date`, `condonation_evidence_ref`).
  - `attach_acknowledgement_pdf` validates `%PDF-` header + `<= 10 MB`, deterministically cross-checks PAN, 15-digit Ack No, AY, and Submission Date via PyMuPDF (`HTTP 422` on mismatch; image-only scans flagged `SCAN_NO_EXTRACTABLE_TEXT_MANUAL_REVIEW_REQUIRED`), and marks `is_manual_ca_attestation = True` (never misrepresenting manual CA evidence as automatic `incometax.gov.in` portal verification).
- **Lifecycle Gaps Identified:**
  - **[P2] Stale `_ACK_STORAGE_DIR` Constant & Test PDF Pollution:** `filing_lifecycle.py:275` defines unused `_ACK_STORAGE_DIR = .../data/acknowledgements`, and 2 old test PDFs from prior Phase 3 runs remain untracked inside `backend/data/acknowledgements/`.
  - **[P2] Defective / Corrected Return Tracking (`DEFECTIVE_RETURN` u/s 139(9)):** Allows return to `DRAFT` after recording `defect_notice_ref` and deactivating superseded `DBFilingAcknowledgement`, **but lacks dedicated linkage fields (`original_ack_number`, `rectification_notice_ref`) tying a rectified submission back to the prior defective acknowledgement row**, and Revised (`139(5)`) vs Belated (`139(4)`) return statutory deadline rules are not explicitly enforced on `record_submission`.

---

## 11. Security Audit Findings

| Control Area | Verification Status | Evidence & Exact Finding |
|---|---|---|
| Password Hashing | **PASS** | `auth_context.py:35-50`: `bcrypt.gensalt(rounds=12)`, `1..72` UTF-8 byte boundary enforced, invalid hashes fail closed. |
| Session Tokens & Revocation | **PASS** | `auth_context.py:217-297`: HMAC-SHA256 signed token with `exp` and `jti`; constant-time `hmac.compare_digest`; logout persists `jti` to `revoked_tokens`. |
| Invitations (Expiry & Single-Use) | **PASS** | `routes_firm.py:414-490` & `routes_auth.py:365-468`: `token_urlsafe(24)`, SHA-256 `token_hash` stored, expiry enforced, atomic single-use `UPDATE ... WHERE status='PENDING'`. |
| Tenant, Partner, Staff & Client Isolation | **PASS** | `auth_context.py:368-429`: server-side DB hydration per request; cross-firm -> `403`; Partner-only approvals/admin/backups -> `403`; staff bounded to `DBCaseAssignment`; client portal bounded to `linked_client_id`. |
| **Backup HTTP Header Key Removal** | **PASS (Remediated)** | `routes_storage.py:37-50, 156-230`: `X-Backup-Encryption-Key`, `X-Encryption-Key`, `X-Document-Encryption-Key`, `X-Master-Key` are **actively rejected with `HTTP 400`**; keys resolve strictly server-side via `BACKUP_ENCRYPTION_KEY` or `BACKUP_KMS_KEY_ID` (`BackupKeyManager`, `storage_service.py:194-265`), independent from `DOCUMENT_ENCRYPTION_KEY` (`HTTP 500` on key reuse). |
| Firm-Scoped Backup Isolation | **PASS** | Shared multi-firm DB test (`test_regulatory_handoff_backup_isolation_across_two_firms_in_shared_db`) proved zero cross-firm DB rows or binaries in decrypted Firm A backup archive. |
| Temp-File Disposal Claims | **PASS (Honest)** | `storage_service.py:149-185`: Explicitly states zero-fill overwrite before unlink is best-effort only and does **not** guarantee physical erasure on SSDs/CoW/cloud block storage. |
| Production Fail-Closed Guards | **PASS (w/ Render Note)** | `auth_context.py:65-128`, `main.py:40-47`, `storage_service.py:238`: When `STRICT_PRODUCTION_SECURITY=true` (or `ENVIRONMENT=production` outside Render), `/api/auth/session` returns `403`, `/docs` & `/redoc` disabled, missing/`<32`-char `SESSION_SECRET_KEY` -> `503`, missing backup key -> `503`. **Warning (`render.yaml:19-20` & `auth_context.py:74-91,113-121`):** `render.yaml` explicitly sets `ENABLE_LEADERSHIP_DEMO_AUTH="true"` and when `RENDER=true` without `STRICT_PRODUCTION_SECURITY`, `auth_context.py` derives a predictable host-bound secret seed if `SESSION_SECRET_KEY` is omitted. |
| Malware / AV Scanning | **[P0] BLOCKER** | **Not Implemented.** `routes_documents.py` & `routes_extract.py` validate file extension and `%PDF-`/magic bytes, then pass bytes directly to `pymupdf`/`pdfplumber` without ClamAV/AV quarantine scanning (`backend/.env.example:26` notes unimplemented `CLAMAV_HOST`). |
| Distributed Rate Limiting | **[P0] BLOCKER** | `routes_auth.py:38-100` stores `_FAILED_ATTEMPTS` and `_ENDPOINT_BUCKETS` in **process-local memory dicts (`defaultdict(list)`)** — bypassed across multiple workers/restarts and vulnerable to spoofed `X-Forwarded-For` headers when untrusted proxies sit upstream (`_client_ip`, `routes_auth.py:48-56`). |
| Unbounded Upload on Legacy Extract Route | **[P1] GAP** | `routes_extract.py:38-139` streams `UploadFile` to disk without checking `MAX_FILE_SIZE_BYTES` (unlike `routes_documents.py:741` 25MB limit). |
| Missing `firm_id` on Legacy Recon Audit Log | **[P1] GAP** | `routes_reconcile.py:576` omits `firm_id=actor.firm_id` when logging `DISCREPANCY_RESOLVED` on `/api/reconcile/resolve-item`, falling back to `DBAuditLog` column default `firm-sharma-01`. |

---

## 12. Actual Automated Test & Build Results (Baseline Freeze)

Every command below ran directly on the frozen Phase 5A codebase with zero edits:

| Suite / Tool | Exact Command Executed | Discovered | Passed | Failed | Skipped | Warnings / Notes |
|---|---|---|---|---|---|---|
| **Backend Pytest Full Suite** | `$env:PYTHONPATH="backend"; python -m pytest backend/tests -v --tb=short` | 91 | **91** | 0 | 0 | `65.12s`; 1 deprecation warning (`fitz`); uses isolated `conftest.py` temp SQLite + storage |
| **Frontend Vitest Suite** | `npx vitest run` | 31 (10 files) | **31** | 0 | 0 | `13.80s`; React Router v7 future-flag stderr warnings only |
| **Frontend Vite Production Build** | `npm run build` | 565 modules | **PASS** | — | — | Built in `532ms` (`dist/assets/index-CIsiABmg.js`: `1,336.94 kB`; chunk > 500 kB warning) |
| **Grafana k6 Performance Smoke** | `C:\Program Files\k6\k6.exe run -e BASE_URL="http://127.0.0.1:8011" -e TARGET_ENDPOINT="/health" tests/performance/k6/smoke-test.js` | 2 VUs x 15s (30 reqs / 60 checks) | **60/60 checks (100%)** | **0.00%** | 0 | Executed against isolated temp FastAPI server; `avg=3.88ms`, **`p95=11.93ms`** (`< 500ms`), `1.99 req/s` |
| **Playwright Automated E2E** | Checked `node_modules/.bin/playwright`, `pip list` | **0** | N/A | N/A | N/A | **Blocker:** `@playwright/test` / `playwright` not installed; no Playwright spec files in workspace |
| **Static Linter (`oxlint`)** | Checked `node_modules/.bin/oxlint` | Config only | N/A | N/A | N/A | **Blocker:** `.oxlintrc.json` exists but `oxlint` binary not installed |

---

## 13. Production Readiness Blockers Checklist

| Infrastructure / Governance Requirement | Current Local State | Production Blocker Verdict |
|---|---|---|
| Managed PostgreSQL + Connection Pooling | Code supports `postgresql://` normalization (`session.py:11-16`), tested locally only on SQLite | **BLOCKED (P1):** Live PostgreSQL execution + Alembic migrations unverified in CI/staging |
| Schema Migration Governance | Ad-hoc `ALTER TABLE` runner (`migrations.py`) + CWD SQLite `.bak` snapshots | **BLOCKED (P1):** Needs Alembic versioned migrations & rollback tested on Postgres |
| Durable Private Storage (`STORAGE_ROOT`) | Confined Vault FS in `storage_service.py`; `render.yaml` lacks persistent disk mount | **BLOCKED (P0):** Ephemeral Render container restarts wipe local uploads/vault/SQLite |
| Production Secret Management & KMS | `BackupKeyManager.register_kms_unwrapper` interface defined; no AWS/GCP KMS adapter wired | **BLOCKED (P0):** Provision KMS unwrapper + independent `SESSION_SECRET_KEY`, `DOCUMENT_ENCRYPTION_KEY`, `BACKUP_ENCRYPTION_KEY` |
| Malware Scanning & Upload Quarantine | Absent | **BLOCKED (P0):** Integrate ClamAV (`CLAMAV_HOST`/`CLAMAV_PORT`) prior to PyMuPDF/pdfplumber execution |
| Distributed Rate Limiting & Trusted Proxy IP | In-memory Python dicts (`routes_auth.py`), trusting raw `X-Forwarded-For` | **BLOCKED (P0):** Requires Redis / Edge WAF + trusted-proxy IP extraction |
| Error Monitoring & Observability | `uvicorn` stdout logs only; middleware returns raw 500 tracebacks if uncaught | **BLOCKED (P1):** Add structured JSON logging, exception capture (e.g., Sentry w/ PII scrubbing), and CORS-safe 500 JSON handler |
| Automated Offsite Backups & DR Drills | Manual on-demand ZIP export (`POST /api/storage/backup`) & Python restore utility | **BLOCKED (P1):** Automate scheduled encrypted backups to object storage (S3/R2) + quarterly restore drills |
| Strict Production Auth on Deploy | `render.yaml:19-20` enables `ENABLE_LEADERSHIP_DEMO_AUTH="true"` | **BLOCKED (P0):** Set `STRICT_PRODUCTION_SECURITY=true`, `ENABLE_LEADERSHIP_DEMO_AUTH=false`, explicit `ALLOWED_CORS_ORIGINS` |
| Independent CA Tax-Rule Review | Zero-LLM deterministic code verified against synthetic fixtures | **BLOCKED (P0):** Independent Practicing CA review required for Section 87A special-rate CG interaction, Finance Act 2025 AY 2026-27 nuances, and Income-tax Act 2025 readiness |
| Official Utility / Live Portal Compatibility | Draft-04 local schema verified (`portal_acceptance_verified=false`) | **BLOCKED (P0):** Register ERI/vendor `CBDT_REGISTERED_SOFTWARE_ID`, fix ITR-2/ITR-3 schedules, test live portal sandbox/offline utility interactively |

---

## 14. Prioritized Issue Register

| Severity | ID | Category | Finding & Source Reference | Impact |
|---|---|---|---|---|
| **P0** | SEC-01 | Security | No malware/AV scanning prior to PDF parser ingestion (`routes_documents.py`, `routes_extract.py`) | Malicious PDF/image uploads parsed directly inside app process |
| **P0** | SEC-02 | Security | In-memory single-process rate limiting + raw `X-Forwarded-For` trust (`routes_auth.py:38-100`) | Rate-limit bypass across workers/restarts or spoofed headers |
| **P0** | OPS-01 | Infra | Render preview deployment enables `ENABLE_LEADERSHIP_DEMO_AUTH="true"` without persistent Postgres/Disk (`render.yaml`) | Demo credentials active & ephemeral storage loss if reused for real traffic |
| **P0** | OPS-02 | Infra | KMS envelope unwrapper interface exists (`storage_service.py:210`) without concrete cloud KMS integration + automated encrypted backup scheduler | Key rotation/escrow depends solely on static env vars |
| **P0** | TAX-01 | Statutory | Live portal / `ITDe-Filing-2026` utility acceptance unverified; vendor `CBDT_REGISTERED_SOFTWARE_ID` unset | Exports contain `UNREGISTERED_CA_BHARAT_LOCAL` in `CreationInfo.SWCreatedBy` |
| **P1** | TAX-02 | ITR Schemas | `ITR-2` (`official_schema_validator.py:1133-1228`) & `ITR-3` (`1229-1350`) omit detailed `ScheduleS`/`HP`/`CG`/`OS`/`TDS` & zero-fill `ScheduleCYLA`/`BFLA`/`PARTA_BS`; `ITR-4` (`1078-1094`) zero-fills `FinanclPartclrOfBusiness` | Cross-schedule Category-A mismatches if non-trivial ITR-2/3 packages are submitted on portal |
| **P1** | TAX-03 | Calculation | `TaxCalculator.compute_new_regime` (`tax_calculator.py:80-89`) applies Sec 87A rebate without carving out special-rate STCG 111A / LTCG 112A taxes | Potentially overstates Section 87A rebate for taxpayers with both salary and capital gains |
| **P1** | CAN-01 | Frontend Sync | `AppContext.jsx:1326-1339` retains mock `INITIAL_CLIENTS` (`cli-003`, `cli-004`) inside signed-in `firm-sharma-01` session | Selecting mock clients in signed-in Workbench triggers backend `HTTP 404` |
| **P1** | CAN-02 | Export | `GET /api/filing/client/{client_id}/download-json` (`routes_filing.py:232-260`) serves legacy prototype payload instead of `official_cbdt_json` | Download endpoint returns non-CBDT schema JSON while sibling endpoints serve official JSON |
| **P1** | SEC-03 | Tenancy / Upload | `routes_reconcile.py:576` omits `firm_id` on legacy audit log; `routes_extract.py:49-121` lacks 25MB size check | Multi-tenant audit leak on legacy resolve route + unbounded memory/temp disk DoS |
| **P1** | GIT-01 | Repository | `.gitignore` lacks `backend/data/`; stale PDFs left in `backend/data/acknowledgements/` & two divergent SQLite DBs (`./ca_bharat.db` vs `./backend/ca_bharat.db`) | Risk of committing runtime PDFs + confusion between root vs `backend/` dev DBs |
| **P2** | LIF-01 | Lifecycle | `DEFECTIVE_RETURN` / revised filings (`filing_lifecycle.py`) do not link `original_ack_number` or enforce Sec 139(4)/139(5) revision windows; unused `_ACK_STORAGE_DIR` (`line 275`) | Incomplete audit linkage between original defective filing and rectified re-filing |
| **P2** | CAN-03 | Legacy Debt | `case_manager` RAM store still referenced across 11 backend files; `routes_calculate.py:639` & `routes_reconcile.py:508` hardcode AY `2025-26` | Split-brain complexity and wrong default AY on legacy PAN routes |
| **P2** | OPS-03 | Build / Observability | Unhandled 500s bypass FastAPI CORSMiddleware in browser devtools (`main.py:74-81`); `dist` JS chunk `1.34 MB` lacks route lazy-loading | CORS error masks 500 details in SPA; slow initial bundle download |
| **P3** | QA-01 | Tooling | Playwright package/spec files and `oxlint` CLI binary missing from workspace despite prompt & `.oxlintrc.json` | Limits automated E2E browser regression & CI lint enforcement |

---

## 15. Existing Core Modules That MUST Be Preserved

Do not rewrite or discard these verified deterministic assets in Phase 5B:
- **Document Parsers:** `backend/app/parsers/{form16_parser.py, form26as_parser.py, ais_tis_parser.py, hybrid_extractor.py, base_parser.py}`
- **Tax, Selection & Reconciliation Engines:** `backend/app/engine/{tax_calculator.py, itr_selector.py, reconciliation_engine.py}`
- **Registries & Official Schemas:** `backend/app/registry/{statutory_versions.py, official_schema_registry.py, itr_schedule_registry.py}` + `backend/app/schemas/official_cbdt/**`
- **Canonical, Validation, Export, Storage & Lifecycle Services:** `backend/app/services/{canonical_service.py, official_schema_validator.py, filing_preparation.py, filing_lifecycle.py, excel_generator.py, cbdt_json_generator.py, storage_service.py, tenant_resolver.py}`
- **Security Core:** `backend/app/api/auth_context.py`, `backend/app/api/{routes_auth.py, routes_firm.py, routes_portal.py, routes_storage.py, routes_workbench.py}`
- **All 91 Backend Pytest Cases & 31 Frontend Vitest Cases**

---

## 16. Recommended Phase 5B Implementation & Systematic GitHub Workflow

Execute in strict, testable increments (after Phase 5A sign-off):
1. **Increment 5B.0 — Git & Repo Hygiene + Systematic GitHub Push:** Add `backend/data/` to `.gitignore`, clean leftover `backend/data/acknowledgements/` test files and stale `.bak` snapshots, organize the 45 modified + new files into the **6 atomic commits** mapped in Section 2.2, and push verified baseline to GitHub.
2. **Increment 5B.1 — Legacy Consistency & UX Stability Fixes:** Remove mock client blending (`INITIAL_CLIENTS`) when signed in (`AppContext.jsx:1326`), point `/api/filing/client/{id}/download-json` to `official_cbdt_json`, pass `firm_id` on `routes_reconcile.py:576`, enforce 25MB limit in `routes_extract.py`, and wrap unhandled backend errors so CORS headers remain intact on 500s.
3. **Increment 5B.2 — Statutory & ITR-2/ITR-3/ITR-4 Schedule Depth:** Add special-rate Capital Gains (`111A`/`112A`) separation in `TaxCalculator` u/s 87A (with CA review), populate real `ScheduleS`/`HP`/`CG`/`OS`/`TDS` & `FinanclPartclrOfBusiness` nodes, and test against official Draft-04 & Validation Rules PDFs (`ITR-2`, `ITR-3`).
4. **Increment 5B.3 — Production Infrastructure Hardening:** Wire PostgreSQL + Alembic migrations, Redis rate limiting, ClamAV pre-parser scanning, cloud KMS unwrapper adapter, automated offsite encrypted backup cron + DR test, Sentry error telemetry, and Playwright E2E + `oxlint` CI scripts.
5. **Increment 5B.4 — Registered Software ID & Live Offline Utility Validation:** Configure vendor `CBDT_REGISTERED_SOFTWARE_ID`, interactively verify exported JSON in CBDT utility / portal pre-upload sandbox cleanly before flipping `portal_acceptance_verified`.

---

## 17. Phase 5A Modification, Commit & Deployment Confirmation

- **Application Source Code Modified During Phase 5A:** **NONE** (`0` source files edited after Phase 5A instructions began).
- **Artifact Created:** [PHASE_5A_BASELINE_AUDIT.md](file:///d:/projects/ca Bharat/PHASE_5A_BASELINE_AUDIT.md) (this standalone audit report only).
- **Git Commits Created During Phase 5A:** **NONE** (`0` commits).
- **Remote Pushes Executed:** **NONE**.
- **Deployments / Production Flag Changes Executed:** **NONE** (`eri_submission_enabled` remains `false`; ITR-5/6/7 remain unsupported).
