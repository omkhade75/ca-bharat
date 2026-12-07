# PHASE 03 — PERSISTENT EXCEL & JSON FINANCIAL DATA REPORT

**Date:** 2026-12-07
**Project:** CA Bharat AI (`D:\projects\ca Bharat`)
**Local Data Root:** `D:\CA_Bharat_Local_Data` (`sqlite:///D:/CA_Bharat_Local_Data/database/ca_bharat.db`)
**Live Persistent Customer Case Verified:** `Vikram Kulkarni` (`client_id = client-gov-emp-20l`, `AY_2026_27`, Government Employee 20L Pack)
**Git & Scope Gate:** Phase 03 only; all data processed strictly locally with zero external AI calls, zero `qa_expected` runtime injection, and uncommitted Git tree awaiting owner approval.

---

## 1. Architecture & Modules Added / Upgraded

Reused the existing extraction parsers (`Phase 02`), `CanonicalTaxCaseService`, `PrivateStorageService`, and `CAWorkpaperExcelGenerator` without duplicating extraction engines or building a competing workpaper generator:

- [financial_persistence_service.py](file:///D:/projects/ca%20Bharat/backend/app/services/financial_persistence_service.py) — Central Phase 03 persistence engine providing:
  - **Decimal & Integer Paise Math:** `to_decimal`, `to_paise`, `paise_to_float`, `quantize_money` (`ROUND_HALF_UP`), eliminating floating-point rounding drift and serializing JSON strictly with `allow_nan=False`.
  - **Strict Null Semantics (`strict_null_clean`):** Maps unknown, missing, `NaN`, empty string, `"null"`, or `"N/A"` strictly to JSON `null` (`None`), while preserving explicit confirmed numeric zeros (`0.0`) with distinct `FieldStatusRecord` taxonomies (`EXTRACTED`, `CONFIRMED_ZERO`, `UNKNOWN`, `MISSING_REQUIRED`, `NOT_APPLICABLE`, `UNSUPPORTED`, `UNRESOLVED_CONFLICT`, `CA_REVIEWED`).
  - **Pydantic Versioned Schemas:** `StructuredDocumentJSONSchema` (`schema_version = "3.0.0"`) and `ConsolidatedCustomerJSONSchema` (`schema_version = "3.0.0"`).
  - **Individual 6-Sheet Excel Builder (`build_individual_document_excel_bytes`):** Generates `Document Metadata`, `Extracted Fields`, `Financial Tables`, `Transaction Records`, `Source Evidence`, and `Extraction Issues` per document using genuine numeric cells (`#,##0.00`), Excel date objects (`yyyy-mm-dd`), strictly blank (`None`) cells for unknown numbers alongside explicit status text, and `sanitize_excel_formula_injection` across all strings.
  - **Consolidated Customer JSON Builder (`build_consolidated_customer_json_payload`):** Explicitly separates `raw_extracted_data`, `income_events_vs_supporting_evidence`, `normalized_financial_information`, `source_evidence`, `reviewed_values`, `unresolved_conflicts`, and `monetary_summary_paise`.
- [excel_generator.py](file:///D:/projects/ca%20Bharat/backend/app/services/excel_generator.py) — Extended `CAWorkpaperExcelGenerator.generate_workpaper(...)` cleanly to **34 worksheets**:
  - Preserves Tab 0 (`Executive Summary`), Tab 1 (`Filing Worksheet`), all Sprint 01 workpaper tabs, and all legacy statutory tabs (`Taxpayer_Profile`, `Form_16_Salary_TDS`, `Form_26AS_Tax_Credits`, `AIS_TIS_Financials`, `3Way_Reconciliation`, `Tax_Computation`, `Financial_Insights_Advisory`, `Audit_Trail`).
  - Upgraded `Form_26AS_Tax_Credits` (renders Initial & Corrected statement summaries + 13 per-transaction rows separately without summing versions) and `AIS_TIS_Financials` (renders AIS Part B1 TDS/TCS, Part B2 SFT overlap flags, feedback status, and TIS summary separately).
  - Added dedicated domain schedules: `Salary_TDS_BINs`, `Salary_Slips_Schedule`, `Non_Salary_TDS_16A`, `Bank_Transactions`, `Interest_Income`, and `Deductions_GPF_Schedule`.
- [document_validation.py](file:///D:/projects/ca%20Bharat/backend/app/services/document_validation.py) & [canonical_service.py](file:///D:/projects/ca%20Bharat/backend/app/services/canonical_service.py) — Isolated `FORM_16A` (`NON_SALARY`) from Form 16 salary TDS, separated FD interest (`60,000`) from savings interest (`4,000`) without SFT double counting, wired FD principal (`800,000`) as excluded non-income, wired GPF (`144,000`) into Sec 80C gross, and fixed non-business salaried bank credits (`1,719,100`) so they are never treated as presumptive Sec 44AD business turnover (`income_pgbp = 0.0`).
- [models.py](file:///D:/projects/ca%20Bharat/backend/app/db/models.py), [migrations.py](file:///D:/projects/ca%20Bharat/backend/app/db/migrations.py), [repository.py](file:///D:/projects/ca%20Bharat/backend/app/db/repository.py) — Added `012_phase3_artifact_versions` extending `generated_artifacts` (`version_number`, `is_latest`, `is_reviewed_snapshot`, `review_locked`, `supersedes_artifact_id`, `canonical_snapshot_version`, `canonical_snapshot_hash`), `TaxpayerRepository.register_generated_artifact` preventing silent overwrite of reviewed records, and fixed legacy `DBTaxCase` auto-creation columns (`client_pan`, `selected_itr_form`, `workflow_status`).
- [routes_documents.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_documents.py) & [routes_export.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_export.py) — Automatically persists both individual JSON (`02_extracted_json/`) and individual Excel (`03_extracted_excel/`) on upload, re-extract, classification override, review status update, and field verification/correction; persisted `/api/export/workpaper/{pan}` directly into `03_extracted_excel/` without leaking temp files; added authorized endpoints:
  - `GET /api/documents/{doc_id}/extracted-json`
  - `GET /api/documents/{doc_id}/extracted-excel`
  - `GET /api/export/consolidated-json/{client_id}`
  - `GET /api/export/artifacts/client/{client_id}`
  - `GET /api/export/artifacts/{artifact_id}/download`
- [test_phase3_excel_json_persistence_acceptance.py](file:///D:/projects/ca%20Bharat/backend/tests/test_phase3_excel_json_persistence_acceptance.py) — Phase 03 end-to-end, strict null, workbook, review-lock, SQLite restart, RBAC, formula-injection, and mutation acceptance suite.

---

## 2. Live Local Persistence & Generated Artifact Locations (`Government_Employee_20L`)

Pre-Phase-03 SQLite backup captured safely at `D:\CA_Bharat_Local_Data\backups\ca_bharat_pre_phase03_20261207_130135.db` (`1,474,560 bytes`), and all **12/12 schema migrations** (through `012_phase3_artifact_versions`) are applied cleanly on `D:\CA_Bharat_Local_Data\database\ca_bharat.db`.

For customer `client-gov-emp-20l` (`Vikram Kulkarni`, `AY_2026_27`):
- **Stage Directory Root:** `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\`
- **On-Disk Counts Verified:** `52` JSON files inside `02_extracted_json\` and `27` Excel files inside `03_extracted_excel\` (**`79` total SQLite `generated_artifacts` rows**, every file verified present on disk with SHA-256).

### Key Generated Artifacts (`D:\CA_Bharat_Local_Data`)

| Artifact Type | Version | Stage Path | Size (Bytes) | SHA-256 Prefix |
| --- | :---: | --- | ---: | --- |
| `CONSOLIDATED_CUSTOMER_JSON` | `v2` (`is_latest=1`) | `02_extracted_json\consolidated_client-gov-emp-20l_AY_2026_27_v2.json` | `763,239` | `bcaa44e55be59c8e` |
| `CONSOLIDATED_CUSTOMER_JSON` | `v1` (preserved) | `02_extracted_json\consolidated_client-gov-emp-20l_AY_2026_27_v1.json` | `763,173` | `ad814a1750fcf4ad` |
| `CONSOLIDATED_WORKPAPER_EXCEL` | `v2` (`is_latest=1`) | `03_extracted_excel\consolidated_client-gov-emp-20l_AY_2026_27_v2.xlsx` | `66,656` | `96594d7538b3bdb1` |
| `CONSOLIDATED_WORKPAPER_EXCEL` | `v1` (preserved) | `03_extracted_excel\consolidated_client-gov-emp-20l_AY_2026_27_v1.xlsx` | `69,273` | `16cbc481fddbd45b` |
| `EXTRACTED_JSON` (Form 16 Part A) | `v2` | `02_extracted_json\doc-ZZZPK0000Z-form_16-1796472378841_01_Form_16_Part_A_v2.extracted.json` | `48,387` | `6554239b29b800e5` |
| `DOCUMENT_EXTRACTED_EXCEL` (Form 16 Part A) | `v1` | `03_extracted_excel\doc-ZZZPK0000Z-form_16-1796472378841_01_Form_16_Part_A_v1.extracted.xlsx` | `15,614` | `d5253e232580b4da` |
| `DOCUMENT_EXTRACTED_EXCEL` (Form 16 Part B) | `v1` | `03_extracted_excel\doc-ZZZPK0000Z-form_16-1796472379056_02_Form_16_Part_B_v1.extracted.xlsx` | `22,854` | `10ab783546216b84` |
| `DOCUMENT_EXTRACTED_EXCEL` (Form 16A Non-Sal) | `v1` | `03_extracted_excel\doc-ZZZPK0000Z-form_16-1796472379181_03_Form_16A_Bank_Interest_Q4_v1.extracted.xlsx` | `11,995` | `51866ed74644ecd7` |
| `DOCUMENT_EXTRACTED_EXCEL` (26AS Initial) | `v1` | `03_extracted_excel\doc-ZZZPK0000Z-form_26as-1796472379349_04_Form_26AS_Initial_v1.extracted.xlsx` | `14,378` | `df53e131e2570eb7` |
| `DOCUMENT_EXTRACTED_EXCEL` (26AS Corrected) | `v1` | `03_extracted_excel\doc-ZZZPK0000Z-form_26as-1796472380441_04_Form_26AS_Corrected_v1.extracted.xlsx` | `14,416` | `f988738cc256f663` |
| `DOCUMENT_EXTRACTED_EXCEL` (Bank Statement) | `v1` | `03_extracted_excel\doc-ZZZPK0000Z-bank_statement-1796472379555_07_Bank_Statement_Full_Year_v1.extracted.xlsx` | `16,793` | `54de83d3128f201f` |
| `DOCUMENT_EXTRACTED_EXCEL` (All 12 PaySlips + AIS/TIS/Int/FD/GPF/Checklist/Note) | `v1` each | `03_extracted_excel\doc-ZZZPK0000Z-*_v1.extracted.xlsx` (`25` workbooks total) | `11,676`–`18,389` | All verified in SQLite |

---

## 3. Verified Field Comparisons, Strict Nulls & Excel-JSON Parity

Verified directly by loading the generated JSON and `.xlsx` files via `json.loads` and `openpyxl.load_workbook`:

| Metric / Field | Source PDF / Canonical Origin | Persisted JSON (`consolidated_*.json` / `*.extracted.json`) | Integer Paise (`*_paise`) | Persisted Excel Cell Value & Type |
| --- | --- | ---: | ---: | --- |
| `part_b.salary_us_17_1` | `02_Form_16_Part_B.pdf` | `2,000,000.0` (`EXTRACTED`) | `200000000` | `2000000` (numeric `#,##0.00`) |
| `part_b.perquisites_us_17_2` | Explicit `Rs. 0.00` in Form 16 Part B | `0.0` (`CONFIRMED_ZERO`) | `0` | `0` (`CONFIRMED_ZERO`) |
| `part_b.salary_components_optional.basic_pay` | Not separately itemized in Part B | `null` (`UNKNOWN`) | Absent / omitted | `None` (truly blank cell; Status=`UNKNOWN`) |
| `form_16a.amount_paid_credited` / `tax_deposited` | `03_Form_16A_Bank_Interest_Q4.pdf` (`NON_SALARY`) | `60,000.0` / `6,000.0` (`OTHER_PROOF`) | `6000000` / `600000` | `60000.0` / `6000.0` (`Non_Salary_TDS_16A`) |
| `form_26as` Initial vs Corrected | Separate versions `INITIAL` (`196,400.0`) & `CORRECTED` (`198,400.0`) | Isolated inside `form_26as_version_isolation.versions` | `19640000` (unverified initial) / `19840000` (after verification) | Shown separately in `Form_26AS_Tax_Credits` (never summed) |
| `income_summary.fd_interest` / `savings_interest` | `08_Bank_Interest_Certificate.pdf`, AIS/TIS | `60,000.0` / `4,000.0` (total OS `64,000.0`) | `6000000` / `400000` (`6400000`) | `Interest_Income` (`60000.0`, `4000.0`) |
| `classified_non_revenue_items.fd_principal_transfer_non_income` | `09_Fixed_Deposit_Advice.pdf`, Bank Statement | `800,000.0` (`NON-INC-FD-PRINCIPAL`) | N/A (excluded non-income) | `800000.0` (`NON_INCOME_PRINCIPAL_EXCLUDED`) |
| `income_summary.income_pgbp` / `gross_turnover` | Salaried individual bank credits excluded | `0.0` / `0.0` (`NOT_APPLICABLE`) | `0` | `0.0` (`NOT_APPLICABLE`) |
| `income_summary.gross_total_income` / `total_taxable_income` | Normalized canonical computation (115BAC) | `2,064,000.0` / `1,989,000.0` | `206400000` | Matches `Tax Computation` & `Tax_Computation` (`1989000.0`, tax `197800.0`, cess `7912.0`, liability `205712.0`) |
| `bank_statement.transactions` (42 rows) | `07_Bank_Statement_Full_Year.pdf` | 42 transactions; `debit=800,000.0`, `credit=null` on Row 1 | — | Row 1 Date `datetime` (`yyyy-mm-dd`), Debit=`800000`, Credit=`None` (blank) |
| `deductions.sec_80c` (GPF) | `10_GPF_Contribution_Statement.pdf` | `144,000.0` (`DED-GPF-80C` gross) | `14400000` | `Deductions_GPF_Schedule` 12 monthly rows + `=SUM(C4:C15)` -> `144000` |

> **Consolidated Workbook Tabs (`34` worksheets):** `Executive Summary` (Tab 0), `Filing Worksheet` (Tab 1), `Customer Information`, `Document Register`, `Extracted Financial Data`, `Salary Income`, `House Property`, `Business Revenue`, `Business Expenses`, `Profit and Loss`, `Balance Sheet`, `Other Income`, `Deductions`, `Tax Credits and Payments`, `Tax Computation`, `Validation Findings`, `Reconciliation`, `ITR Field Mapping`, `Source Evidence`, `CA Corrections`, `Taxpayer_Profile`, `Form_16_Salary_TDS`, `Salary_TDS_BINs`, `Salary_Slips_Schedule`, `Non_Salary_TDS_16A`, `Form_26AS_Tax_Credits`, `AIS_TIS_Financials`, `Bank_Transactions`, `Interest_Income`, `Deductions_GPF_Schedule`, `3Way_Reconciliation`, `Tax_Computation`, `Financial_Insights_Advisory`, `Audit_Trail`.

---

## 4. Persistence Across Restarts, Review Lock, Security & Mutation Proof

Verified directly inside [test_phase3_excel_json_persistence_acceptance.py](file:///D:/projects/ca%20Bharat/backend/tests/test_phase3_excel_json_persistence_acceptance.py):
1. **Non-Overwriting Review Lock:** Correcting a field marks the new `EXTRACTED_JSON` artifact as `v2` (`review_locked = True`, `supersedes_artifact_id = v1.id`) while preserving `v1` untouched on disk. Calling `TaxpayerRepository.register_generated_artifact(..., allow_new_reviewed_version=False)` on a `review_locked` artifact raises `ValueError`.
2. **Engine Restart Survival:** Disposing the SQLAlchemy engine and opening a fresh `Session` confirms persisted `DBGeneratedArtifact` rows and stage files remain readable and downloadable.
3. **RBAC & Cross-Tenant Guard (`403`):** Firm B CA Partner receives `403 Forbidden` on Firm A's consolidated JSON, Excel workpaper, individual document JSON/Excel, and artifact download endpoints.
4. **Formula Injection Prevention:** CSV cells `=CMD|' /C calc'!A0` and `+MALICIOUS_HEADER` are prefixed with `'` inside persisted Excel workbooks (`'=CMD...`).
5. **Mutation Proof:** Uploading synthetic Form 16 Part A (`TDS = 3,15,000.00`) and Part B (`Salary 17(1) = 28,50,000.00`, `Perquisites = 0.00`, omitted `basic_pay`) under the exact same filenames (`01_Form_16_Part_A.pdf`, `02_Form_16_Part_B.pdf`) yields mutated values across individual JSON (`285000000` paise, `perquisites = 0.0`, `basic_pay = null`), consolidated JSON (`2850000.0`, `315000.0`), and consolidated Excel (`Salary Income` & `Tax Credits and Payments`).

---

## 5. Final Verification Suite Results

| Check Suite | Command | Result |
| --- | --- | --- |
| Phase 03 Acceptance & Mutation Suite | `python -m pytest backend/tests/test_phase3_excel_json_persistence_acceptance.py -v` | **2 passed, 1 warning in 7.88s** |
| Full Backend Regression Suite | `python -m pytest backend/tests -q` | **121 passed, 1 warning in 95.61s** |
| Frontend Unit & Integration Suite | `npm test` (`vitest run`) | **14 test files passed (47 tests) in 14.55s** |
| Frontend Production Build | `npm run build` (`vite build`) | **Built cleanly in 584ms (`608 modules transformed`)** |

> **Scope Boundary:** Phase 03 Persistent Excel & JSON Financial Data is complete and verified. Next phase (e.g., Phase 04 Validation & Reconciliation Rules or final Filing/ITR preparation enhancements) has **not** been started, and Git changes remain uncommitted awaiting owner approval.
