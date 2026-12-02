# CA Bharat AI — Final Investor MVP Acceptance Report

**Date:** December 2, 2026  
**Workspace:** `d:\projects\ca Bharat`  
**Status:** Investor MVP Acceptance Passed — Verified across synthetic financial artifacts, official AY 2026-27 `ITR-1`/`ITR-3` schemas, personalized document completeness metrics, live local browser QA (`http://localhost:5173` + `http://127.0.0.1:8000`), and full post-edit automated test suites (`104/104` backend, `42/42` frontend, `vite build` clean).

---

## Executive Summary

CA Bharat AI is ready for live investor demonstrations covering all four curated taxpayer journeys (`01_salary`, `02_shopkeeper`, `03_company`, `04_student`) inside an isolated **Investor Demo Sandbox**, while maintaining clear statutory honesty boundaries for live portal submission, Type-2 ERI, and unsupported corporate/trust returns (`ITR-5`, `ITR-6`, `ITR-7`).

All Sprint 01–03 development and Final Acceptance refinements remain uncommitted on the local workspace (`no git commit`, `no git push`, `no Render deploy`, `no Type-2 ERI activation`).

---

## Task 1 — Preservation, Git Hygiene & Runtime Artifacts

- **Workspace Preservation:** Verified via `git status --short` that all Sprint 01–03 modifications and untracked modules/tests/evidence remain preserved locally with zero discarded work, commits, pushes, or deployments.
- **Sensitive & Runtime Files Audited:**
  - Gitignored runtime SQLite DBs, backups & secrets: `backend/ca_bharat.db`, `ca_bharat.db`, `*.pre_migration_*.bak`, `backend/app/storage/uploads/*`, `.env`, `.env.*` (except template `backend/.env.example`).
  - Untracked local runtime storage generated during QA runs: `backend/data/private_vault/` (`firm-*`) and `backend/data/acknowledgements/` (`firm-*`).
  - Excluded `backend/data/` runtime payloads from any source commits; no secrets are hardcoded in source files or frontend bundles.

---

## Task 2 — Cross-Artifact Financial Output Parity

**Defect Found & Fixed:** The concise portal Filing Worksheet PDF (`generate_filing_worksheet_pdf` in [`prep_pdf_generator.py`](file:///d:/projects/ca%20Bharat/backend/app/services/prep_pdf_generator.py)) previously omitted explicit display of reconciled non-income exclusions (`Loan Principal Excluded from Turnover/Income` and `Family Maintenance Transfer Separated from Income`) that were already present in the Excel workpapers and 13-section CA Prep PDFs.  
**Fix Applied:** Appended `"Reconciled Non-Income Credits Excluded from Return"` to `generate_filing_worksheet_pdf`, regenerated all Sprint 03 demo outputs, and verified 100% cross-artifact parity in [`task2_cross_artifact_parity.json`](file:///d:/projects/ca%20Bharat/investor_demo_evidence/final_acceptance/task2_cross_artifact_parity.json) and [`expected_vs_actual_verification.md`](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/expected_vs_actual_verification.md).

| Demo Case | Form | Key Reconciled Figures (INR) | Exclusions & Follow-Up Deltas | Excel Workpaper (`27` sheets) | CA Prep PDF (`13` sections) | Filing Worksheet PDF | Parity Status |
|---|---|---|---|---:|---:|---:|---|
| `01_salary` (Rahul Sharma) | `ITR-1` | Gross Salary `9,60,000` (Basic `7,20,000` + HRA `1,80,000` + Other `60,000`), Std Ded `75,000`, New Tax `0`, Old Tax `98,280`, Refund `48,000` | TDS u/s 192 reconciled `46,000 -> 48,000` via `corrected_form26as.pdf` | `23` ledger / `59` ws rows | `11` pages | `3` pages | `PASSED` |
| `02_shopkeeper` (Amit Patil) | `ITR-3` | Business Turnover `42,00,000`, Expenses `31,00,000`, Book Profit `11,00,000`, HP Net `1,17,600`, Interest `18,000`, GTI `12,35,600`, New Tax `37,024` (`37,020` u/s 288B), Old Tax `1,87,387` | HP updated (`1,80,000` rent − `12,000` municipal tax − 30%); Loan `5,00,000` excluded (`loan_confirmation.pdf`); Tax `45,760 -> 37,024` | `32` ledger / `69` ws rows | `13` pages | `3` pages | `PASSED` |
| `03_company` (Apex Technologies Demo Pvt. Ltd.) | `ITR-6` Preview | Revenue `86,50,000`, Expenses `71,00,000`, Book Profit `15,50,000`, Total Assets `61,50,000` (Trade Receivables `23,50,000`) | Missing invoice `DEMO-A5` `+1,50,000` added (`85,00,000 -> 86,50,000`, Book Profit `14,00,000 -> 15,50,000`); Corporate Tax `None` (unsupported preview) | `34` ledger / `72` ws rows | `12` pages | `4` pages | `PASSED` |
| `04_student` (Rohan Deshmukh) | `ITR-3` | Freelance Receipts `3,20,000`, Bank Interest `8,000`, GTI `3,28,000`, `Book Profit: N/A / None`, New/Old Tax `0` | Receipts updated `3,00,000 -> 3,20,000`; Family Maintenance Transfer `20,000` separated u/s 56(2)(x) (`family_transfer_confirmation.pdf`) | `20` ledger / `66` ws rows | `13` pages | `3` pages | `PASSED` |

> All expected-vs-actual checks compare runtime computation against [`task2_raw_demo_sources.json`](file:///d:/projects/ca%20Bharat/investor_demo_evidence/final_acceptance/task2_raw_demo_sources.json); `qa_expected/` fixtures are never used to populate runtime application data.

---

## Task 3 — Official AY 2026-27 ITR Field Verification

**Code Alignment:** Updated `_OFFICIAL_SCHEMA_PATH_MAP` in [`itr_schedule_registry.py`](file:///d:/projects/ca%20Bharat/backend/app/registry/itr_schedule_registry.py) so every statutory field in `ITR-1` and `ITR-3` maps to exact JSON paths verified against the bundled official AY 2026-27 Draft-04 CBDT schemas (`ITR-1_2026_Main_V1.1.json`: `542` paths; `ITR-3_2026_Main_V1.1.json`: `3,469` paths). Internal CA workflow fields (`CAReviewStatus`, `ResidentialStatus` in `ITR-1`) and unbundled `ITR-5/6/7` fields remain explicitly tagged `Internal CA/Preview` (`json_schema_path: None`).

| Case | ITR Form | Total Registry Fields | Applicable Fields | Populated | Missing | Manual Input | Unsupported | N/A | Applicable Completeness | Verified Official Schema Paths | Internal-Only / Preview Paths | Mismatches |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `01_salary` | `ITR-1` | `54` | `51` | `44` | `5` | `2` | `0` | `3` | `86.3%` | `52` (`ITR-1_2026_Main_V1.1`) | `2` | `0` |
| `02_shopkeeper` | `ITR-3` | `74` | `61` | `51` | `5` | `5` | `0` | `13` | `83.6%` | `73` (`ITR-3_2026_Main_V1.1`) | `1` | `0` |
| `03_company` | `ITR-6` | `67` | `54` | `47` | `5` | `2` | `10` | `3` | `87.0%` | `0` (schema not bundled) | `67` (Preview) | `0` |
| `04_student` | `ITR-3` | `74` | `58` | `48` | `5` | `5` | `0` | `16` | `82.8%` | `73` (`ITR-3_2026_Main_V1.1`) | `1` | `0` |

**Statutory / Offline Boundary:**
- Official printable CBDT `.pdf` form booklets are referenced via Income Tax Portal metadata URLs in [`official_schema_registry.py`](file:///d:/projects/ca%20Bharat/backend/app/registry/official_schema_registry.py) and are **not** bundled on local disk.
- Official `ITR-5`, `ITR-6`, and `ITR-7` JSON schemas and validation rules are published on the Income Tax Department portal, **not** bundled locally, and remain explicitly `UNSUPPORTED` for statutory filing inside CA Bharat AI.

Evidence: [`task3_official_coverage_matrix.md`](file:///d:/projects/ca%20Bharat/investor_demo_evidence/final_acceptance/task3_official_coverage_matrix.md), [`itr_field_coverage_matrix.md`](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/itr_field_coverage_matrix.md).

---

## Task 4 — Personalized Document Completeness Metrics

**Defect Found & Fixed:** [`routes_firm.py`](file:///d:/projects/ca%20Bharat/backend/app/api/routes_firm.py) previously counted missing-document cases solely via `len(case_docs) == 0`, causing cases with `1/3` uploaded documents or `REJECTED` scans to look complete on the practice dashboard.

**Implemented Architecture:**
- **Backend Helper ([`document_completeness.py`](file:///d:/projects/ca%20Bharat/backend/app/services/document_completeness.py)):** Computes personalized required document categories from taxpayer entity type and active discovery sources, classifying every case into four explicit states:
  1. `NONE_RECEIVED`
  2. `PARTIALLY_RECEIVED`
  3. `REPLACEMENT_OR_REVIEW_REQUIRED` (`REJECTED`, `NEEDS_REUPLOAD`, `FAILED`, `UNSUPPORTED_FORMAT`, `OCR_REVIEW`)
  4. `ALL_REQUIRED_RECEIVED`
- **Operations Queue API ([`routes_firm.py`](file:///d:/projects/ca%20Bharat/backend/app/api/routes_firm.py)):** Exposes `cases_with_no_docs`, `cases_with_partial_docs`, `cases_requiring_doc_review_or_replacement`, `cases_with_all_required_docs`, updated `cases_with_missing_docs`, and per-case fields (`document_completeness_status`, `required_docs_total`, `required_docs_received`, `missing_required_docs_count`, `missing_required_categories`, `docs_requiring_replacement_count`).
- **Frontend Synchronization ([`MainDashboard.jsx`](file:///d:/projects/ca%20Bharat/src/components/modules/dashboard/MainDashboard.jsx), [`workspaceStages.js`](file:///d:/projects/ca%20Bharat/src/utils/workspaceStages.js), [`CustomerWorkspaceBar.jsx`](file:///d:/projects/ca%20Bharat/src/components/common/CustomerWorkspaceBar.jsx), [`AppContext.jsx`](file:///d:/projects/ca%20Bharat/src/context/AppContext.jsx)):** Displays `No Docs`, `Partial (X/Y)`, `Review / Replace`, and `All Req` badges + KPI breakdown subtext and refreshes queue metrics after reconciliation, resolution, tax calculation, and sample uploads.

---

## Tasks 5 & 6 — Live Browser Acceptance & Investor Demo Experience

Verified live against local servers (`http://localhost:5173` frontend, `http://127.0.0.1:8000` backend):

- **Host-Observed HTTP & Browser Facts (`BROWSER_HOST_FACTS`):**
  - `visited_origins`: `http://localhost:5173` (`blocked_origins`: `none`)
  - Backend HTTP access log (`task-14694`): **`503` requests handled, `{200: 503}`, zero `>= 400` responses**.
  - Host-verified screenshot: [`final_step_110.png`](file:///d:/projects/ca%20Bharat/investor_demo_evidence/final_acceptance/screenshots/final_step_110.png) (captured at `1280x800` post-reload on `/itr-workbench?stage=7` for `Rohan Deshmukh (DEMO-04)` — inspected directly via `read_file`).
- **Browser Subagent Session Report (`08ef0acf`):**
  - Reported zero `console.error`, zero `pageerror`, zero failed network requests, zero `>= 400` responses across full upload/extraction/reconciliation/compute/workbench/export/insights flows for `01_salary`, `02_shopkeeper`, `03_company`, and `04_student`.
  - Confirmed `MainDashboard` KPI breakdown (`4 (3 none • 1 partial • 0 review)` after partial upload -> `0 (0 none • 0 partial • 0 review)` after completion), `GuidedDemoDrawer` navigation, Excel/PDF file downloads for `02_shopkeeper`, `1280x800` zero horizontal overflow (`html = 1280px`, `body = 1280px`, `main = 1024px`), and full `page.reload()` persistence.
  - Sandbox screenshots from the subagent session were also visually inspected directly (`02_shopkeeper` Insights, `03_company` Stage 7/8 `ITR-6` modal, `04_student` Insights `Book Profit N/A`, and `MainDashboard` KPI grid).
- **Observed Non-Blocking Visual Notes:**
  1. On `04_student` (`Rohan Deshmukh`), Stage 7 header and Workbench tabs reflect `ITR-3` preparation mode while the top deterministic summary banner displays recommended `ITR-4 (Sugam) (Presumptive Sec 44AD/44ADA)` alongside Engine 2's `Book Profit N/A` note. Kept intact as existing behavior.
  2. On `03_company`, clicking `Approve & Record CA Sign-Off` displays `Government ITR-6 Filing Schema` with `"FormName": "ITR-6"` inside the fallback preview JSON container (`"ITR1"` wrapper) and an explicit `"Sample Government e-Filing JSON Schema (Prototype Demonstration)"` disclaimer plus Stage 7 warning that `ITR-6 remains UNSUPPORTED by CA Bharat AI`.

---

## Task 7 — Post-Edit Verification Results

During full Pytest execution after code changes, `test_sprint03_per_case_demo_reset_and_dashboard_summary` in [`test_investor_mvp_sprint03.py`](file:///d:/projects/ca%20Bharat/backend/tests/test_investor_mvp_sprint03.py) initially returned `404 Not Found` because the test called `PATCH /api/documents/{id}/review` instead of the actual route `PATCH /api/documents/{id}/status`. After correcting the test route, all suites were re-run in full with zero skipped or weakened assertions:

| Verification Check | Command | Outcome | Count / Scope | Duration |
|---|---|---|---|---|
| **Backend Test Suite** | `python -m pytest backend/tests -v --tb=short` | **PASSED** (`exit 0`) | **`104 passed`**, `0 failed`, `0 skipped` (`1` PyMuPDF `fitz` deprecation warning) | `70.07s` |
| **Frontend Test Suite** | `npx vitest run --reporter=dot` | **PASSED** (`exit 0`) | **`13` test files passed, `42` tests passed**, `0 failed`, `0 skipped` | `16.78s` |
| **Frontend Production Build** | `npm run build` | **PASSED** (`exit 0`) | `588` modules transformed (`dist/assets/index-v9PjYS5T.js 1,466.52 kB`, `index-JlPauLEB.css 121.48 kB`) | `654ms` |

---

## Investor Demo Readiness & Explicit Production Limitations

- **Demo Ready:** Four deterministic demo journeys (`01_salary`, `02_shopkeeper`, `03_company`, `04_student`) run end-to-end against real FastAPI/SQLite persistence, genuine PDF/XLSX/CSV parsing, 3-way reconciliation, snapshot-versioned CA workbench review, 27-sheet Excel workpapers, 13-section CA Prep PDFs, concise Filing Worksheet PDFs, and Engine 2 Financial Insights with isolated sandbox reset.
- **Explicit Production Boundaries (Out of Scope / Guardrails Preserved):**
  - No direct Income Tax Portal submission or Type-2 ERI integration; outputs remain offline preparation workpapers/drafts requiring CA certification.
  - `ITR-5`, `ITR-6`, and `ITR-7` remain **unsupported** for statutory filing (`03_company` is strictly a Corporate Accounting & ITR-6 Preview).
  - Real taxpayer PAN validation (`^[A-Z]{5}[0-9]{4}[A-Z]{1}$`) stays strictly enforced outside the `Investor Demo Sandbox`.
  - No code has been committed, pushed, or deployed to Render.
