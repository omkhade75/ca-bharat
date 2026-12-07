# PHASE 06 — COMPLETE FRONTEND & BACKEND INTEGRATION REPORT

**Date:** 2026-12-07  
**Workspace:** `D:\projects\ca Bharat`  
**Local Storage Root:** `D:\CA_Bharat_Local_Data` (`SQLite` at `D:\CA_Bharat_Local_Data\database\ca_bharat.db`)  
**Status:** **Completed & Verified Live (Frontend + Backend + Local Storage + Browser E2E)**

---

## 1. Executive Summary

Phase 06 integrated all 10 stages of the CA Bharat AI React frontend (`Vite` + `React`) cleanly with the local FastAPI + SQLite + per-customer filesystem backend while preserving the existing landing page, Light/Dark themes, and UI aesthetic. No customer documents or financial payloads leave the workstation (`LOCAL_ONLY_MODE=true`, `DISABLE_EXTERNAL_AI=true`).

Live end-to-end browser verification using Playwright Chromium against `http://127.0.0.1:5173` and `http://127.0.0.1:8000` caught and resolved **five real integration issues** before final acceptance:
1. **CORS `127.0.0.1` Origin Block (`backend/app/main.py`):** Added `http://127.0.0.1:5173`, `http://127.0.0.1:5174`, and `http://127.0.0.1:3000` to `_get_allowed_cors_origins()`.
2. **Firm-Onboarded Synthetic Client Disappearance on Reload (`backend/app/db/repository.py`, `backend/app/api/routes_firm.py`):** Pre-seeded Investor Demo showcase profiles use `synthetic_case_key IS NOT NULL`, whereas manually onboarded test clients (`is_synthetic_demo=true`, `synthetic_case_key=NULL`) vanished from `GET /api/clients` and `GET /api/firm/operations/queue?demo_mode=false` after reload. Scoped demo exclusion to `synthetic_case_key IS NOT NULL` while keeping Investor Showcase profiles strictly isolated.
3. **CA Sign-Off Overwrite on Reload (`backend/app/api/routes_calculate.py`):** `GET /api/calculate/client/{client_id}` previously required `validation_status == "READY"` to preserve an existing approval, causing `CA_APPROVED` records with `UNVERIFIED_DOCS` status to be overwritten with `is_ca_approved=False` immediately on reload. Updated preservation to keep `CA_APPROVED` across reloads whenever figures remain unchanged and status is not `NO_DOCUMENTS` / `UNRESOLVED_DISCREPANCIES` / `BLOCKED`, and persisted `CA_APPROVED` on `DBTaxCase` and `DBClientProfile`.
4. **Default Assessment Year `AY 2025-26` vs `AY 2026-27` (`src/context/AppContext.jsx`, `src/utils/documentMapper.js`, `src/components/modules/tax-reconciliation/TaxReconciliationModule.jsx`, `backend/app/api/routes_calculate.py`):** Updated default `activeAy` and fallback strings to `AY 2026-27` and ensured `addClient` binds the new client's `activeCaseId` directly to `savedBackend.active_case_id`, eliminating unintended `-ay2025` case creation.
5. **Cross-Firm Primary Key Collision (`backend/app/api/routes_clients.py`):** When two different firms onboarded a client with the same PAN-derived ID (`client-zzzpk0000z`), `taxpayer_profiles.id` threw `sqlite3.IntegrityError`. Added cross-firm PK collision detection to mint an opaque firm-scoped `cli-<hex>` ID automatically.

---

## 2. Backend Changes Implemented

| Component | File | Changes |
|---|---|---|
| CORS Origins | [`backend/app/main.py`](file:///D:/projects/ca%20Bharat/backend/app/main.py) | Included `http://127.0.0.1:5173`, `5174`, and `3000` in `_get_allowed_cors_origins()`. |
| Stage 4/5/6 Report Downloads | [`backend/app/api/routes_export.py`](file:///D:/projects/ca%20Bharat/backend/app/api/routes_export.py) | Added `GET /api/export/validation-report/{client_id}`, `/reconciliation-report/{client_id}`, and `/tax-computation-report/{client_id}` reading local `04_validation/`, `05_reconciliation/`, and `06_tax_computation/` files (`ClientTaxCalculateRequest` imported cleanly). |
| Stage 10 Insights Persistence & Downloads | [`backend/app/api/routes_insights.py`](file:///D:/projects/ca%20Bharat/backend/app/api/routes_insights.py) | Added ReportLab PDF generator (`_build_annual_insights_pdf_bytes` with synthetic `DEMO DATA` watermark), persistent `08_financial_insights/` writer (`ANNUAL_INSIGHTS_JSON`, `ANNUAL_INSIGHTS_PDF`), and `GET /api/insights/client/{client_id}/report-json` & `/report-pdf`. |
| Synthetic Client Visibility & Ops Queue | [`backend/app/db/repository.py`](file:///D:/projects/ca%20Bharat/backend/app/db/repository.py), [`backend/app/api/routes_firm.py`](file:///D:/projects/ca%20Bharat/backend/app/api/routes_firm.py) | Preserved firm-created `is_synthetic_demo=true` profiles (`synthetic_case_key IS NULL`) in `/api/clients` and `/api/firm/operations/queue?demo_mode=false` while isolating Investor Demo cases. |
| Cross-Firm Client ID Safety | [`backend/app/api/routes_clients.py`](file:///D:/projects/ca%20Bharat/backend/app/api/routes_clients.py) | Added collision check so different firms onboarding the same PAN receive distinct `taxpayer_profiles.id` primary keys. |
| CA Sign-Off Persistence & AY 2026-27 Defaults | [`backend/app/api/routes_calculate.py`](file:///D:/projects/ca%20Bharat/backend/app/api/routes_calculate.py) | Preserved `CA_APPROVED` on recompute/reload when financial inputs match and validation is not blocked/unresolved, persisted `CA_APPROVED` on `DBTaxCase` & `DBClientProfile`, and defaulted schemas to `2026-27`. |

---

## 3. Frontend Integration Implemented

| Area | File(s) | Changes |
|---|---|---|
| API Client & Download Utility | [`src/services/apiClient.js`](file:///D:/projects/ca%20Bharat/src/services/apiClient.js), [`src/utils/downloadHelper.js`](file:///D:/projects/ca%20Bharat/src/utils/downloadHelper.js) | Added `triggerBlobDownload`, duplicate/manual-type/password vault upload params, `overrideDocumentClassification`, per-doc JSON/Excel/Original downloaders, consolidated JSON, validation/reconciliation/tax reports, Phase 05 ITR-1 prepare + prepared PDF/JSON/XLSX/validation downloads, and Insights PDF/JSON downloaders. |
| State Mapping & 10-Stage Bar | [`src/utils/documentMapper.js`](file:///D:/projects/ca%20Bharat/src/utils/documentMapper.js), [`src/utils/workspaceStages.js`](file:///D:/projects/ca%20Bharat/src/utils/workspaceStages.js), [`src/components/common/CustomerWorkspaceBar.jsx`](file:///D:/projects/ca%20Bharat/src/components/common/CustomerWorkspaceBar.jsx), [`src/context/AppContext.jsx`](file:///D:/projects/ca%20Bharat/src/context/AppContext.jsx) | Mapped `isDuplicate`, `versionNumber`, `detectedDocumentType`, `classificationUncertain`, `missingFields`, `roundedBaseTaxLiability`, `baseTaxPayableBeforeInterestFees`, `statutoryVersionId`, and `interestFeeStatus`; derived real `DONE`, `IN_PROGRESS`, `ATTENTION`, and `BLOCKED` stage statuses; defaulted `AY 2026-27` and bound `activeCaseId` from `onboardTaxpayer`. |
| Firm Registration & Onboarding | [`src/components/common/BackendAuthModal.jsx`](file:///D:/projects/ca%20Bharat/src/components/common/BackendAuthModal.jsx), [`src/components/modules/firm-clients/FirmClientsModule.jsx`](file:///D:/projects/ca%20Bharat/src/components/modules/firm-clients/FirmClientsModule.jsx) | Added `Sign In` / `Register New Firm` tabs and `isSyntheticDemo` checkbox (`data-testid="onboard-synthetic-checkbox"`). |
| Vault & Document Intelligence | [`src/components/modules/document-intelligence/DocumentIntelligenceModule.jsx`](file:///D:/projects/ca%20Bharat/src/components/modules/document-intelligence/DocumentIntelligenceModule.jsx), [`src/components/modules/document-intelligence/ExtractedDataReviewPanel.jsx`](file:///D:/projects/ca%20Bharat/src/components/modules/document-intelligence/ExtractedDataReviewPanel.jsx) | Added Vault category selector, PDF password input, duplicate rejection toggle, Missing Requirements banner, manual doc-type override, real multi-page `WorkbenchSourceViewer` preview modal, extracted fields/tables/citations, null/failure warnings, `Run/Retry Extraction`, `JSON`/`Excel`/`Original` downloads, and `Save & Continue`. |
| Financial Review, ITR Studio & 12-Item Download Center | [`src/components/modules/tax-reconciliation/TaxReconciliationModule.jsx`](file:///D:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/TaxReconciliationModule.jsx), [`src/components/modules/tax-reconciliation/ITRWorkbenchPanel.jsx`](file:///D:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/ITRWorkbenchPanel.jsx) | Added inline `Upload Supporting Doc` in Reconciliation, before/after variance cards, Sec 288B / 234A-F statutory boundary notice, fixed payable vs refund display in Regime cards, 3-panel Studio `Copy` + Phase 05 `Prepare Official ITR-1 Files` controls, and the 12-item local `Download Center` (`data-testid="filing-download-center"`). |
| Financial Insights Delivery | [`src/components/modules/insights-delivery/InsightsDeliveryModule.jsx`](file:///D:/projects/ca%20Bharat/src/components/modules/insights-delivery/InsightsDeliveryModule.jsx) | Replaced browser-only `alert()`/print download with real `apiClient.downloadInsightsPdf` and `downloadInsightsJson` backed by `08_financial_insights/`. |

---

## 4. Live Browser Acceptance Results (Government Employee 20L Fixture)

Executed via real Chromium browser sessions against `http://127.0.0.1:5173` and `http://127.0.0.1:8000` using `Government_Employee_20L` (`Vikram Kulkarni`, `PAN: ZZZPK0000Z`, `AY 2026-27`, `is_synthetic_demo=true`).

### 4.1 Observed End-to-End Behaviour

| Milestone | Verified Live Result |
|---|---|
| Landing, Auth & Firm Registration | Loaded cleanly in Light mode; registered fresh firms (`Phase6 Acceptance CA Firm` and `Phase6 AY2026 Clean Firm`) via `POST /api/auth/register-firm` (`200 OK`) with 0 CORS/network errors. |
| Customer Onboarding & Local Folder Creation | Onboarded `Vikram Kulkarni (ZZZPK0000Z)` with `AY 2026-27` and synthetic toggle checked; created `D:\CA_Bharat_Local_Data\firms\firm-a1322ce063\cli-5c325ea276_Vikram_Kulkarni\AY_2026_27\`. |
| Initial 22-File Upload & Duplicate Handling | Uploaded all 22 initial PDFs (`01_Form_16_Part_A.pdf` .. `10_GPF_Contribution_Statement.pdf` + 12 monthly payslips). Tested duplicate handling both unchecked (created duplicate entry marked `v1 DUPLICATE`) and checked (blocked with `HTTP 409 Conflict`). |
| Stage 3 Preview, Fields & Per-Doc Downloads | Inspected `01_Form_16_Part_A.pdf` (`26` field citations, `14` line items, multi-page PDF preview modal `Pg 1/2`) and `07_Bank_Statement_Full_Year.pdf` (42 bank transactions, Opening `₹8,50,000`, Closing `₹2,69,100`, Savings Interest `₹4,000`, FD Principal `₹8,00,000`). Downloaded `.extracted.json`, `.extracted.xlsx`, and original `.pdf`. |
| Initial Validation & TDS Discrepancy (`₹2,000`) | Stage 4/5 showed **Salary TDS Credit u/s 192** mismatch: Form 16 Part A `₹1,92,400` vs `04_Form_26AS_Initial.pdf` `₹1,90,400` (`-₹2,000`). Verified Stage 8 Sign-Off button was disabled (`Resolve 1 Discrepancies Before Sign-Off`). |
| Follow-Up Upload & Discrepancy Resolution | Uploaded `04_Form_26AS_Corrected.pdf` and `Payroll_TDS_Correction_Note.pdf` inline from Financial Review; resolved **Salary TDS Credit u/s 192** to `₹1,92,400` (`0 Open / 8 Total`), yielding **`₹1,98,400`** total TDS credit (`₹1,92,400` + `₹6,000` 194A). |
| Stage 6 Tax Computation (AY 2026-27 New Regime) | Observed exact figures: **GTI `₹20,64,000`**, **Standard Deduction `₹75,000`**, **Net Taxable Income `₹19,89,000`**, **Base Tax `₹1,97,800` + 4% Cess `₹7,912` = `₹2,05,712` (`Sec 288B rounded: ₹205,710`)**, **TDS Credit `₹1,98,400`**, **Net Payable `₹7,310`**. Statutory boundary banner clearly marked Sec 234A/234B/234C/234F as `UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS`. *(Note: An earlier run before the default-AY fix bound to `AY 2025-26` yielding `₹2,98,168` / `₹99,770`; fixed and re-verified cleanly under `AY 2026-27`.)* |
| Stage 7 3-Panel Studio & Official ITR-1 Prep | Verified source viewer jump to `04_Form_26AS_Corrected.pdf`, `Copy` button, `Prepare Official ITR-1 Files` (`POST /api/filing/client/cli-5c325ea276/prepare-itr1` HTTP `200`, `542-Node Schema Inventory`), and `Full Screen Form` preview (`43 / 51` fields prepared). *(Official CBDT validation cleanly reported `VALIDATION BLOCKED` because the synthetic profile omitted personal address/DOB/IFSC fields.)* |
| Stage 8 CA Approval, Reload & Backend Restart Persistence | Clicked `Approve & Record CA Sign-Off` -> Stage 8 updated to `✓ CA Approval` (`CA Approved ✓`, hash `8418ca3b60d3880dd08f1bb3`). Verified Stage 8, all 24 documents, and exact AY 2026-27 tax figures persisted identically across **Light Mode**, **Dark Mode**, browser `page.reload()`, AND a **full backend process stop (`PORT_8000_CONFIRMED_DOWN`) + restart** with `0` console/network errors. |

### 4.2 Downloaded Files & Local Folder Verification

All deliverables generated for `cli-5c325ea276` (`D:\CA_Bharat_Local_Data\firms\firm-a1322ce063\cli-5c325ea276_Vikram_Kulkarni\AY_2026_27\`) and downloaded via real browser clicks (`C:\Users\OM\.gemini\antigravity\brain\00aa2ddf-6fc5-4f8b-ab57-11e5795efaed\phase06_downloads\`):

- **On-disk customer stage folders (`AY_2026_27`):** `01_original_documents` (24), `02_extracted_json` (36), `03_extracted_excel` (28), `04_validation` (10), `05_reconciliation` (4), `06_tax_computation` (7), `07_itr_preparation` (5: `ITR_1_Prepared.pdf`, `ITR_1_Preparation.json`, `ITR_1_Filing_Worksheet.xlsx`, `ITR_1_Validation_Report.json`, `ITR_1_CA_Preparation_Report.md`), `08_financial_insights` (4).
- **Verified downloaded files + sizes + SHA-256 prefixes:**
  - `doc-ZZZPK0000Z-other_proof-1796652912295-58df.pdf` — `7,346` bytes (`sha256:2A98D5F4D058F35E...`, exact match to `01_Form_16_Part_A.pdf`)
  - `doc-ZZZPK0000Z-other_proof-1796652912295-58df.extracted.json` — `48,625` bytes (`sha256:C7B2E346E06C5503...`)
  - `doc-ZZZPK0000Z-other_proof-1796652912295-58df.extracted.xlsx` — `15,663` bytes (`sha256:EA6AEAC99AF2A6CE...`)
  - `doc-ZZZPK0000Z-other_proof-1796654601659-3a10.pdf` — `3,200` bytes (`sha256:86B33DBE91A06B5F...`, exact match to `Payroll_TDS_Correction_Note.pdf`)
  - `consolidated_client-zzzpk0000z.json` — `707,318` bytes (`sha256:261864BC2E41AB4C...`)
  - `CA_Audit_Workpaper_ZZZPK0000Z.xlsx` — `68,958` bytes (`sha256:82E730EB6DE62D4C...`)
  - `validation_client-zzzpk0000z.json` — `9,514` bytes (`sha256:8807EA1EF9E47F43...`)
  - `reconciliation_client-zzzpk0000z.json` — `119,324` bytes (`sha256:B1DA1CCD149AC480...`)
  - `tax_computation_client-zzzpk0000z.json` — `21,755` bytes (`sha256:FCD97DC2DCBA359A...`)
  - `ITR_1_Prepared_1.pdf` (`AY 2026-27`) — `185,162` bytes (`sha256:EF23B930BA849C2E...`)
  - `ITR_1_Preparation_1.json` (`AY 2026-27`) — `501,211` bytes (`sha256:26A696B89C00D3F0...`)
  - `ITR_1_Filing_Worksheet.xlsx` — `52,565` bytes (`sha256:3AF3C725595FB4AB...`)
  - `Annual_Financial_Insights_cli-5c325ea276.pdf` — `4,267` bytes (`sha256:510473F9F8DA946A...`)
  - `Annual_Financial_Insights_cli-5c325ea276.json` — `8,890` bytes (`sha256:9FB5D3AA04A46BD4...`)

### 4.3 Live Browser Screenshots

Key screenshots stored in `C:\Users\OM\.gemini\antigravity\brain\00aa2ddf-6fc5-4f8b-ab57-11e5795efaed\phase06_screenshots\`:
- `step_4_shot_1.png` — Landing page (Light Mode)
- `step_24_shot_1.png` — Customer Workspace & Stage 1 onboarding
- `step_32_shot_1.png` — Document Vault (22 uploaded PDFs)
- `step_53_shot_1_form16_extracted.png` — Stage 3 Document Intelligence (`01_Form_16_Part_A.pdf` extracted review)
- `ay2026_initial_mismatch.png` & `ay2026_blocked_signoff.png` — Initial `-₹2,000` TDS mismatch & disabled CA Sign-Off
- `ay2026_tax_comp_205710.png` — Stage 6 AY 2026-27 New Regime Tax Computation (`₹20,64,000` / `₹19,89,000` / `₹2,05,712` [`₹205,710` rounded] / `₹7,310` payable)
- `step_203_shot_1_itr_studio_3panel_mapped.png` & `step_207_shot_1_itr_studio_full_form.png` — Stage 7 3-Panel ITR Studio & Complete Form Mode
- `ay2026_stage8_approved.png` — Stage 8 `✓ CA Approval` recorded (`CA_APPROVED`)
- `ay2026_download_center.png` & `ay2026_insights.png` & `ay2026_insights_modal.png` — Stage 9 Download Center & Stage 10 Financial Insights PDF/JSON
- `ay2026_post_reload_light.png`, `ay2026_post_reload_dark.png`, & `ay2026_post_restart_reload.png` — Reload + Light/Dark parity + post-backend-restart persistence

---

## 5. Automated Test & Build Verification (Final Run After Last Code Edit)

| Check | Command | Result |
|---|---|---|
| Backend Full Suite | `Set-Location "D:\projects\ca Bharat"; $env:PYTHONPATH="D:\projects\ca Bharat\backend"; python -m pytest backend/tests -q` | **`129 passed, 1 warning in 161.55s` (`PYTEST_EXIT=0`)** |
| Frontend Full Suite | `Set-Location "D:\projects\ca Bharat"; npm test -- --run` | **`15 test files passed (50 tests) in 17.44s` (`VITEST_EXIT=0`)** |
| Production Bundle | `Set-Location "D:\projects\ca Bharat"; npm run build` | **`609 modules transformed; built in 677ms` (`BUILD_EXIT=0`)** |

---

## 6. Known Boundaries & Remaining Limitations

- **Official CBDT Validation on Synthetic Fixture:** `Validate Official CBDT Schema` reports `VALIDATION BLOCKED` unless mandatory taxpayer demographic/bank fields (`DOB`, `FatherName`, address, `IFSCCode`, `BankName`, `BankAccountNo`) missing from the synthetic pack are entered cleanly in the Customer Onboarding/Portal profile.
- **Income Tax E-Filing Gazette / Portal Live Fetch:** Direct external automated requests to `incometax.gov.in` return `HTTP 403`; as established in Phase 05, official AY 2026-27 PDFs and schemas are consumed strictly from verified local storage under `backend/app/schemas/official_cbdt/ay_2026_27/`.
- **Stage 2 Completeness Indicator:** Stage 2 displays in-progress when optional/bank-proof or portal consent items for the profile category remain pending verification; all uploaded documents and extracted outputs are still cleanly accessible.
- **Git Discipline:** Changes remain uncommitted and unpushed pending explicit owner approval.
