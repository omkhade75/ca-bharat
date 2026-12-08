# Phase 09 — Independent Statutory Audit & Real CA Release Hardening Report

> **Audit Baseline**: Stacked cleanly on `HEAD` commit `aa58887` (which built on Phase 08 commit `d9f89b2` and removed raw JSON downloads from CA-facing screens)  
> **Report Status**: Generated **without commit, push, or deployment** per Task 10 governance constraint  
> **Classification**: **ITR-1 (Sahaj) Limited-Practice Beta / Controlled Real CA Local Desktop Release (Mandatory Partner Review & External ITD Offline Utility Cross-Check Required Before Uploading Returns)**

---

## 1. Executive Summary & Verification Scope

Phase 09 audited direct-tax calculations, AY 2026-27 ITR-1 schema completeness, local Windows OCR & multi-layout document parsing, 4-level duplicate/revision protection, customer Archive/Restore & Partner-confirmed deletion safety, local Windows encryption/backup/restore/installer flows, and `ITR-2` through `ITR-7` + `Tax Year 2026-27` (`Income-tax Act, 2025`) readiness without modifying the UI architecture or introducing cloud databases or external financial document-processing APIs.

| Verification Gate | Command / Harness | Latest Post-Edit Result | Notes |
| --- | --- | --- | --- |
| Backend Regression Suite | `python -m pytest backend/tests -q` (`PYTHONPATH=backend`) | **156 passed, 0 failed, 0 skipped** (`522.87s`) | Includes all Phase 01–08 suites + 8 Phase 09 audit suites |
| Frontend Test Suite | `npm test -- --run` | **15 files / 51 tests passed, 0 failed** (`25.32s`) | Covers Firm Clients, Extraction, Portal RBAC, ITR Workbench |
| Frontend Production Build | `npm run build` | **609 modules transformed, 0 errors** (`1.03s`) | Bundle warnings only on JS chunk size |
| Live Browser E2E Walkthrough | Uvicorn (`127.0.0.1:8000`) + Vite (`localhost:5173`) | **0 console errors, 0 HTTP >= 400 errors** (50 requests) | Verified Staff CRUD, Archive -> `Restore Taxpayer`, Partner Delete modal, Tax Optimizer, ITR Studio, CA PDF/XLSX deliverables |
| External ITD Offline Utility | Local machine & `incometax.gov.in` check | **Blocked (Not Installed Locally / SSL Timeout)** | Cross-checked against bundled CBDT AY 2026-27 Schema `V1.1` & Validation Rules PDF `V1.0` instead |

---

## 2. Task 1 — Statutory Audit & Fixes Implemented

Independently audited [tax_calculator.py](file:///D:/projects/ca%20Bharat/backend/app/engine/tax_calculator.py), [tax_models.py](file:///D:/projects/ca%20Bharat/backend/app/models/tax_models.py), [document_validation.py](file:///D:/projects/ca%20Bharat/backend/app/services/document_validation.py), and [canonical_service.py](file:///D:/projects/ca%20Bharat/backend/app/services/canonical_service.py) against Finance Act 2024/2025 rules and CBDT AY 2026-27 ITR-1 validation specifications:

| Provision / Rule Audited | Defect / Gap Found Before Phase 09 | Correction Implemented | Statutory Reference & Regression Test |
| --- | --- | --- | --- |
| **Sec 80CCD(2)** Employer NPS | Previously applied a flat `10%` (`OLD`) / `14%` (`NEW`) against full salary without employer classification, pensioner blocking, or `Basic + DA` base support | Added `employer_category` (`CGOV`/`SGOV`/`PSU`/`OTH`/`PE`..`NA`) & `salary_basic_plus_da` via `_compute_80ccd2_eligible`: **14%** for `CGOV`/`SGOV` in **both Old & New Regimes**; **10% Old / 14% New** (AY 2025-26+) for Private/PSU (`OTH`/`PSU`, capped at 10% in AY 2024-25 New); **0%** for Pensioners (`PE`/`PESG`/`PEPS`/`PEO`/`NA`) | Sec 80CCD(2), CBDT AY 2026-27 Validation Rules (`EmployerCategory`); `test_task1_section_80ccd2_all_employer_categories_and_ays` |
| **Sec 80D** Health Insurance & Medical Exp | Previously applied taxpayer age alone as a single lump cap across `sec_80d_health`, missing independent Self vs Parents buckets, preventive checkup ₹5,000 aggregate cap, senior medical expenditure conditions, and cash disqualification | Added granular buckets (`sec_80d_self_family`, `sec_80d_parents`, `sec_80d_preventive_checkup`, `sec_80d_medical_exp_senior_self`, `sec_80d_medical_exp_senior_parents`, `self_or_spouse_senior_citizen`, `parents_senior_citizen`, insurance flags, `sec_80d_paid_in_cash`) via `_compute_80d_eligible`: Self cap **₹25k / ₹50k (age >=60)** + Parents cap **₹25k / ₹50k (senior parents)**, combined **₹5,000 preventive health checkup** sub-limit (only part allowed in cash), and medical expenditure allowed solely for senior citizens without health insurance | Sec 80D(2), 80D(2A), CBDT Schedule 80D rules; `test_task1_section_80d_independent_buckets_medical_exp_preventive_and_cash` |
| **Surcharge Cap on Dividend Income (>₹2 Cr)** | Capped STCG/LTCG surcharge at 15%, but left **Dividend income** subject to 25%/37% surcharge slabs above ₹2 Cr | Added `_compute_dividend_capped_tax` alongside capital-gains surcharge segregation so surcharge on tax attributable to Dividends (plus Sec 111A/112/112A CG) never exceeds **15%** even when TI exceeds ₹2 Cr (`₹16,20,000` instead of uncapped `₹17,70,000` on ₹2.5 Cr) | Sec 115BAC / Finance Act 2022–2025 Proviso to Surcharge on Dividend & CG; `test_task1_dividend_surcharge_cap_family_pension_80u_and_sec89` |
| **Sec 57(iia)** Family Pension Deduction | No explicit Family Pension deduction ceiling wired across regimes/AYs | Added `family_pension_income` and `_compute_family_pension_deduction`: `min(1/3, ₹25,000)` under AY 2025-26/2026-27 **New Regime**, and `min(1/3, ₹15,000)` under **Old Regime** (and AY 2024-25 New) | Sec 57(iia) as amended by Finance (No. 2) Act 2024; `test_task1_dividend_surcharge_cap_family_pension_80u_and_sec89` |
| **Sec 80U** Disability Deduction | Marked `"UNSUPPORTED"` in preparation service and omitted from computation/payload | Implemented `_compute_80u_eligible` (**₹75,000** general / **₹1,25,000** severe, Old Regime only; ₹0 under New Regime) | Sec 80U; `test_task1_dividend_surcharge_cap_family_pension_80u_and_sec89` & `test_task2...` |
| **Sec 89(1)** Salary Arrears Relief | Present only as placeholder schema field without subtraction after Cess | Added `relief_us_89` applied **after 4% Health & Education Cess** (`tax_after_relief_89 = max(0, total_tax_liability - relief_us_89)`) prior to 234A/234B/234C computation | Sec 89(1), ITR-1 `ITR1_TaxComputation.Section89`; `test_task1_...` |
| **Sec 288A & Sec 288B Rounding / Field Typo** | Fixed field assignment typo (`rounded_base_tax_liability` lookup) and verified Sec 288A total-income & Sec 288B final payable/refund rounding to nearest ₹10 | Corrected `_round_sec_288b` usage & field mapping on `TaxComputationResult` | Sec 288A, Sec 288B |
| **HP Loss Set-off, 87A Marginal Relief, Cess, 234A/B/C/F** | Verified existing behavior against boundary cases | Confirmed: Old HP loss capped at ₹2,00,000 u/s 71(3A); New HP self-occupied loss disallowed u/s 115BAC(2); AY 2026-27 New Regime 87A rebate up to ₹60,000 for TI <= ₹12,00,000 + marginal relief above ₹12,00,000 (e.g. TI ₹12,10,000 -> tax capped at ₹10,000 + ₹400 cess = ₹10,400); 4% Cess; Sec 234A/B/C/234F (₹1,000 TI <= ₹5L else ₹5,000) | Verified in `test_task3_ten_synthetic_scenarios_comparison_table` |

---

## 3. Task 2 — Completed AY 2026-27 ITR-1 Official Scope & Schema Mapping

Upgraded [official_schema_validator.py](file:///D:/projects/ca%20Bharat/backend/app/services/official_schema_validator.py), [itr_preparation_service.py](file:///D:/projects/ca%20Bharat/backend/app/services/itr_preparation_service.py), and [itr_support_matrix.py](file:///D:/projects/ca%20Bharat/backend/app/registry/itr_support_matrix.py):

- **Implemented & Schema-Validated Official Paths (CBDT AY 2026-27 Draft-04 `ITR-1_2026_Main_V1.1.json`)**:
  - `PersonalInfo.EmployerCategory` (`CGOV` / `SGOV` / `PSU` / `OTH` / `PE`..`NA`)
  - `ITR1_IncomeDeductions.DeductUndChapVIA.Section80CCDEmployer`
  - `ITR1_IncomeDeductions.DeductUndChapVIA.Section80TTB` (seniors >=60) vs `Section80TTA` (<60), cleanly gated to 0 when New Regime applies
  - `ITR1_IncomeDeductions.DeductUndChapVIA.Section80U` + full `Schedule80U` (`NatureOfDisability` `"1"`/`"2"`, `DeductionAmount`)
  - `Schedule80D.Sec80DSelfFamSrCtznHealth` mapped for non-senior & senior self/parents combinations
  - `ITR1_TaxComputation.Section89`, `NetTaxLiability`, and `IntrstPay` (`IntrstPayUs234A`, `IntrstPayUs234B`, `IntrstPayUs234C`, `LateFilingFee234F`)
  - Fixed New Regime standard deduction (`DeductionUs16ia`) builder bug so `80CCD(2)` no longer inflates `DeductionUs16ia` in `OfficialCBDTPayloadBuilder`.
- **Safe Blocking Retained**: Taxpayers with income >₹50L, >1 house property, STCG / LTCG > ₹1.25L, business/profession income, foreign assets/income, or RNOR/NRI status continue to block ITR-1 export with explicit Rule 12 diagnostics. Unsupported sub-schedules (`Schedule 80DD / 80G / 80GGA / 80GGC / 80EE / 80EEA / 80EEB`) and manual Form 10E PDF attachment for Sec 89 remain explicitly tracked as unsupported in `ITR_SUPPORT_MATRIX`.

---

## 4. Task 3 — Official Utility Probe & 10-Scenario Statutory Comparison

### Official ITD Offline Utility Status (Honest Blocker Report)
- Checked local Windows workstation (`Downloads`, `where.exe java`, `Program Files\ITDe-Filing*`): **neither Java Runtime nor the official ITD Common Offline Utility is installed**.
- Probed `https://www.incometax.gov.in/iec/foportal/downloads/income-tax-returns` (downloads index HTML received: `155,999` bytes) and `https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1` (hit `httpx.ConnectTimeout: _ssl.c:1011: The handshake operation timed out`).
- **No ITD offline utility test numbers were fabricated**. Instead, independent statutory math was cross-checked directly against the bundled SHA-256 verified **CBDT AY 2026-27 ITR-1 Validation Rules (`V1.0`, 22 pages)** and **Official CBDT Draft-04 Schema (`ITR-1_2026_Main_V1.1.json`)**, saved at [scenario_comparison_10_cases.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09/scenario_comparison_10_cases.json).

### Observed 10-Scenario Comparison Matrix (AY 2026-27)

| Scenario | Recommended Regime | Rec. GTI (₹) | Rec. Deductions (₹) | Rec. Taxable Income (₹) | Total Tax + Cess (₹) | Prepaid Tax (₹) | Interest & Fee (₹) | Net Payable / Refund (₹) | Old vs New Note |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1. Govt Employee 20L (`CGOV`, 80CCD(2)=1.68L) | `NEW_REGIME_115BAC` | 20,00,000 | 2,43,000 | 17,57,000 | 1,57,456 | 1,50,000 | 0 | Payable **7,460** | Old payable `1,64,180` |
| 2. Private Employee 18L (`OTH`, 80CCD(2)=1.26L) | `NEW_REGIME_115BAC` | 18,00,000 | 2,01,000 | 15,99,000 | 1,24,644 | 1,40,000 | 0 | Refund **15,360** | Old payable `1,28,320` |
| 3. Pensioner 9L (`PE`, 80CCD(2) blocked) | `NEW_REGIME_115BAC` | 9,00,000 | 75,000 | 8,25,000 | 0 (87A: 22,500) | 0 | 0 | **0** | 80CCD(2)=0 enforced |
| 4. Senior Citizen 10L (Age 66, Bank Int ₹4L) | `NEW_REGIME_115BAC` | 10,00,000 | 75,000 | 9,25,000 | 0 (87A: 32,500) | 40,000 | 0 | Refund **40,000** | Old (TI 7L, 80TTB 50k) `12,000` payable |
| 5. Salary + Bank Interest (₹15L + ₹84k) | `NEW_REGIME_115BAC` | 15,84,000 | 75,000 | 15,09,000 | 1,10,604 | 1,10,000 | 0 | Payable **600** | Old payable `1,23,690` |
| 6. Eligible HP Loss (-₹2L) + Salary ₹16L | `NEW_REGIME_115BAC` | 16,00,000 | 75,000 | 15,25,000 | 1,13,100 | 1,00,000 | 0 | Payable **13,100** | Old GTI reduced to `14,00,000` (Payable `71,600`) |
| 7. Employer NPS Split (₹19L, Basic ₹10L, 14% New / 10% Old) | `NEW_REGIME_115BAC` | 19,00,000 | 2,15,000 | 16,85,000 | 1,42,480 | 1,30,000 | 0 | Payable **12,480** | Old 80CCD(2) capped at 10% (`1,00,000`) -> TI `16,00,000` |
| 8. Medical 80D Combined (Self + Senior Parents + Prev ₹6k) | `NEW_REGIME_115BAC` | 14,50,000 | 75,000 | 13,75,000 | 89,700 | 90,000 | 0 | Refund **300** | Old 80D strictly capped (`25k + 50k = 75k`), TI `11,75,000` |
| 9. Rebate 87A Marginal Relief Boundary (`TI = ₹12,10,000`) | `NEW_REGIME_115BAC` | 12,85,000 | 75,000 | 12,10,000 | 10,400 (87A relief: 51,500) | 15,000 | 0 | Refund **4,600** | Basic ₹61,500 capped to ₹10,000 + ₹400 cess |
| 10. Late Filing (`2026-10-15`) + Q4 Adv Tax (`20k`) | `NEW_REGIME_115BAC` | 17,75,000 | 75,000 | 17,00,000 | 1,45,600 | 1,00,000 | 12,671 | Payable **58,270** | Includes Sec 234A/B/C interest + ₹5,000 234F fee |

---

## 5. Task 4 & Task 5 — Extraction Reliability, OCR & Duplicate/Revision Guards

Tested across native PDFs, multi-page Form 26AS/AIS/TIS, borderless/aligned bank statements, salary slips, AES-256 encrypted PDFs, image-only & 90°-rotated scans on Windows (`WINDOWS_MEDIA_OCR` active for `en-GB`, `en-US`; Tesseract not installed), and corrupted payloads. Evidence recorded in [extraction_and_duplicate_matrix.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09/extraction_and_duplicate_matrix.json).

### Real Bugs Discovered & Fixed During Task 5 Testing
1. **Bank Statement Normalized Hash Collision (`duplicate_detector.py`)**: `compute_normalized_content_hash` appended `sub:{subtype}` first and then skipped `line_items`/`citations` when `parts` was non-empty, while also omitting `transactions` — causing different monthly bank statements to collide on hash and falsely trigger `LEVEL_2_NORMALIZED_CONTENT ("Possible duplicate")`. Fixed by tracking `has_financial_payload` separately and hashing `"transactions"`, `"tds_entries"`, `"earnings"`, and `"deductions"`.
2. **Overlapping Bank Statement Period Detection (`duplicate_detector.py`)**: Added Level 4b transaction-signature overlap detection (`date, credit, debit`) across non-superseded `BANK_STATEMENT` uploads for the same client/case (`overlap_rows_count`, surfaced as `LEVEL_4_FINANCIAL_EVENT` without auto-deleting).

### Observed Duplicate & Edge-Case Results

| Test Case | Measured Outcome | Evidence |
| --- | --- | --- |
| Windows OCR Engine Status | **PASS** (`WINDOWS_MEDIA_OCR`, `en-GB`/`en-US`) | `extraction_and_duplicate_matrix.json` |
| Image-Only Scan & 90°-Rotated Scan PDF | **PASS** (`PARSED` on both via local Windows OCR) | `extraction_and_duplicate_matrix.json` |
| Password-Protected AES-256 PDF | **PASS** (Blocked `password_required=True`, unlocked to `PARSED` with password) | `extraction_and_duplicate_matrix.json` |
| Renamed Identical File (`Level 1 SHA-256`) | **PASS** (`is_duplicate: true`, no income double counting) | `test_task4_and_5...` |
| Re-exported Identical Content (`Level 2 Normalized`) | **PASS** (`duplicate_of_doc_id` populated) | `test_task4_and_5...` |
| Revised Form 16 / Corrected 26AS (`Level 3 Identity + Diff`) | **PASS** (`duplicate_label: "Revised document"`, prior superseded on approval, downstream approvals invalidated) | `test_task4_and_5...`, `test_phase8_failure_recovery_and_security.py` |
| Overlapping Bank Statement Periods (`Level 4b`) | **PASS** (`LEVEL_4_FINANCIAL_EVENT` flagged cleanly after hash fix) | `level4_overlapping_bank_statement_caught: true` |
| Wrong Customer PAN & Wrong AY (`Cross-PAN / AY Guard`) | **PASS** (`pan_mismatch: true`, `ay_mismatch: true`) | `test_task4_and_5...` |
| Corrupted PDF (`%%CORRUPTED_BYTES_000`) | **PASS** (Handled safely without crash; clean re-upload succeeds) | `test_task4_and_5...` |
| Multi-Layout Sample Suite (Form 16, 16A, 26AS, AIS/TIS, Slips, GST) | **PASS** (100% pass across Phase 01–09 suites; every extracted value retains citation provenance) | Full 156-test suite + `phase8_layout_accuracy.json` |
| **Known Gap: Cross-Format Invoice Duplicate (PDF vs `.xlsx`)** | **OPEN GAP (`false` measured in `test_task4_and_5`)** | `StructuredDocumentExtractor.extract_xlsx` stores row values inside `line_items` dicts rather than lifting single-invoice `invoice_number` to top-level dict, so PDF-vs-XLSX invoice matching did not trigger Level 3 automatically (`pdf_excel_invoice_duplicate_caught: false`). |

---

## 6. Task 6 — Customer Archive, Restore & Partner-Guarded Permanent Delete

Implemented full real-practice customer lifecycle controls across [models.py](file:///D:/projects/ca%20Bharat/backend/app/db/models.py), [migrations.py](file:///D:/projects/ca%20Bharat/backend/app/db/migrations.py) (`013_phase9_client_archive`), [routes_clients.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_clients.py), [tenant_resolver.py](file:///D:/projects/ca%20Bharat/backend/app/services/tenant_resolver.py), [client_models.py](file:///D:/projects/ca%20Bharat/backend/app/models/client_models.py), [documentMapper.js](file:///D:/projects/ca%20Bharat/src/utils/documentMapper.js), [AppContext.jsx](file:///D:/projects/ca%20Bharat/src/context/AppContext.jsx), and [FirmClientsModule.jsx](file:///D:/projects/ca%20Bharat/src/components/modules/firm-clients/FirmClientsModule.jsx):

- **Safe Archive / Restore**: `POST /api/clients/{id}/archive` marks `is_archived=True`, disables linked portal logins without touching documents or computations, hides from default `GET /api/clients`, and logs `CLIENT_ARCHIVED`. `POST /api/clients/{id}/restore` restores active status & portal logins and logs `CLIENT_RESTORED`. Live browser check also caught and fixed a frontend hydration omission (`mergeBackendClientsAndCases` in `documentMapper.js` was dropping `is_archived`), verified afterwards on `GET /api/clients?include_archived=true` with `Restore Taxpayer` functioning cleanly. (Minor remaining polish: row table in `FirmClientsModule.jsx` shows `Restore Taxpayer` in the menu under `Showing Archived`, without an inline `"Archived"` pill badge on the row itself.)
- **Permanent Purge Safeguards (`DELETE /api/clients/{id}`)**:
  1. **Partner-Only Authorization**: `CA_STAFF` and `CLIENT` receive `403 Forbidden`.
  2. **Impact Preview**: `GET /api/clients/{id}/deletion-impact` surfaces exact counts of uploaded documents, generated files, tax runs, Legal Hold docs, filed/verified returns, and storage path.
  3. **Legal Hold Lock**: Any document with `legal_hold=True` blocks deletion with `423 Locked`.
  4. **Mandatory Confirmation & Statutory Retention Guard**: Omitting `confirm_permanent_delete=true` when files/runs exist returns `409 Conflict`; externally submitted/verified ITRs require `force_purge_filed=true`.
  5. **Atomic Rollback Before Disk Unlink**: SQLite cascade deletion commits **first** (`db.rollback()` on any SQL fault leaves disk files 100% intact, verified via mocked `Session.commit` fault in `test_task6`); disk purge only executes after commit succeeds, using `secure_delete_file` and preserving `CLIENT_PERMANENTLY_DELETED` in `audit_logs`.
- **Historical Backups Note**: Permanent deletion erases active SQLite rows and the live customer folder; previously exported offline encrypted `.cabak` backup archives remain independent snapshots under CA firm custody and are not automatically mutated.

---

## 7. Task 7 & Task 8 — Local Production Security & Clean Windows Setup

- **Local-Only Posture & Network Binding**: [Start_CA_Bharat_AI.bat](file:///D:/projects/ca%20Bharat/installer/Start_CA_Bharat_AI.bat) binds Uvicorn to `127.0.0.1:8000` and Vite to `127.0.0.1:5173` (no public `0.0.0.0` exposure). `hybrid_extractor.py` hard-blocks Gemini/Groq calls whenever `LOCAL_ONLY_MODE=true` or `DISABLE_EXTERNAL_AI=true` (`verified` across `backend/` & `src/`). `git ls-files` confirmed zero tracked `.db`, `.env`, `.pem`, or key files.
- **Client Portal & Upload Links in Local-Only Mode**: Portal `/portal` and `/upload-link/{token}` (SHA-256 `token_hash` gated) work locally via `localhost:5173` for in-office desk workflows without exposing the CA laptop externally; remote client self-upload requires a separately approved reverse-proxy/TLS architecture and is intentionally disabled in default local-only mode.
- **Encryption, Backup & Isolated Restore**: `DOCUMENT_ENCRYPTION_KEY` (Vault `.enc` files) and `BACKUP_ENCRYPTION_KEY` (Fernet `.cabak` archives) enforce strict key separation (`storage_service.py` line 295). `test_task7_and_8` confirmed encrypted upload (`storage_encrypted=True`), encrypted backup export (`X-Backup-Archive-Encrypted: true`), and isolated restore of **43 files** into a fresh SQLite DB & directory without touching the live database.
- **Windows Installer (`Setup_CA_Bharat_AI.ps1`)**: Executed non-interactively (`-NonInteractive -SkipPipInstall -DataRoot <isolated_temp>`) via `powershell`: exited cleanly (`0`), created `database`, `backups`, `exports`, `firms`, `logs`, generated a 64-hex-char CSPRNG `SESSION_SECRET_KEY`, enabled `STRICT_PRODUCTION_SECURITY=true`, `LOCAL_ONLY_MODE=true`, `DISABLE_EXTERNAL_AI=true`, and verified SQLite schema + Windows Media OCR initialization ([security_and_install_check.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09/security_and_install_check.json)). Note: running a full clean-VM Windows installation on a separate clean OS without Python preinstalled remains **pending** (tested via isolated data root on the workstation Python environment with `-SkipPipInstall`).

---

## 8. Task 9 — Remaining ITR Development Roadmap (ITR-2..7 & Tax Year 2026-27)

Prioritized engineering roadmap after verified `ITR-1` scope (**Priority Order: `ITR-4 -> ITR-2 -> ITR-3 -> ITR-5 -> ITR-6 -> ITR-7 -> Tax Year 2026-27 (Income-tax Act, 2025)`**):

| Priority | Form / Regime | Current Status (`itr_support_matrix.py`) | Missing Calculations, Official Schemas, Validation & Source Docs |
| --- | --- | --- | --- |
| **1 (Next)** | **ITR-4 (Sugam)** | Eligibility + Sec 44AD (6%/8% floor) / 44ADA (50% floor) calculations implemented; `ELIGIBILITY_AND_PARTIAL_PREVIEW_ONLY` | Build full Official CBDT `ScheduleBP` (`PersumptiveInc44AD`, `PersumptiveInc44ADA`, `PersumptiveInc44AE` up to 10 vehicles + goods carriage table), E-Filing JSON generator & Draft-04 validation rules for AY 2026-27; GST GSTR-1/3B turnover cross-tie; Financial Particulars (`FinPerticularsOfPresumptiveInc`: Sundry Debtors/Creditors/Stock/Cash) |
| **2** | **ITR-2** | Eligibility routing (`>₹50L`, `>1 HP`, CG, Agri >₹5k, NRI/RNOR) only; calculations & JSON `False` | Implement multiple house properties (`ScheduleHP` let-out & deemed let-out + sec 24(b)/71(3A) cap), scrip-wise `Schedule CG` (`111A`, `112A` grandfathering, `112` indexation/new 12.5% rules post-23-Jul-2024), `Schedule VDA` (30% u/s 115BBH + 194S), `Schedule FA` (foreign assets), `Schedule FSI/TR`, `Schedule AL` (`>₹50L`/`>₹1Cr`), Broker Capital Gains parser integration into canonical schedules, full Official Draft-04 ITR-2 JSON builder & validation |
| **3** | **ITR-3** | Eligibility + P&L summary calculations; Official JSON `False` | `Part A-BS` Balance Sheet & `Part A-PL` Trading/P&L Account, `Schedule DPM/DOA/DEP` (Depreciation u/s 32), `Schedule OI`, `Schedule UD` unabsorbed depreciation & `Schedule BFLA/CFL` loss carry-forward, `Sec 44AB` tax audit trigger + Form 3CD attachment metadata, GST & Tally/Busy Trial Balance ingestion, Official ITR-3 Draft-04 JSON |
| **4** | **ITR-5** | `UNSUPPORTED` (Eligibility only) | Partnership Firm / LLP / AOP / BOI computation: Sec 40(b) Partner Remuneration ceiling & 12% Partner Interest deduction, flat 30% tax + surcharge (>₹1 Cr 12%) + `AMT u/s 115JC`, Partner Share Schedule, ITR-5 schema |
| **5** | **ITR-6** | `UNSUPPORTED_PREVIEW_ONLY` | Corporate P&L/BS ingestion exists as preview only; need Sec 115BAA (22%), Sec 115BAB, regular 25%/30% domestic corporate rates, `MAT u/s 115JB`, `Schedule ICDS`, `Schedule SH-1/SH-2` shareholding, `Schedule DDT/Dividend`, MCA/AOC-4/Audit mapping, ITR-6 schema |
| **6** | **ITR-7** | `UNSUPPORTED` | Sec 11/12A/10(23C) 85% application & Form 9A/10 accumulation computation, anonymous donations u/s 115BBC, Form 10B / 10BB audit data ingestion, ITR-7 schema |
| **Parallel / FY 26-27** | **Tax Year 2026-27 (`2025_TY2026_27`)** | Explicitly separated & fail-closed in [statutory_versions.py](file:///D:/projects/ca%20Bharat/backend/app/registry/statutory_versions.py) | Under `Income-tax Act, 2025` (effective 01 Apr 2026), replace legacy section mappings with 2025 Act section numbers, integrate notified CBDT "Tax Year" return forms/JSON schemas/rules once published (never reuse AY 2026-27 1961 Act schemas) |

---

## 9. Updated ITR Support Matrix & Final Honest Classification

- **ITR-1 (Sahaj)**: `SUPPORTED_FOR_LOCAL_PREP_WITH_CA_REVIEW` (AY 2024-25, AY 2025-26, AY 2026-27) — 542-field inventory tracked, statutory engine audited, Draft-04 validated locally, Partner sign-off & Legal Hold gates active.
- **ITR-2, ITR-3, ITR-4**: `ELIGIBILITY_AND_PARTIAL_PREVIEW_ONLY` (blocked from filing JSON export).
- **ITR-5, ITR-6, ITR-7**: `UNSUPPORTED` / `UNSUPPORTED_PREVIEW_ONLY` (explicitly blocked).
- **Tax Year 2026-27 (`2025_TY2026_27`)**: `UNSUPPORTED_SEPARATE_STATUTE_BLOCKED`.

**Overall Release Readiness Classification**:
- **Core ITR-1 Local CA Practice Workflow**: **Ready for Controlled Real CA Pilot Use** (offline desktop deployment via `Setup_CA_Bharat_AI.ps1` / `Start_CA_Bharat_AI.bat`, subject to Partner review and external ITD Offline Utility verification once Java/ITD utility is installed on the target practice PC, and keeping in mind the two documented open gaps: cross-format PDF-vs-XLSX single-invoice duplicate matching and inline `Archived` pill badge styling).
- **Multi-Form Practice Suite (`ITR-2` through `ITR-7`)**: **Not Production Ready for E-Filing** (eligibility routing & preview calculations only; safe fail-closed blockers active).

---

## 10. Synthetic Evidence Files & Key Artifacts

- [scenario_comparison_10_cases.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09/scenario_comparison_10_cases.json) — Independent 10-scenario AY 2026-27 computation output & explicit ITD offline utility flag
- [extraction_and_duplicate_matrix.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09/extraction_and_duplicate_matrix.json) — Measured Windows OCR, AES-256 PDF, 4-level duplicate, cross-PAN/AY, and PDF-vs-XLSX invoice outcomes
- [security_and_install_check.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09/security_and_install_check.json) — Fernet encryption-at-rest, backup/restore (`43` files), and Windows installer verification
- [test_phase9_statutory_and_hardening.py](file:///D:/projects/ca%20Bharat/backend/tests/test_phase9_statutory_and_hardening.py) — Dedicated Phase 09 automated verification suite (`8 passed`)
