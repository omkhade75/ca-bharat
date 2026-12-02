# Four-Customer Final Acceptance Checklist — Sprint 03

**Target Assessment Year:** AY 2026-27 (FY 2025-26)  
**Verification Basis:** Automated FastAPI `TestClient` execution against `demo_data/CA_Bharat_AI_Demo_Data` + live headless Chrome verification (`http://localhost:5173`).

---

## Cross-Customer Engineering & UI Acceptance Gates

| Acceptance Criterion | Status | Verified Evidence |
|---|---|---|
| Empty initial financial state on onboarding / reset (no pre-populated numbers or prior-year stubs) | **PASS** | `POST /api/demo/bootstrap`, `POST /api/clients`, selective `POST /api/demo/reset?case_key=01_salary` |
| Customer-specific head applicability (`NOT_APPLICABLE` instead of false `MISSING` or fake `₹0`) | **PASS** | Salary marked `NOT_APPLICABLE` on `02_shopkeeper` & `04_student`; House Property marked `NOT_APPLICABLE` on `01_salary`, `03_company`, `04_student` |
| CSV/XLSX deduplication (`ledger_fingerprint`) without double-counting totals | **PASS** | `sales_register.csv/.xlsx`, `expense_ledger.csv/.xlsx`, `invoice_register.csv/.xlsx`, `bank_transactions.csv/.xlsx` |
| Structured missing evidence vs genuine zero distinction | **PASS** | `02_shopkeeper` `house_property.municipal_tax_paid` stays `MISSING` (`None`) until `municipal_tax_receipt.pdf` + CA resolution (`₹12,000`) |
| 27-Sheet Excel Workpaper with `Filing Worksheet` Tab 2, live `=` formulas, zero `Enum.` leaks | **PASS** | `01_salary_workpaper.xlsx` .. `04_student_workpaper.xlsx`: Tab 1 `Executive Summary`, Tab 2 `Filing Worksheet`, 10 formula sheets, 0 enum leaks |
| Concise Field-by-Field Portal Filing Worksheet PDF + 13-Section CA Preparation PDF | **PASS** | `*_filing_worksheet.pdf` (3–4 pages) + `*_ca_prep_report.pdf` (10–13 pages), stamped `DEMO DATA — NOT FOR FILING` |
| Unified 10-stage Customer Workspace header synced strictly with backend readiness | **PASS** | `CustomerWorkspaceBar.jsx` + `workspaceStages.js`, `Back` / `Continue` controls & stage pills (`1..10`) |
| Genuine Main Practice Dashboard KPIs & pipeline chart (zero fabricated numbers) | **PASS** | `GET /api/firm/operations/queue` + `MainDashboard.jsx` (7 KPIs, stage chart, live audit trail) |
| Selective per-case Demo Reset preserving other demo scenarios and real CA clients | **PASS** | `POST /api/demo/reset?case_key=01_salary` wiped `DEMO-01` docs only; preserved `DEMO-02` & `REALX8888Z` (`dashboard_and_demo_isolation_checks.json`) |

---

## Customer 01 — Salaried Professional (`01_salary`, Rahul Sharma, `ITR-1 (Sahaj)`)
- [x] Starts empty before uploads (`gross_salary = 0.0`, `house_property.municipal_tax_paid = NOT_APPLICABLE`).
- [x] Initial 5 files (`form16_part_a/b`, `form26as`, `ais`, `tis`) extract **₹9,60,000** gross salary without Form 16/AIS/TIS duplication.
- [x] Reconciliation flags Sec 192 TDS variance (`Form 16: ₹48,000` vs `Form 26AS: ₹46,000`, diff `-₹2,000`, category `Tax credit mismatch`).
- [x] Uploading `corrected_form26as.pdf` + CA resolution confirms **₹48,000** TDS credit (`row-tds-192` -> `RESOLVED`).
- [x] New Regime tax **₹0** (u/s 87A rebate); Old Regime comparison **₹98,280** computed accurately.
- [x] House Property applicability filtered out (`3` `NOT_APPLICABLE` fields removed from applicable completeness denominator -> **86.3%** applicable completeness; `0` false HP missing fields).
- [x] Exports verified: [01_salary_workpaper.xlsx](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/01_salary_workpaper.xlsx) (27 sheets, Tab 2 `Filing Worksheet`), [01_salary_filing_worksheet.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/01_salary_filing_worksheet.pdf) (3 pages), [01_salary_ca_prep_report.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/01_salary_ca_prep_report.pdf) (10 pages).

## Customer 02 — Retail Shopkeeper (`02_shopkeeper`, Amit Patil, `ITR-3`)
- [x] Salary schedule cleanly marked `NOT_APPLICABLE` (`5` salary fields excluded from noise -> `13` `NOT_APPLICABLE` total).
- [x] Sales register (`₹42,00,000`) and Expense ledger (`₹31,00,000`) deduplicated cleanly across CSV + XLSX; Book Profit = **₹11,00,000**.
- [x] Reconciliation surfaces 3 genuine issues:
  - `row-shop-interest`: Declared `₹12,000` vs AIS/Bank `₹18,000` (`+₹6,000` -> resolved **₹18,000**).
  - `row-shop-bank-credits`: Sales `₹42,00,000` vs Bank credits `₹42,68,000` (`+₹68,000` -> loan `₹50,000` + interest `₹18,000` separated from revenue).
  - `row-shop-municipal-tax`: Remains `MISSING` (`None`) until `municipal_tax_receipt.pdf` (`₹12,000`) + CA confirmation.
- [x] Post-resolution Net House Property Income updates from pending to **₹1,17,600** (`₹1,80,000 - ₹12,000` = `₹1,68,000` NAV minus 30% Sec 24(a)), lowering New Regime tax from **₹45,760** to **₹37,024** (Old Regime **₹1,87,387**).
- [x] Engine 2 Insights separates Book Profit (**₹11,00,000**) cleanly from Total Taxable Income across Shop P&L, Rent, and Interest.
- [x] Applicable Workbench Completeness: **83.6%** (`51/61` applicable fields populated).
- [x] Exports verified: [02_shopkeeper_workpaper.xlsx](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/02_shopkeeper_workpaper.xlsx) (27 sheets), [02_shopkeeper_filing_worksheet.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/02_shopkeeper_filing_worksheet.pdf) (3 pages), [02_shopkeeper_ca_prep_report.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/02_shopkeeper_ca_prep_report.pdf) (13 pages).

## Customer 03 — Private Limited Company (`03_company`, Apex Technologies Demo Pvt. Ltd., `ITR-6` Preview)
- [x] Initial upload extracts Book Revenue **₹85,00,000**, Expenses **₹71,00,000**, PBT **₹14,00,000**, Balance Sheet Assets **₹60,00,000**.
- [x] Reconciliation flags GST vs Books variance (`row-company-revenue`: `₹85,00,000` vs `₹86,50,000`, diff `+₹1,50,000`, category `Unrecorded business invoice`).
- [x] Uploading `missing_invoice.pdf` (`INV-150`) + CA resolution posts revenue to **₹86,50,000**, PBT to **₹15,50,000**, Receivables to **₹23,50,000**, Assets to **₹61,50,000**.
- [x] Strict Regulatory Preview Guardrail enforced: `is_corporate_preview = true`, `new_regime = None`, `old_regime = None`, and all **10** statutory corporate tax fields (`corporate.tax_depreciation_32`, `corporate.mat_115jb_or_115baa`, `tax_computation.*`) explicitly remain `UNSUPPORTED` for manual CA entry.
- [x] Applicable Workbench Completeness: **87.0%** (`47/54` applicable preparation fields; `10` statutory fields honestly marked `UNSUPPORTED`).
- [x] Exports verified: [03_company_workpaper.xlsx](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/03_company_workpaper.xlsx) (27 sheets), [03_company_filing_worksheet.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/03_company_filing_worksheet.pdf) (4 pages), [03_company_ca_prep_report.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/03_company_ca_prep_report.pdf) (13 pages).

## Customer 04 — Student / Freelance Consultant (`04_student`, Rohan Deshmukh, `ITR-3`)
- [x] Both Salary and House Property heads marked `NOT_APPLICABLE` (`16` inapplicable fields removed cleanly; Applicable Completeness **82.8%** vs `75.8%` in Sprint 02).
- [x] Bank statement (`bank_transactions.csv` & `bank_transactions.xlsx`) deduplicated without double counting; extracts total bank credits **₹3,48,000**, bank interest **₹8,000**, family transfer **₹20,000**.
- [x] Reconciliation flags `row-student-receipts` (`₹3,00,000` declared vs `₹3,20,000` invoices, `+₹20,000`) and `row-student-bank-credits` (`₹3,20,000` vs `₹3,48,000`, `+₹28,000`).
- [x] Follow-up `family_transfer_confirmation.pdf` + CA resolution confirms **₹3,20,000** professional receipts, isolates **₹20,000** family maintenance transfer from revenue, retains **₹8,000** interest under Other Sources, and computes New Regime tax **₹0** without forcing automatic Sec 44ADA election unless CA-confirmed.
- [x] Engine 2 Insights displays `Gross Professional Receipts & Income ₹3,08,000` (pre-recon) / `₹3,28,000` (post-recon), `Book Profit: N/A`, and explicit non-income family transfer separation without any fabricated `savingsRate`.
- [x] Exports verified: [04_student_workpaper.xlsx](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/04_student_workpaper.xlsx) (27 sheets), [04_student_filing_worksheet.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/04_student_filing_worksheet.pdf) (3 pages), [04_student_ca_prep_report.pdf](file:///d:/projects/ca%20Bharat/investor_demo_evidence/sprint_03/04_student_ca_prep_report.pdf) (13 pages).
