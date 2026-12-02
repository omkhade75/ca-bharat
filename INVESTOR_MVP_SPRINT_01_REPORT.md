# CA Bharat AI — Investor MVP Sprint 01 Engineering & Verification Report

**Workspace:** `d:\projects\ca Bharat`  
**Scope:** Local implementation and end-to-end verification only (no commits, pushes, deployments, or live CBDT portal / Type-2 ERI submissions performed).  
**Report Basis:** Directly observed code changes, automated test runs, and live browser QA outputs in this session.

---

## 1. Executive Summary & Overall Readiness

Sprint 01 delivered an end-to-end Investor MVP across all four synthetic customer journeys (`01_salary`, `02_shopkeeper`, `03_company`, `04_student` in `demo_data/CA_Bharat_AI_Demo_Data`) on top of the existing Phase 1–4 platform, with strict separation between real firm records and synthetic demonstration identities.

### Final Automated Verification Snapshot
| Verification Gate | Command / Harness | Result Observed | Exit Code |
| :--- | :--- | :--- | :---: |
| **Backend Test Suite (Phases 1–4 + Sprint 01)** | `$env:PYTHONPATH="backend"; python -m pytest backend/tests -v --tb=short` | **98 passed, 0 failed, 0 skipped** (1 `fitz` deprecation warning) in 62.91s | `0` |
| **Frontend Test Suite** | `npx vitest run` | **11 test files passed (34/34 tests passed)** in 16.66s | `0` |
| **Frontend Production Build** | `npm run build` (`vite v8.1.0`) | **574 modules transformed**, `dist/` built in 650ms | `0` |
| **Live Browser E2E Verification** | Chrome/Playwright subagent on `http://localhost:5173` + `http://localhost:8000` | All 4 demo journeys, 3-panel Workbench, Module 4 Insights, Mission Control KPIs & reload persistence verified with **0 console errors / 0 HTTP >= 400 errors** | Pass |

---

## 2. Capability Status Classification

### IMPLEMENTED AND TESTED
1. **Isolated Investor Demo Sandbox (`/api/demo/*`) & PAN Guard Preservation**
   - `POST /api/clients` preserves the strict 10-character PAN regex (`^[A-Z]{5}[0-9]{4}[A-Z]{1}$`), rejecting synthetic IDs like `DEMO-01` with HTTP `422`.
   - `POST /api/demo/bootstrap`, `GET /api/demo/clients`, `POST /api/demo/reset`, `GET /api/demo/manifest`, and `GET /api/demo/sample-file` operate strictly on `is_synthetic_demo=True` profiles with zero pre-populated financials (`gross_total_income == 0.0` until documents are uploaded and extracted).
   - `qa_expected/` is excluded from `/api/demo/manifest` and blocked with HTTP `403` on `/api/demo/sample-file`.
   - Official CBDT JSON download (`GET /api/export/cbdt-json/{pan}?official=true` and `/api/filing/...`) blocks synthetic demo profiles with HTTP `403`.
   - Real CA Firm directories no longer blend offline `INITIAL_CLIENTS` sample data when signed in (`AppContext.jsx` uses empty initial state when an auth token is active and merges `localClients: []` / `localTaxCases: []`).
2. **Multi-Format Deterministic Document Extraction (`PDF`, `CSV`, `XLSX`, OCR Fallback)**
   - Extended `POST /api/documents/upload` and `StructuredDocumentExtractor` (`backend/app/parsers/structured_doc_extractor.py`) for tabular PDFs, `.csv`, `.xlsx`, and image fallback (`.png`/`.jpg`/`.jpeg` via `pytesseract` when `tesseract` binary is present, else `manual_review_required` flag without fabrication).
   - Deduplicated CSV/XLSX source ledgers via normalized content `ledger_fingerprint` (`sales_register.csv` == `sales_register.xlsx` at `₹42,00,000`; `bank_transactions.csv` == `bank_transactions.xlsx`).
   - Rejected malformed/unparseable CSVs with HTTP `422` and sanitized spreadsheet cells (`sanitize_excel_formula_injection`) against `=`, `+`, `-`, `@`, `\t`, `\r` prefixes in both preview metadata and exported Excel sheets.
   - **Verified via programmatic input mutation tests (`test_mutation_pdf_csv_xlsx_changes_extracted_and_tax_values`):** Modifying rupee amounts in `fitz` PDF (`960,000` -> `1,350,000` / TDS `48,000` -> `62,000`), CSV (`+250,000` -> `4,450,000`), and XLSX via `openpyxl` (`+300,000` -> `4,500,000`) dynamically updated extracted values and downstream tax computations.
3. **Financial Validation, Multi-Source Reconciliation & Missing-vs-Zero Fidelity**
   - `ReconciliationEngine` (`backend/app/engine/reconciliation_engine.py`) and `ReconciliationRow` (`backend/app/models/reconciliation_models.py`) compute signed differences (`signed_difference`), mirror `source_a_value` / `source_b_value`, and isolate AIS income-only rows (`tax_deducted == 0.0` in AIS does not corrupt TDS variance on `DEMO-01`).
   - Preserves `None` (`MISSING`) for unverified deductions such as shopkeeper municipal tax (`house_property.municipal_tax_paid is None`) until follow-up receipt evidence is uploaded and CA-resolved (`₹12,000` -> NAV `₹1,68,000` -> net HP income `₹1,17,600`).
4. **Canonical Tax Data, Corporate `ITR-6` Preview Guard & Deterministic Tax Engine**
   - Fixed `canonical_service.py` Sec `17(1)` salary aggregation so Form 16 Part B allowances (`gross_salary = 960,000`) are not truncated to basic salary (`720,000`), and populated top-level `computation_summary` metrics alongside nested structures.
   - Updated `/api/calculate/client/{client_id}` (`routes_calculate.py`, `tax_models.py`) and `documentMapper.js` so `COMPANY` (`ITR-6`) cases execute in **Corporate Preview Mode** (`is_corporate_preview=True`, `recommended_regime="CORPORATE_PENDING_CA_INPUT"`, `new_regime=None`, `old_regime=None`, no fake personal slab liabilities), while workbench schedules tag `ScheduleDEP.TaxDepreciation32` and `ScheduleMAT.BookProfit115JB` as `UNSUPPORTED`.
5. **19-Sheet Sprint 01 Excel Workpaper + 7 Preserved Legacy Sheets**
   - `excel_sprint01_sheets.py` + `excel_generator.py` build 19 structured Sprint 01 sheets (`Executive Summary`, `Customer Information`, `Document Register`, `Extracted Financial Data`, `Salary Income`, `House Property`, `Business Revenue`, `Business Expenses`, `Profit and Loss`, `Balance Sheet`, `Other Income`, `Deductions`, `Tax Credits and Payments`, `Tax Computation`, `Validation Findings`, `Reconciliation`, `ITR Field Mapping`, `Source Evidence`, `CA Corrections`) with live `=` Excel formulas, formula-injection escaping, frozen headers, and preserved 7 legacy sheets (`Taxpayer_Profile`, `Form_16_Salary_TDS`, `Form_26AS_Tax_Credits`, `AIS_TIS_Financials`, `3Way_Reconciliation`, `Tax_Computation`, `Audit_Trail`).
6. **3-Panel ITR Preparation Workbench & Final CA Preparation PDF**
   - `ITRWorkbenchPanel.jsx`, `WorkbenchSourceViewer.jsx`, and `WorkbenchOfficialFormPanel.jsx` render the toggleable 3-panel desktop layout (Source Preview + bbox citation highlighting / XLSX table viewer | Schedule Editor & Governance | Official ITR Field Reference with `ITR-6`, Copy actions, Portal link, and Excel/PDF actions).
   - `GET /api/workbench/cases/{case_id}/preparation-pdf` (`prep_pdf_generator.py`) generates a multi-section PDF watermarked `"INTERNAL CA PREPARATION REFERENCE — NOT AN OFFICIALLY FILED RETURN"`.
7. **Truthful Engine 2 Insights Dashboard & Navigation**
   - `insightsHelper.js` and `InsightsDeliveryModule.jsx` compute metrics strictly from backend canonical & reconciliation state without hardcoded multi-year projection multipliers or fake savings assumptions, and expose Module 4 in `Sidebar.jsx` (`/insights-delivery` and `/financial-insights` alias).

### PARTIALLY IMPLEMENTED
1. **Desktop OCR Image Extraction (`pytesseract` Binary Dependency):**
   - `StructuredDocumentExtractor.extract_image` invokes `pytesseract` when system `tesseract` executable is installed in `PATH`, and cleanly falls back to `manual_review_required` when absent. No native scanned-image test fixture containing embedded pixels requiring live Tesseract OCR execution was asserted inside pytest in this environment.
2. **ITR-6 Corporate Tax Computation & CBDT Schema Export:**
   - Intentionally limited to **Preview Mode**: P&L, GST reconciliation, receivables/Balance Sheet roll-ups, Excel workpapers, and Preparation PDF are implemented and tested; statutory Sec 32 tax depreciation, Sec 115BAA/115BAB rate election, Sec 115JB MAT computation, and official ITR-6 JSON schema validation remain deferred for dedicated corporate tax certification.

### NOT IMPLEMENTED (By Design / Out of Sprint 01 Scope)
1. Direct Type-2 ERI / live Income Tax Department portal submission (explicitly kept disabled).
2. Automated official CBDT desktop utility import testing or live government portal acceptance testing.
3. Full statutory computation & schema exports for ITR-5, ITR-6, and ITR-7.

---

## 3. Four Customer Journey E2E Verification Summary

All four customer journeys were verified automatically against `demo_data/CA_Bharat_AI_Demo_Data/qa_expected/*.json` in `backend/tests/test_investor_mvp_sprint01.py` and interactively in Chrome via Vite + FastAPI:

| Journey ID | Synthetic Profile | Documents Tested | Initial Reconciled Discrepancies Observed | Post-Resolution / Workbench / Export Verified |
| :--- | :--- | :--- | :--- | :--- |
| **`01_salary`** | Rahul Sharma (`DEMO-01`, `ITR-1`) | 5 initial PDFs + `corrected_form26as.pdf` | TDS Sec `192`: Form 16 Part A `₹48,000` vs 26AS `₹46,000` (`-₹2,000`) | Gross Salary `₹9,60,000`, TDS credit `₹48,000`, ITR-1 Workbench + 26-sheet Excel + CA Prep PDF |
| **`02_shopkeeper`** | Amit Patil (`DEMO-02`, `ITR-3`/`ITR-4`) | `profit_loss.pdf`, `sales_register.csv/.xlsx`, `expense_ledger.csv`, `bank_receipts.pdf`, `declared_income.pdf`, `ais.pdf`, `rent_statement.pdf` + 3 follow-ups | Interest `₹12,000` vs `₹18,000` (`+₹6,000`); Bank credits `₹42,00,000` vs `₹42,68,000` (`+₹68,000`); Municipal tax `None` (`MISSING`) | Sales `₹42,00,000`, Expenses `₹31,00,000`, Book Profit `₹11,00,000`, Rent `₹1,80,000`, Municipal Tax `₹12,000` -> NAV `₹1,68,000` -> Net HP `₹1,17,600`, Savings Int `₹18,000`, Loan `₹50,000` excluded |
| **`03_company`** | Apex Technologies Demo Pvt. Ltd. (`DEMO-03`, `ITR-6` Preview) | `profit_loss.pdf`, `expense_ledger.csv`, `balance_sheet.pdf`, `gst_summary.pdf`, `invoice_register.csv` + `missing_invoice.pdf` | Book Revenue `₹85,00,000` vs GST `₹86,50,000` (`+₹1,50,000`) | `ITR-6` Preview Mode (`official_schema_verified=False`, `ScheduleDEP`/`ScheduleMAT` = `UNSUPPORTED`), Revenue `₹86,50,000`, Expenses `₹71,00,000`, PBT `₹15,50,000`, Receivables `₹23,50,000`, Assets/Eq+Liab `₹61,50,000`, Corporate Tax = Pending CA |
| **`04_student`** | Rohan Deshmukh (`DEMO-04`, `ITR-3`/`ITR-4`) | `freelance_invoices.pdf`, `bank_transactions.csv/.xlsx`, `bank_summary.pdf`, `declaration.pdf` + `family_transfer_confirmation.pdf` | Receipts `₹3,00,000` vs `₹3,20,000` (`+₹20,000`); Bank credits `₹3,20,000` vs `₹3,48,000` (`+₹28,000`, 3rd source `₹20,000`) | Professional receipts `₹3,20,000`, Bank interest `₹8,000`, Family transfer `₹20,000` segregated (`is_presumptive_44ada=False` unless explicitly CA-confirmed) |

---

## 4. Browser QA Findings Identified & Fixed During Sprint 01

Live browser testing on `http://localhost:5173/` identified 8 functional and layout issues that unit tests alone had not exposed; all 8 were fixed and re-verified with zero console/HTTP errors:
1. Added **Financial Insights** (`/insights-delivery`) to `Sidebar.jsx` and aliased `/financial-insights` in `App.jsx`.
2. Converted `ITRWorkbenchPanel.jsx` header action controls to a wrapped full-width toolbar row so `"Excel Workpaper"` never clips at `1280x800`.
3. Populated flat `computation_summary` metrics in `canonical_service.py` (and fixed `salary_us_17_1` vs `gross_salary` allowance rollup) plus nested fallbacks in `ITRWorkbenchPanel.jsx` so Workbench shows real non-zero salary and TDS totals.
4. Added `ITR-6 (Corporate Return Preview)` branch in `TaxReconciliationModule.jsx` overview bar (replacing misleading `"ITR-1 (Salaried Return)"` fallback).
5. Excluded zero `tax_deducted` income-only AIS items in `reconciliation_engine.py` (`variance = ₹2,000` instead of `₹48,000` on `DEMO-01`) and prioritized `signedDifference` display in the reconciliation `AIS / Diff (B - A)` column.
6. Replaced hardcoded `'Sharma & Co. Chartered Accountants'` in `MainDashboard.jsx` and hydrated DB `discrepancy_count` & `docs_uploaded` in `tenant_resolver.py` (`4 Clients`, `42 Docs`, `4 Discrepancies`, `9 Unresolved Mismatches` live after full reload).
7. Persisted `investorDemoMode` in `sessionStorage` and fixed `storage.js` legacy filter + `AppContext.jsx` sync sequence guards (`activeFetchSeqRef` + authenticated initial empty state) so selected taxpayer (`DEMO-04`) stays sticky across full page reloads without split-brain race conditions.
8. Removed the hardcoded `"AY 2024-25 ... Refund ₹18,400 Credited"` prior-year stub for backend/demo profiles in `FirmClientsModule.jsx`.

---

## 5. Key Files Added & Modified in Sprint 01

- **Backend Core, Extractors & Exports:**
  - `backend/app/api/routes_demo.py`, `backend/app/api/routes_calculate.py`, `backend/app/api/routes_documents.py`, `backend/app/api/routes_export.py`, `backend/app/api/routes_workbench.py`
  - `backend/app/parsers/structured_doc_extractor.py`
  - `backend/app/engine/reconciliation_engine.py`, `backend/app/engine/tax_calculator.py`
  - `backend/app/services/canonical_service.py`, `backend/app/services/document_validation.py`, `backend/app/services/financial_validator.py`, `backend/app/services/tenant_resolver.py`
  - `backend/app/services/excel_sprint01_sheets.py`, `backend/app/services/excel_generator.py`, `backend/app/services/prep_pdf_generator.py`
  - `backend/app/models/client_models.py`, `backend/app/models/reconciliation_models.py`, `backend/app/models/tax_models.py`
- **Backend Automated Tests:**
  - `backend/tests/test_investor_mvp_sprint01.py` (7 end-to-end, Excel/PDF, formula sanitization, deduplication, and PDF/CSV/XLSX input mutation tests)
- **Frontend UI, State & Tests:**
  - `src/App.jsx`, `src/components/layout/Sidebar.jsx`, `src/context/AppContext.jsx`
  - `src/utils/documentMapper.js`, `src/utils/insightsHelper.js`, `src/utils/storage.js`
  - `src/services/apiClient.js`, `src/data/statutoryTaxpayerTypes.js`, `src/data/intakeSchema.js`
  - `src/components/modules/firm-clients/FirmClientsModule.jsx`, `src/components/modules/dashboard/MainDashboard.jsx`
  - `src/components/modules/document-intelligence/DocumentIntelligenceModule.jsx`, `src/components/modules/document-intelligence/ExtractedDataReviewPanel.jsx`
  - `src/components/modules/tax-reconciliation/TaxReconciliationModule.jsx`, `src/components/modules/tax-reconciliation/DiscrepancyResolutionModal.jsx`, `src/components/modules/tax-reconciliation/ITRWorkbenchPanel.jsx`, `src/components/modules/tax-reconciliation/WorkbenchSourceViewer.jsx`, `src/components/modules/tax-reconciliation/WorkbenchOfficialFormPanel.jsx`
  - `src/components/modules/insights-delivery/InsightsDeliveryModule.jsx`
  - `src/components/modules/tax-reconciliation/__tests__/Sprint01InvestorMvp.test.jsx`

---

## 6. Evidence Screenshots (Host-Verified Browser Artifacts & Directly Inspected Images)
- [final_step_67.png](file:///C:/Users/OM/.gemini/antigravity/brain/d384a324-7445-4960-a2ec-686080346705/browser_evidence/15ca642c-17ef-464c-8189-e9589d3c9a52/final_step_67.png) — Initial live browser QA on `DEMO-04` reconciliation (`₹3,00,000` vs `₹3,20,000` `+₹20,000` and `₹3,20,000` vs `₹3,48,000` Bank credits).
- [final_step_147.png](file:///C:/Users/OM/.gemini/antigravity/brain/d384a324-7445-4960-a2ec-686080346705/browser_evidence/15ca642c-17ef-464c-8189-e9589d3c9a52/final_step_147.png) — Mission Control after dynamic firm banner fix (`Sprint01 Browser QA`, 4 clients, `Financial Insights` added to sidebar).
- [final_step_167.png](file:///C:/Users/OM/.gemini/antigravity/brain/d384a324-7445-4960-a2ec-686080346705/browser_evidence/15ca642c-17ef-464c-8189-e9589d3c9a52/final_step_167.png) — Sticky `DEMO-04` selection across full `page.reload()` with sidebar badge `2`, `ITR-4 (Sugam)`, and `DEMO-04` reconciliation header.
