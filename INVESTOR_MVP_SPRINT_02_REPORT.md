# CA Bharat AI — Investor MVP Sprint 02 Engineering & QA Report
## Complete ITR Preparation Studio, Financial Accuracy Verification and Investor Experience

**Assessment Period Target:** AY 2026-27 (FY 2025-26)  
**Repository / Workspace:** `d:\projects\ca Bharat`  
**Deliverable Scope:** Complete 3-Panel ITR Preparation Studio, Full-Width Complete Form Preparation Mode, 13-Section CA Preparation PDF, 26-Sheet Excel Workpaper Parity, Multi-Customer Accuracy Verification, Structured Discrepancy Review & Engine 2 Insights, and Investor Demo Sandbox Experience.

---

## 1. Honest Capability Classification

| Capability | Status | Evidence & Notes |
|---|---|---|
| 4-Customer End-to-End Financial Extraction, Deduplication & Tax Verification | **IMPLEMENTED AND TESTED** | Verified initial vs follow-up vs CA resolution parity across `01_salary`, `02_shopkeeper`, `03_company`, and `04_student` against live backend parsers, CSV/XLSX deduplication, reconciliation engine, and tax calculator. |
| Official AY 2026-27 ITR Field Mapping Registry & Explicit State Machine (`EXTRACTED`, `CALCULATED`, `CA_CONFIRMED`, `MISSING`, `NEEDS_REVIEW`, `MANUAL_INPUT_REQUIRED`, `NOT_APPLICABLE`, `UNSUPPORTED`, genuine `0`) | **IMPLEMENTED AND TESTED** | `itr_schedule_registry.py`, `canonical_models.py`, and `canonical_service.py` expose `official_reference_doc`, `official_reference_page`, `official_validation_rules_url`, schedule completeness %, and non-inflated `applicable_fields` denominators. |
| Upgraded 3-Panel ITR Preparation Studio (`WorkbenchSourceViewer`, `ITRWorkbenchPanel`, `WorkbenchOfficialFormPanel`) | **IMPLEMENTED AND TESTED** | Bidirectional click synchronization (`Official Panel <-> Center Schedule <-> Left Source Viewer`), PDF & table zoom controls (`ZoomOut`, `100%` Reset, `ZoomIn`), coordinate bbox & spreadsheet row highlights, and live cross-panel refresh on CA correction/verify. |
| Full-Width Complete Form Preparation Mode (`CompleteFormPreparationMode.jsx`) | **IMPLEMENTED AND TESTED** | Dedicated portal-entry mode in official schedule hierarchy order with readiness bar, Search, Filters (`All Fields`, `Incomplete / Manual`, `Review Required`, `Unsupported`, `Prepared Only`), `Expand All / Collapse All`, `Next Incomplete Field` jump, Copy value, Proof jump, and manual Income Tax Portal link (`https://www.incometax.gov.in/iec/foportal/`). |
| 13-Section Final CA ITR Preparation PDF (`prep_pdf_generator.py`) | **IMPLEMENTED AND TESTED** | Generates paginated multi-page PDF dossiers (10–13 pages across demo cases) with Sections 1–13, `DEMO DATA — NOT FOR FILING` top band & diagonal watermark on synthetic cases, wrapped ReportLab table cells, and `Page X of Y` footers. |
| 26-Sheet Excel Workpaper Parity (`excel_sprint01_sheets.py`, `routes_export.py`, `document_validation.py`) | **IMPLEMENTED AND TESTED** | Populates `Extracted Financial Data` from non-duplicate parsed PDF/CSV/XLSX line items, fixes `Reconciliation` resolved status/action & `discrepancy_category` parity, preserves live Excel `=` formulas across 10 sheets, and links all 5 income heads in `Executive Summary`. |
| Financial Review Center & Engine 2 Insights (`TaxReconciliationModule.jsx`, `DiscrepancyResolutionModal.jsx`, `InsightsDeliveryModule.jsx`, `insightsHelper.js`) | **IMPLEMENTED AND TESTED** | Structured discrepancy category badges, Before-vs-After Reconciliation impact summary strip, customer-tailored chart data, and explicit `Draft Insights (Pre-Approval)` vs `CA-Approved Insights ✓` badge. |
| Investor Demo Sandbox Launcher & Multi-Firm SQLite Isolation (`FirmClientsModule.jsx`, `migrations.py`) | **IMPLEMENTED AND TESTED** | 4 Scenario Showcase cards with customer type, complexity, objective, and navigation; Migration `010_fix_sqlite_taxpayer_pan_index` fixes legacy SQLite global `pan` unique index so multiple firms can bootstrap `DEMO-01..04` concurrently while `/api/clients` keeps strict 10-char PAN regex validation. |
| Corporate ITR-6 Statutory Tax Liability Computation & Official Schema Export | **PARTIALLY IMPLEMENTED (INTENTIONAL GUARDRAIL)** | `03_company` (`ITR-6`) extracts P&L, Balance Sheet, GST Summary, and Invoice Register (`₹86,50,000` revenue, `₹15,50,000` PBT, `₹61,50,000` assets), while Section 32 Tax Depreciation, MAT u/s 115JB, Section 115BAA/115BAB regime, and final corporate tax liability remain `UNSUPPORTED` for manual CA computation. Official ITR-5/6/7 JSON export remains blocked. |
| Direct ERI Portal Filing / Automated Portal Login | **NOT IMPLEMENTED (INTENTIONALLY DISABLED)** | Manual handoff to `https://www.incometax.gov.in/iec/foportal/` only; Type-2 ERI submission and credentialed portal login remain disabled by regulatory guardrails. |

---

## 2. Four-Customer Financial Accuracy Verification (Before vs After CA Resolution)

Verified locally via [generate_sprint02_evidence.py](file:///C:/Users/OM/.gemini/antigravity/brain/d384a324-7445-4960-a2ec-686080346705/scratch/generate_sprint02_evidence.py) and persisted in [expected_vs_actual_verification.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_02/expected_vs_actual_verification.md) and [before_after_reconciliation_tables.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_02/before_after_reconciliation_tables.md).

### 2.1 Financial Summary Across Initial vs Resolved Stages

| Case | Taxpayer | ITR Form | Stage | Primary Income / Revenue | Expenses / Book Profit | Other / HP Net | Assets (BS) | TDS Credit | Recommended New Tax | Old Tax |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `01_salary` | Rahul Sharma | `ITR-1 (Sahaj)` | Before Follow-Up | ₹9,60,000 | — | ₹0 | — | ₹46,000 | ₹0 | — |
| `01_salary` | Rahul Sharma | `ITR-1 (Sahaj)` | After CA Resolution | **₹9,60,000** | — | ₹0 | — | **₹48,000** | ₹0 | ₹98,280 |
| `02_shopkeeper` | Amit Patil | `ITR-3` | Before Follow-Up | ₹42,00,000 | ₹31,00,000 / ₹11,00,000 | HP Pending / ₹18,000 OS | — | ₹0 | ₹45,760 | — |
| `02_shopkeeper` | Amit Patil | `ITR-3` | After CA Resolution | **₹42,00,000** | **₹31,00,000 / ₹11,00,000** | **₹1,17,600 HP / ₹18,000 OS** | — | ₹0 | **₹37,024** | ₹1,87,387 |
| `03_company` | Apex Technologies Demo Pvt. Ltd. | `ITR-6` | Before Follow-Up | ₹85,00,000 | ₹71,00,000 / ₹14,00,000 | ₹0 | ₹60,00,000 | Pending | Pending (`None`) | Pending |
| `03_company` | Apex Technologies Demo Pvt. Ltd. | `ITR-6` | After CA Resolution | **₹86,50,000** | **₹71,00,000 / ₹15,50,000** | ₹0 | **₹61,50,000** | Pending | **UNSUPPORTED** | **UNSUPPORTED** |
| `04_student` | Rohan Deshmukh | `ITR-3` | Before Follow-Up | ₹3,00,000 | ₹0 / — | ₹8,000 OS | — | ₹0 | ₹0 | — |
| `04_student` | Rohan Deshmukh | `ITR-3` | After CA Resolution | **₹3,20,000** | ₹0 / — | **₹8,000 OS** | — | ₹0 | ₹0 | ₹0 |

### 2.2 Multi-Source Reconciliation Before vs After Resolution

| Case | Row ID | Discrepancy Category | Source A (Before) | Source B | Diff (B-A) | After Adopted Value | Final Status |
|---|---|---|---:|---:|---:|---:|---|
| `01_salary` | `row-tds-192` | `Tax credit mismatch` | ₹48,000 | ₹46,000 | -₹2,000 | ₹48,000 | `RESOLVED` |
| `02_shopkeeper` | `row-shop-interest` | `Potential missing income` | ₹12,000 | ₹18,000 | +₹6,000 | ₹18,000 | `RESOLVED` |
| `02_shopkeeper` | `row-shop-bank-credits` | `Non-income transaction` | ₹42,00,000 | ₹42,68,000 | +₹68,000 | ₹42,00,000 (Loan ₹50k & Int ₹18k excluded) | `RESOLVED` |
| `02_shopkeeper` | `row-shop-municipal-tax` | `Missing supporting evidence` | `None` (not ₹0) | `None` | `None` | ₹12,000 | `RESOLVED` |
| `03_company` | `row-company-revenue` | `Unrecorded business invoice` | ₹85,00,000 | ₹86,50,000 | +₹1,50,000 | ₹86,50,000 (INV-150 posted to Rev & Recv) | `RESOLVED` |
| `04_student` | `row-student-receipts` | `Potential missing income` | ₹3,00,000 | ₹3,20,000 | +₹20,000 | ₹3,20,000 | `RESOLVED` |
| `04_student` | `row-student-bank-credits` | `Non-income transaction` | ₹3,20,000 | ₹3,48,000 | +₹28,000 | ₹3,20,000 (Family ₹20k & Int ₹8k separated) | `RESOLVED` |

---

## 3. Official ITR Registry & Preparation Studio Field Coverage

Captured in [itr_field_coverage_matrix.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_02/itr_field_coverage_matrix.md) and [unsupported_and_missing_fields_report.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_02/unsupported_and_missing_fields_report.md):

| Case | Form | Total Fields | Applicable Fields | Populated (`EXTRACTED`/`CALCULATED`/`CA_CONFIRMED`) | `MISSING` | `MANUAL_INPUT_REQUIRED` | `UNSUPPORTED` | `NOT_APPLICABLE` | Applicable Completeness % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `01_salary` | `ITR-1 (Sahaj)` | 54 | 54 | 46 | 6 | 2 | 0 | 0 | **85.2%** |
| `02_shopkeeper` | `ITR-3` | 74 | 66 | 51 | 10 | 5 | 0 | 8 | **77.3%** |
| `03_company` | `ITR-6` | 67 | 57 | 49 | 6 | 2 | 10 | 0 | **86.0%** (excludes 10 `UNSUPPORTED` corporate tax items) |
| `04_student` | `ITR-3` | 74 | 66 | 50 | 11 | 5 | 0 | 8 | **75.8%** |

---

## 4. PDF & Excel Workpaper Upgrades Verified

- **13-Section CA Preparation PDF (`prep_pdf_generator.py`):**
  1. Cover Page & Taxpayer Summary
  2. Assessment Year, Official CBDT Schema & ITR Form Determination
  3. Source Document Checklist & Integrity Verification
  4. Financial Extraction Summary Across Uploaded Formats
  5. Income, Business Operations, Balance Sheet & Deduction Summary
  6. Automated Financial Validation Findings
  7. Reconciliation Review: Resolved & Unresolved Discrepancies (Before vs After)
  8. Statutory Tax Computation & Regime Comparison Summary
  9. Applicable Official ITR Schedule Readiness Overview
  10. Field-by-Field ITR Preparation Schedule Sheet (Portal Entry Guide)
  11. Mandatory Missing Information, Manual Inputs & Client Action Items
  12. Supporting Source Evidence & Field Lineage Citations (excludes `NOT_APPLICABLE` / `UNSUPPORTED` clutter)
  13. CA Corrections, Resolutions & Partner Sign-Off Audit Trail (prioritizes actual `CA_CORRECTED` / `CA_VERIFIED` / reconciliation resolutions)
  - Verified PDF page counts & synthetic demo compliance banners: `01_salary` (10 pages), `02_shopkeeper` (13 pages), `03_company` (13 pages), `04_student` (13 pages), all stamped `DEMO DATA — NOT FOR FILING` and `Page X of Y`.

- **26-Sheet Excel Workpaper Fixes (`document_validation.py`, `routes_export.py`, `excel_sprint01_sheets.py`):**
  - Fixed empty `Extracted Financial Data`, `Business Revenue`, and `Business Expenses` sheets caused by missing `line_items` in `resolve_client_documents_for_engine` (now outputs 20–34 deduplicated extracted line items per case without double-counting duplicate XLSX or summary P&L subtotals).
  - Fixed `Reconciliation` and `Executive Summary` mismatch where Pydantic `is_resolved` / `resolution_action` fields were ignored due to legacy `is_accepted` lookups (`Pending Reconciliation Items` now matches `0` cleanly when all variances are resolved).
  - Added `House Property`, `Other Income`, and `Manual Input / Unsupported` KPIs to `Executive Summary` with live Excel `=` formulas across 10 formula sheets per workbook.

---

## 5. Automated & Live Browser Verification Results

### 5.1 Automated Test Suites & Build (Run After Final Code Edit)
1. **Backend Pytest (`$env:PYTHONPATH="backend"; python -m pytest backend/tests -q --tb=short`)**: **101 passed**, 0 failed (in 66.03s), including new Sprint 02 suite [test_investor_mvp_sprint02.py](file:///d:/projects/ca%20Bharat/backend/tests/test_investor_mvp_sprint02.py).
2. **Frontend Vitest (`npx vitest run --reporter=dot`)**: **12 passed (12)** files, **36 passed (36)** tests (in 11.89s), including new Sprint 02 suite [Sprint02StudioAndReview.test.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/__tests__/Sprint02StudioAndReview.test.jsx).
3. **Production Build (`npm run build`)**: `vite v8.1.0`, **579 modules transformed**, built cleanly in `451ms`.

### 5.2 Live Browser End-to-End QA (`http://localhost:5173`)
1. **Initial Full 4-Journey Browser QA Pass (Identified & Fixed Real Bugs):**
   - Verified registration, Demo Sandbox isolation, 4 customer journeys, 3-panel Studio zoom/sync, Complete Form Mode, downloads, Insights, 1280x800 zero horizontal overflow, and reload persistence.
   - Caught 4 real defects:
     1. `FirmClientsModule.jsx`: `ReferenceError: navigate is not defined` on Scenario Card `"Open in Document Vault"` click (fixed by importing & calling `useNavigate`).
     2. `DiscrepancyResolutionModal.jsx`: `"Classify Non-Revenue / Exclude (Loan / Family)"` sent `CLASSIFY_NON_REVENUE` causing `HTTP 422` (fixed to `CLASSIFY_TRANSACTION`).
     3. `DocumentIntelligenceModule.jsx` & `AppContext.jsx`: `ensureClientSynced` & `resolveEffectiveCaseId` bypassed `activeClient.activeCaseId` and occasionally emitted stale `-ay2026` case IDs when transitioning directly from Document Vault (fixed precedence & state reset on client switch).
     4. `CompleteFormPreparationMode.jsx`: Search + `Next Incomplete Field` + Filter bar slightly overlapped at `1440x900` (fixed responsive `flex-wrap` + `xl:flex-row`).
2. **Post-Fix Live Browser Re-Verification Pass:**
   - Re-tested all 4 fixed workflows at `1440x900` against running FastAPI (`uvicorn` port 8000) + Vite (`port 5173`).
   - Result: **0 console errors**, **0 page errors**, **0 HTTP >= 400 failures**, **0 layout overlaps (`overlapCount: 0`)**.
   - Host-verified screenshots archived under [screenshots](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_02/screenshots/):
     - [final_step_102_student_insights.png](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_02/screenshots/final_step_102_student_insights.png)
     - [final_step_125_complete_form_mode.png](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_02/screenshots/final_step_125_complete_form_mode.png)

---

## 6. Inventory of Modified & Created Files

### Backend
- [migrations.py](file:///d:/projects/ca%20Bharat/backend/app/db/migrations.py) — Added `010_fix_sqlite_taxpayer_pan_index` for multi-firm demo bootstrap isolation on existing SQLite databases.
- [itr_schedule_registry.py](file:///d:/projects/ca%20Bharat/backend/app/registry/itr_schedule_registry.py) — Added `official_reference_doc`, `official_reference_page`, and `manual_input_required` to `ScheduleFieldMapping`.
- [canonical_models.py](file:///d:/projects/ca%20Bharat/backend/app/models/canonical_models.py) — Enriched `CanonicalFieldResponse`, `WorkbenchScheduleView`, and `ITRWorkbenchResponse` with official ref metadata, `applicable_fields`, `manual_input_required_count`, `unsupported_fields_count`, and per-schedule readiness stats.
- [canonical_service.py](file:///d:/projects/ca%20Bharat/backend/app/services/canonical_service.py) — Implemented AY 2026-27 official CBDT schedule reference metadata, `MANUAL_INPUT_REQUIRED` state handling, explicit corporate `UNSUPPORTED` tax compute classification, and non-inflated `applicable_fields` completeness.
- [reconciliation_models.py](file:///d:/projects/ca%20Bharat/backend/app/models/reconciliation_models.py) & [reconciliation_engine.py](file:///d:/projects/ca%20Bharat/backend/app/engine/reconciliation_engine.py) & [routes_reconcile.py](file:///d:/projects/ca%20Bharat/backend/app/api/routes_reconcile.py) — Added structured `discrepancy_category` classification (`Tax credit mismatch`, `Potential missing income`, `Missing supporting evidence`, `Non-income transaction`, `Unrecorded business invoice`, etc.) and fixed `house_property.municipal_tax_paid` path mapping.
- [document_validation.py](file:///d:/projects/ca%20Bharat/backend/app/services/document_validation.py), [routes_export.py](file:///d:/projects/ca%20Bharat/backend/app/api/routes_export.py), [routes_workbench.py](file:///d:/projects/ca%20Bharat/backend/app/api/routes_workbench.py) — Emitted deduplicated normalized `line_items` for Excel sheets and passed document checklists + demo metadata to the 13-section CA Prep PDF generator.
- [prep_pdf_generator.py](file:///d:/projects/ca%20Bharat/backend/app/services/prep_pdf_generator.py) — Upgraded to complete 13-section ReportLab PDF dossier with `DEMO DATA — NOT FOR FILING` watermark & Page X of Y footers.
- [excel_sprint01_sheets.py](file:///d:/projects/ca%20Bharat/backend/app/services/excel_sprint01_sheets.py) — Fixed `is_resolved` / `resolution_action` status parity, added `discrepancy_category` & official reference metadata, and prioritized CA corrections over sync logs.
- [test_investor_mvp_sprint02.py](file:///d:/projects/ca%20Bharat/backend/tests/test_investor_mvp_sprint02.py) — Added Sprint 02 automated backend test suite.

### Frontend
- [WorkbenchSourceViewer.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/WorkbenchSourceViewer.jsx) — Added unified PDF & table zoom controls (`-`, `100%` Reset, `+`) and field-matched spreadsheet row highlighting.
- [WorkbenchOfficialFormPanel.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/WorkbenchOfficialFormPanel.jsx) — Added `MANUAL_INPUT_REQUIRED` styling, search bar, incomplete/review/unsupported filters, `Expand/Collapse`, `Next Open` jump, copy helpers, CBDT Validation Rules PDF link, and `Full Form` mode trigger.
- [CompleteFormPreparationMode.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/CompleteFormPreparationMode.jsx) — New full-width official ITR preparation view following official schedule hierarchy order with responsive toolbar, readiness progress bar, copy/proof/edit actions, and manual portal link.
- [ITRWorkbenchPanel.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/ITRWorkbenchPanel.jsx) — Integrated Complete Form Mode toggle, applicable-field completeness metrics, `MANUAL INPUT` display, and real-time selected field resync across all 3 panels on edit/verify.
- [TaxReconciliationModule.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/TaxReconciliationModule.jsx) & [DiscrepancyResolutionModal.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/DiscrepancyResolutionModal.jsx) & [documentMapper.js](file:///d:/projects/ca%20Bharat/src/utils/documentMapper.js) — Added `Before Review vs After CA Resolution` impact strip, structured `discrepancyCategory` badges, and fixed `CLASSIFY_TRANSACTION` modal action value.
- [InsightsDeliveryModule.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/insights-delivery/InsightsDeliveryModule.jsx) & [insightsHelper.js](file:///d:/projects/ca%20Bharat/src/utils/insightsHelper.js) — Added customer-tailored bar chart series and explicit `Draft Insights (Pre-Approval)` vs `CA-Approved Insights ✓` status pill.
- [FirmClientsModule.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/firm-clients/FirmClientsModule.jsx) & [AppContext.jsx](file:///d:/projects/ca%20Bharat/src/context/AppContext.jsx) & [DocumentIntelligenceModule.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/document-intelligence/DocumentIntelligenceModule.jsx) — Added 4 Investor Demo Scenario Cards, fixed `useNavigate`, and fixed `activeCaseId` / `activeAY` precedence across context sync and vault-to-reconciliation navigation.
- [Sprint02StudioAndReview.test.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/__tests__/Sprint02StudioAndReview.test.jsx) — Added Sprint 02 Vitest test coverage.

### Evidence Bundle
- `investor_demo_evidence/sprint_02/` contains all 4 `.xlsx` workbooks, all 4 `.pdf` reports, JSON + Markdown verification tables, ITR coverage matrix, unsupported/missing field report, and verified screenshots.
