# CA Bharat AI — Investor MVP Sprint 03 Engineering & Verification Report
## Unified Customer Journey, Premium Investor Experience, and Final Financial Output Acceptance

**Assessment Period Target:** AY 2026-27 (FY 2025-26)  
**Workspace:** `d:\projects\ca Bharat`  
**Scope:** Local implementation and end-to-end verification only (no Git commits, GitHub pushes, Render deployments, or live CBDT portal / Type-2 ERI submissions performed).

---

## 1. Honest Capability Classification

| Capability | Status | Evidence & Notes |
|---|---|---|
| Taxpayer-Specific Head Applicability (`NOT_APPLICABLE` vs `MISSING` vs `0`) | **IMPLEMENTED AND TESTED** | `canonical_service.py` marks `salary.*` `NOT_APPLICABLE` on non-salaried profiles (`02_shopkeeper`, `04_student`) and `house_property.*` `NOT_APPLICABLE` when no property docs/rent/interest/HP discovery exist (`01_salary`, `03_company`, `04_student`), while retaining `house_property.municipal_tax_paid` = `MISSING` on `02_shopkeeper` until receipt verification/reconciliation. |
| Concise Field-by-Field Portal Filing Worksheet PDF & Excel Tab 2 (`Filing Worksheet`) | **IMPLEMENTED AND TESTED** | `CAITRPreparationPDFGenerator.generate_filing_worksheet_pdf` + `GET /api/workbench/cases/{case_id}/filing-worksheet-pdf` (`routes_workbench.py`) + Tab 2 (`index=1`) `Filing Worksheet` in `excel_sprint01_sheets.py` (`27` total sheets per `.xlsx`). |
| Clean Enum Stringification Across All 27 Excel Sheets & PDFs | **IMPLEMENTED AND TESTED** | `_enum_str()` fixes `NoticeRiskEnum.*` / `MatchStatusEnum.*` repr strings in both `Reconciliation` (`excel_sprint01_sheets.py`), legacy `3Way_Reconciliation` (`excel_generator.py`), and Section 7 of `prep_pdf_generator.py` (`0` Enum leaks verified across all 4 workbooks & 8 PDFs). |
| Unified 10-Stage Customer Workspace Shell & Cross-Customer Isolation | **IMPLEMENTED AND TESTED** | `CustomerWorkspaceBar.jsx` + `workspaceStages.js` (`computeBackendStageSummary`) mount persistently in `AppLayout.jsx` across Steps `1..10`, clear stale errors/workbench state on client switch (`AppContext.jsx`, `ITRWorkbenchPanel.jsx`), and provide `Back` / `Continue` navigation. |
| Genuine Main Practice Dashboard KPIs, Chart & Conditional Onboarding | **IMPLEMENTED AND TESTED** | `GET /api/firm/operations/queue` (`routes_firm.py`) computes all 7 live KPIs + per-case readiness + last 8 `DBAuditLog` entries; `MainDashboard.jsx` renders 7 KPI cards + Recharts pipeline chart; `FirmClientsModule.jsx` enforces empty initial financials, AY selector, declared `incomeSources`, conditional fields, and DPDP consent. |
| Document Vault Batch Upload, Stage 4 Validation & Recon/Portal Copy Helpers | **IMPLEMENTED AND TESTED** | `DocumentIntelligenceModule.jsx` adds Stage 4 `VALIDATION` tab, batch multi-file `uploadFileBatch`, live backend progress & 5-metric summary; `TaxReconciliationModule.jsx` adds `All` / `Differing` / `Matched & Resolved` filters + `Upload Doc`; `formatRawPortalCopyValue` (`formatters.js`) strips `₹`/`INR`/commas for portal pasting. |
| Segment-Tailored Engine 2 Insights (Book Profit vs Receipts Separation) | **IMPLEMENTED AND TESTED** | `insightsHelper.js` & `InsightsDeliveryModule.jsx` separate `Book Profit (PBT)` (`hasActualBooks && book_profit != null`) from `Gross Professional Receipts` (`04_student`: `Book Profit N/A`) without fabricated `savingsRate`. |
| Selective Per-Case Demo Reset (`?case_key=...`) & Optional 11-Step Guided Demo | **IMPLEMENTED AND TESTED** | `POST /api/demo/reset?case_key=...` (`routes_demo.py`), per-card `Reset` button (`FirmClientsModule.jsx`), and `GuidedDemoDrawer.jsx` running live extraction, recon, compute, and PDF/Excel downloads while preserving other demo and real clients. |
| Corporate `ITR-6` Statutory Tax Liability Computation & `ITR-5/6/7` Official JSON | **PARTIALLY IMPLEMENTED (INTENTIONAL GUARDRAIL)** | `03_company` extracts P&L, GST reconciliation, and Balance Sheet in **Corporate Preview Mode** (`is_corporate_preview=True`, `new_regime=None`, `old_regime=None`), tagging all 10 statutory corporate tax fields (`corporate.tax_depreciation_32`, `corporate.mat_115jb_or_115baa`, `tax_computation.*`) as `UNSUPPORTED` for manual CA preparation. `ITR-5/6/7` official JSON export remains blocked. |
| Direct Type-2 ERI Auto-Submission / Automated Portal Login | **NOT IMPLEMENTED (INTENTIONALLY DISABLED)** | Manual handoff to `https://www.incometax.gov.in/iec/foportal/` only; automated portal login and Type-2 ERI filing remain intentionally disabled. |

---

## 2. Sprint 02 Discrepancies Fixed & Sprint 03 Verification Summary

1. **Taxpayer-Specific Applicability Coverage (`canonical_service.py`, `itr_field_coverage_matrix.md`):**
   - Eliminated false `MISSING` flags on irrelevant heads compared to Sprint 02:
     - `01_salary` (`ITR-1 (Sahaj)`): `3` inapplicable fields excluded -> `44/51` populated (**86.3%** applicable completeness vs `85.2%` in Sprint 02); remaining missing/manual items contain `0` House Property false positives.
     - `02_shopkeeper` (`ITR-3`): `13` inapplicable fields excluded (`salary.*` removed from noise) -> `51/61` populated (**83.6%** vs `77.3%`).
     - `03_company` (`ITR-6`): `3` inapplicable HP fields excluded -> `47/54` applicable populated (**87.0%** vs `86.0%`), with `10` statutory corporate fields cleanly marked `UNSUPPORTED`.
     - `04_student` (`ITR-3`): `16` inapplicable Salary & HP fields excluded -> `48/58` populated (**82.8%** vs `75.8%`).
2. **Excel & PDF Enumeration Hygiene (`excel_sprint01_sheets.py`, `excel_generator.py`, `prep_pdf_generator.py`):**
   - Eliminated `MatchStatusEnum.*` / `NoticeRiskEnum.*` stringification leaks across Sprint 01/03 sheet `Reconciliation`, legacy sheet `3Way_Reconciliation`, and Section 7 of the 13-section CA Prep PDF.
   - Offline workbook audit across all `27` sheets of all 4 workbooks confirmed `excel_enum_leaks = 0`, `Tab 1 = Executive Summary`, `Tab 2 = Filing Worksheet`, and `10` live `=` formula sheets per workbook.
3. **Practice Queue Missing-Docs KPI Accuracy (`routes_firm.py`):**
   - Updated `GET /api/firm/operations/queue` `awaiting_documents` / `cases_with_missing_docs` check from `len(case_docs) == 0 or tc.workflow_status == "DOCUMENTS_PENDING"` to `len(case_docs) == 0`, verified in [dashboard_and_demo_isolation_checks.json](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/dashboard_and_demo_isolation_checks.json) (`3` cases missing docs when `2` have uploads -> `4` missing docs and `1` workpaper ready after resetting only `01_salary`, with `REALX8888Z` untouched).

---

## 3. Four-Customer Financial Parity & Deliverable Metrics (Sprint 03)

Generated via isolated `TestClient(app)` execution in [generate_sprint03_evidence.py](file:///C:/Users/OM/.gemini/antigravity/brain/d384a324-7445-4960-a2ec-686080346705/scratch/generate_sprint03_evidence.py) and persisted under [investor_demo_evidence/sprint_03/](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/):

| Case | Taxpayer & ITR Form | `qa_expected` Parity | Before Follow-Up -> After CA Resolution | Excel (`27` Sheets / Tab 2) | Prep PDF (`13` Sec) & Watermark | Filing Worksheet PDF & Watermark | Applicable Completeness |
|---|---|---|---|---|---|---|---:|
| `01_salary` | Rahul Sharma (`ITR-1 (Sahaj)`) | **PASSED** | Salary **₹9,60,000**; TDS **₹46,000 -> ₹48,000**; New Tax **₹0** (Old **₹98,280**) | [01_salary_workpaper.xlsx](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/01_salary_workpaper.xlsx) (`59` worksheet rows, `0` Enum leaks) | [01_salary_ca_prep_report.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/01_salary_ca_prep_report.pdf) (`10` pp, `DEMO DATA`) | [01_salary_filing_worksheet.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/01_salary_filing_worksheet.pdf) (`3` pp, `DEMO DATA`) | **86.3%** (`44/51`) |
| `02_shopkeeper` | Amit Patil (`ITR-3`) | **PASSED** | Sales **₹42,00,000**, Exp **₹31,00,000**, Book Profit **₹11,00,000**; Muni Tax `MISSING` -> **₹12,000** (Net HP **₹1,17,600**); Int **₹18,000**; Loan **₹50,000** excluded; New Tax **₹45,760 -> ₹37,024** (Old **₹1,87,387**) | [02_shopkeeper_workpaper.xlsx](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/02_shopkeeper_workpaper.xlsx) (`69` worksheet rows, `0` Enum leaks) | [02_shopkeeper_ca_prep_report.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/02_shopkeeper_ca_prep_report.pdf) (`13` pp, `DEMO DATA`) | [02_shopkeeper_filing_worksheet.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/02_shopkeeper_filing_worksheet.pdf) (`3` pp, `DEMO DATA`) | **83.6%** (`51/61`) |
| `03_company` | Apex Technologies Demo Pvt. Ltd. (`ITR-6` Preview) | **PASSED** | Rev **₹85,00,000 -> ₹86,50,000** (`INV-150`), Exp **₹71,00,000**, PBT **₹14,00,000 -> ₹15,50,000**, Recv **₹23,50,000**, Assets **₹60,00,000 -> ₹61,50,000**; Corporate Tax `UNSUPPORTED` | [03_company_workpaper.xlsx](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/03_company_workpaper.xlsx) (`72` worksheet rows, `0` Enum leaks) | [03_company_ca_prep_report.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/03_company_ca_prep_report.pdf) (`13` pp, `DEMO DATA`) | [03_company_filing_worksheet.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/03_company_filing_worksheet.pdf) (`4` pp, `DEMO DATA`) | **87.0%** (`47/54`, `10` Unsup) |
| `04_student` | Rohan Deshmukh (`ITR-3`) | **PASSED** | Prof Receipts **₹3,00,000 -> ₹3,20,000**, Bank Int **₹8,000**, Family Transfer **₹20,000** excluded; New/Old Tax **₹0** | [04_student_workpaper.xlsx](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/04_student_workpaper.xlsx) (`66` worksheet rows, `0` Enum leaks) | [04_student_ca_prep_report.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/04_student_ca_prep_report.pdf) (`13` pp, `DEMO DATA`) | [04_student_filing_worksheet.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/04_student_filing_worksheet.pdf) (`3` pp, `DEMO DATA`) | **82.8%** (`48/58`) |

Supporting verification tables & walkthrough guides:
- [expected_vs_actual_verification.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/expected_vs_actual_verification.md) & [expected_vs_actual_verification.json](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/expected_vs_actual_verification.json)
- [before_after_reconciliation_tables.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/before_after_reconciliation_tables.md) & [before_after_reconciliation_tables.json](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/before_after_reconciliation_tables.json)
- [itr_field_coverage_matrix.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/itr_field_coverage_matrix.md) & [itr_field_coverage_matrix.json](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/itr_field_coverage_matrix.json)
- [unsupported_and_missing_fields_report.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/unsupported_and_missing_fields_report.md) & [unsupported_and_missing_fields_report.json](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/unsupported_and_missing_fields_report.json)
- [four_customer_acceptance_checklist.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/four_customer_acceptance_checklist.md)
- [investor_demonstration_guide.md](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/investor_demonstration_guide.md)

---

## 4. Automated Test, Build & Live Browser Verification Results

### 4.1 Post-Edit Automated Suites & Production Build
Executed cleanly after the final code edit (`excel_generator.py`, `routes_firm.py`, `test_investor_mvp_sprint03.py`):
1. **Backend Pytest Suite (`$env:PYTHONPATH="backend"; python -m pytest backend/tests -v --tb=short`):**
   - **104 passed, 0 failed, 0 skipped** (`1` `fitz` deprecation warning) in **97.55s** (exit code `0`), including [test_investor_mvp_sprint03.py](file:///d:/projects/ca%20Bharat/backend/tests/test_investor_mvp_sprint03.py) (`3` tests covering applicability, Filing Worksheet PDF + Excel Tab 2 + zero `Enum.` leaks across all sheets, selective `?case_key=01_salary` reset & live queue KPIs).
2. **Frontend Vitest Suite (`npx vitest run --reporter=dot`):**
   - **13 test files passed (13), 41 tests passed (41)** in **21.95s** (exit code `0`), including [Sprint03Workspace.test.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/__tests__/Sprint03Workspace.test.jsx) (`5` tests covering `formatRawPortalCopyValue`, `CompleteFormPreparationMode` raw Copy + Filing Worksheet PDF trigger, `CustomerWorkspaceBar` 10-stage progress & customer switcher, `MainDashboard` 7 genuine KPIs, and `InsightsDeliveryModule` Receipts vs Book Profit separation).
3. **Frontend Production Build (`npm run build`):**
   - `vite v8.1.0`: **588 modules transformed**, built cleanly in **606ms** (`dist/assets/index-lxHOWrj4.js` `1,465.23 kB`, exit code `0`).

### 4.2 Live Browser End-to-End QA (`http://localhost:5173`)
Verified in headless Chromium against live `uvicorn` (`8000`) + `vite` (`5173`) across all 4 demo profiles (`01_salary`, `02_shopkeeper`, `03_company`, `04_student`) at `1440x900` desktop and `1280x800` responsive width (**0 console errors**, **0 HTTP `>= 400` responses**, no frontend edits made after browser QA):
- Host-verified screenshots archived in [screenshots/](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/screenshots/):
  - [final_step_71_1280x800_student_insights.png](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/screenshots/final_step_71_1280x800_student_insights.png) — `1280x800` responsive view on `Rohan Deshmukh (DEMO-04)` Stage 10 Insights showing `Backend Readiness: 7/10 Stages Verified`, `Gross Professional Receipts & Income ₹3,08,000`, `Book Profit N/A`, and non-income family transfer separation with zero horizontal overflow.
  - [final_step_107_1440x900_company_insights.png](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/screenshots/final_step_107_1440x900_company_insights.png) — `1440x900` view on `Apex Technologies Demo Pvt. Ltd. (DEMO-03)` Stage 10 Insights showing `Backend Readiness: 8/10 Stages Verified`, `Gross Business Turnover ₹86,50,000` (`Book Profit (PBT): ₹15,50,000`), `Corporate Tax (Preview) Pending CA`, and `ITR-6 (Corporate Preview — Official Statutory Unsupported)`.

*(Note: After browser QA completed, final backend-only fixes in `excel_generator.py` and `routes_firm.py` were verified via `pytest`, `generate_sprint03_evidence.py`, `vitest`, and `npm run build`.)*

---

## 5. Inventory of Sprint 03 Modified & Created Files

### Backend
- [canonical_service.py](file:///d:/projects/ca%20Bharat/backend/app/services/canonical_service.py) — Taxpayer-specific Salary (`has_salary_profile`) and House Property (`has_hp_profile`) applicability gating so inapplicable fields report `NOT_APPLICABLE`.
- [excel_sprint01_sheets.py](file:///d:/projects/ca%20Bharat/backend/app/services/excel_sprint01_sheets.py) — Inserted `Filing Worksheet` at Tab 2 (`index=1`), added `_enum_str()` to clean `Reconciliation`, and added applicability notice on `Salary Income` when inapplicable.
- [excel_generator.py](file:///d:/projects/ca%20Bharat/backend/app/services/excel_generator.py) — Normalized legacy `3Way_Reconciliation` match status & notice risk via `_enum_str` and `is_resolved` / `is_accepted` parity.
- [prep_pdf_generator.py](file:///d:/projects/ca%20Bharat/backend/app/services/prep_pdf_generator.py) & [routes_workbench.py](file:///d:/projects/ca%20Bharat/backend/app/api/routes_workbench.py) — Added `generate_filing_worksheet_pdf` and `GET /api/workbench/cases/{case_id}/filing-worksheet-pdf` plus clean enum rendering in Section 7.
- [routes_demo.py](file:///d:/projects/ca%20Bharat/backend/app/api/routes_demo.py) — Added optional `case_key` query filtering on `/api/demo/bootstrap` and `/api/demo/reset` for isolated single-case resets.
- [routes_firm.py](file:///d:/projects/ca%20Bharat/backend/app/api/routes_firm.py) — Extended `GET /api/firm/operations/queue` with real DB counts (`total_customers`, `active_tax_cases`, `docs_awaiting_extraction`, `cases_with_missing_docs`, `cases_with_recon_discrepancies`, `cases_with_prepared_workpapers`, `awaiting_partner_review`) and `recent_activity` (`8` audit log records).
- [test_investor_mvp_sprint03.py](file:///d:/projects/ca%20Bharat/backend/tests/test_investor_mvp_sprint03.py) — Sprint 03 backend integration tests (`3` tests).

### Frontend
- [index.css](file:///d:/projects/ca%20Bharat/src/index.css) — Crisp banking/practice color palette variables (`#142B4A`, `#2563EB`, `#6366F1`, `#10B981`, `#F59E0B`, `#DC2626`, `#F5F7FB`).
- [apiClient.js](file:///d:/projects/ca%20Bharat/src/services/apiClient.js) & [AppContext.jsx](file:///d:/projects/ca%20Bharat/src/context/AppContext.jsx) — Added `caseKey` support on demo endpoints, `downloadFilingWorksheetPdf`, `operationsQueue`, `isGuidedDemoOpen`, empty initial customer financials on `addClient`, and active-client error cleanup on switch.
- [workspaceStages.js](file:///d:/projects/ca%20Bharat/src/utils/workspaceStages.js), [CustomerWorkspaceBar.jsx](file:///d:/projects/ca%20Bharat/src/components/common/CustomerWorkspaceBar.jsx), [AppLayout.jsx](file:///d:/projects/ca%20Bharat/src/components/layout/AppLayout.jsx) — Persistent 10-stage workflow stepper & backend readiness strip (`detectCurrentStageNumber`, `computeBackendStageSummary`).
- [MainDashboard.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/dashboard/MainDashboard.jsx) — Practice Command Bar (`Add New Customer`, `Existing Customers`, `Investor Demo`), 7 genuine backend KPIs, Recharts pipeline bar chart, and live audit stream.
- [FirmClientsModule.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/firm-clients/FirmClientsModule.jsx) — `?tab=` sync, conditional onboarding modal (AY selector, `incomeSources`, profile-specific inputs, DPDP Consent & Empty Initial Financials notice), and per-card scenario `Reset` buttons.
- [DocumentIntelligenceModule.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/document-intelligence/DocumentIntelligenceModule.jsx) — `?tab=` sync, Stage 4 `VALIDATION` panel, batch multi-file `uploadFileBatch`, live extraction progress + 5-metric summary strip, and upgraded Vault table columns.
- [formatters.js](file:///d:/projects/ca%20Bharat/src/utils/formatters.js), [TaxReconciliationModule.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/TaxReconciliationModule.jsx), [ITRWorkbenchPanel.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/ITRWorkbenchPanel.jsx), [WorkbenchOfficialFormPanel.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/WorkbenchOfficialFormPanel.jsx), [CompleteFormPreparationMode.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/CompleteFormPreparationMode.jsx) — `formatRawPortalCopyValue`, reconciliation filter pills & quick `Upload Doc`, Filing Worksheet PDF buttons, and stale workbench state clear on client switch.
- [insightsHelper.js](file:///d:/projects/ca%20Bharat/src/utils/insightsHelper.js) & [InsightsDeliveryModule.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/insights-delivery/InsightsDeliveryModule.jsx) — Segment-tailored Engine 2 metrics (`COMPANY`, `SHOPKEEPER_BUSINESS`, `FREELANCER_STUDENT`, `SALARIED`), explicit `Book Profit vs Taxable Profit & Accounting Scope` breakdown, and removal of `savingsRate`.
- [GuidedDemoDrawer.jsx](file:///d:/projects/ca%20Bharat/src/components/common/GuidedDemoDrawer.jsx) — Optional non-blocking 11-step investor walkthrough drawer.
- [Sprint03Workspace.test.jsx](file:///d:/projects/ca%20Bharat/src/components/modules/tax-reconciliation/__tests__/Sprint03Workspace.test.jsx) — Sprint 03 Vitest test suite (`5` tests).
