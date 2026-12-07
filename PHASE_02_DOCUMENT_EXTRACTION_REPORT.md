# PHASE 02 — REAL FINANCIAL DOCUMENT CLASSIFICATION & EXTRACTION REPORT

**Date:** 2026-12-07
**Project:** CA Bharat AI (`D:\projects\ca Bharat`)
**Primary Acceptance Fixture:** `D:\projects\ca Bharat\backend\tests\fixtures\gov_emp_20l_pack\Government_Employee_20L\` (`CA_Bharat_AI_Government_Employee_20L_Document_Pack.zip`)
**Preserved Baseline Datasets:** Original V1, V2, and V3 fixtures (`demo_data/`, `Sample_Tax_Documents_For_Testing/`, `backend/sample_data/`) and Phase 01 local vault (`D:\CA_Bharat_Local_Data\`) kept intact.
**Runtime Policy Compliance:** 100% local extraction (zero external AI API calls; `qa_expected/*.json` never loaded by runtime code; Git working tree left uncommitted awaiting owner approval).

---

## 1. Local Extraction & OCR Environment Status

| Component | Detected / Active State | Notes |
| --- | --- | --- |
| PyMuPDF (`fitz`) | Active (`PYMUPDF_PDFPLUMBER`) | Used for text, coordinate search (`search_for`), raster rendering, and PDF password unlocking (`authenticate`) |
| `pdfplumber` | Active (`PYMUPDF_PDFPLUMBER`) | Used for multi-page structured tables and cell extraction |
| `openpyxl` | Active (`OPENPYXL`) | Used for `.xlsx` / `.xlsm` extraction with `worksheet_cell` citations |
| Python `csv` | Active (`CSV`) | Used for `.csv` extraction with `table_row` citations |
| Tesseract OCR CLI (`tesseract.exe`) | Not installed (`tesseract_installed: false`, `tesseract_path: null`) | Checked via `local_ocr.get_ocr_status()` |
| Native Offline Local OCR (`Windows.Media.Ocr.OcrEngine`) | **Active** (`available: true`, `active_engine: "WINDOWS_MEDIA_OCR"`, `windows_ocr_available: true`, languages: `["en-GB", "en-US"]`) | Executed locally offline via `backend/app/parsers/local_ocr.py`; auto-attempts `0°`, `90°`, `270°`, `180°` orientations on low-confidence scans and reconstructs spatial rows from bounding boxes |
| Runtime OCR Diagnostics Endpoint | `GET /api/storage/health` | Exposes live `ocr_status` payload from `get_ocr_status()` without silently faking availability |
| External LLM Transmission | Disabled / Blocked | `_layer1_optional_llm` returns `None` locally unless an explicitly offline/local endpoint is configured; zero customer document data leaves the laptop |

---

## 2. Supported Document Types & Content-First Classifier

Implemented in [doc_classifier.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/doc_classifier.py) (`classify_document_content`) and wired into [gst_bill_extractor.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/gst_bill_extractor.py) and [routes_documents.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_documents.py):

- **17 Core Canonical Classes (`ALL_SUPPORTED_DOC_TYPES`):** `FORM_16_PART_A`, `FORM_16_PART_B`, `COMBINED_FORM_16`, `FORM_16A`, `FORM_16B`, `FORM_26AS`, `AIS`, `TIS`, `BANK_STATEMENT`, `BANK_INTEREST_CERTIFICATE`, `FIXED_DEPOSIT_ADVICE`, `SALARY_SLIP`, `GPF_STATEMENT`, `FINANCIAL_STATEMENT`, `GST_INVOICE`, `BUSINESS_PROFESSIONAL_INVOICE`, `SUPPORTING_CERTIFICATE` (plus GST/Capital Gains subtypes `GSTR_1_OUTWARD`, `GSTR_3B_SUMMARY`, `GSTR_2B_ITC`, `GST_SALES_INVOICE`, `GST_PURCHASE_BILL`, `GST_EXPENSE_BILL`, `CAPITAL_GAINS_STATEMENT`).
- **Filename-Independent Blind Classification Check:** Tested across all **24 PDFs** in `Government_Employee_20L/` using `filename="blind_probe.bin"`:
  - `upload_first/01_Form_16_Part_A.pdf` (2 pages) -> `FORM_16_PART_A` (`FORM_16`, confidence `0.97`)
  - `upload_first/02_Form_16_Part_B.pdf` (3 pages) -> `FORM_16_PART_B` (`FORM_16`, confidence `0.97`)
  - `upload_first/03_Form_16A_Bank_Interest_Q4.pdf` (2 pages) -> `FORM_16A` (`OTHER_PROOF`, confidence `0.98` — isolated from salary TDS)
  - `upload_first/04_Form_26AS_Initial.pdf` (2 pages) -> `FORM_26AS` (`FORM_26AS`, confidence `0.97`)
  - `follow_up/04_Form_26AS_Corrected.pdf` (2 pages) -> `FORM_26AS` (`FORM_26AS`, confidence `0.97`)
  - `upload_first/05_AIS.pdf` (1 page) -> `AIS` (`AIS`, confidence `0.97`)
  - `upload_first/06_TIS.pdf` (1 page) -> `TIS` (`TIS`, confidence `0.97`)
  - `upload_first/07_Bank_Statement_Full_Year.pdf` (3 pages) -> `BANK_STATEMENT` (`BANK_STATEMENT`, confidence `0.95`)
  - `upload_first/08_Bank_Interest_Certificate.pdf` (1 page) -> `BANK_INTEREST_CERTIFICATE` (`OTHER_PROOF`, confidence `0.96`)
  - `upload_first/09_Fixed_Deposit_Advice.pdf` (1 page) -> `FIXED_DEPOSIT_ADVICE` (`OTHER_PROOF`, confidence `0.96`)
  - `upload_first/10_GPF_Contribution_Statement.pdf` (1 page) -> `GPF_STATEMENT` (`INVESTMENT_PROOF`, confidence `0.96`)
  - `upload_first/salary_slips/01_PaySlip_2025-04.pdf` .. `12_PaySlip_2026-03.pdf` (12 × 1 page) -> `SALARY_SLIP` (`OTHER_PROOF`, confidence `0.96`)
  - `follow_up/Payroll_TDS_Correction_Note.pdf` (1 page) -> `SUPPORTING_CERTIFICATE` (`OTHER_PROOF`, confidence `0.94`)
  - `onboarding/Client_Intake_and_Document_Checklist.pdf` (2 pages) -> `SUPPORTING_CERTIFICATE` (`OTHER_PROOF`, confidence `0.94`)
- **Uncertain & Manual Override Flow:** Content lacking structural markers returns `document_type="UNCLASSIFIED"`, `uncertain=True`, and `alternative_candidates`. Upload supports `manual_document_type` form field, and `PATCH /api/documents/{doc_id}/classification` allows CAs to override classification (`classification_source: "MANUAL_OVERRIDE"`).

---

## 3. Architecture Summary (Modules Added & Updated)

### Created Modules
- [local_ocr.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/local_ocr.py) — Tesseract binary probe + offline WinRT `Windows.Media.Ocr` runner, rotation recovery, PDF-point coordinate scaling, `get_ocr_status()`.
- [doc_classifier.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/doc_classifier.py) — Top non-boilerplate heading & table-structure classifier across all Phase 02 document classes.
- [evidence_builder.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/evidence_builder.py) — Canonical `field_evidence` envelope builder (`field_key`, `raw_label`, `raw_source_text`, `normalized_value`, `document_id`, `filename`, `page_number`, `bounding_box`, `table_row`, `worksheet_cell`, `extraction_method`, `parser_version="2.0.0-phase2"`, `processing_status`).
- [pdf_utils.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/pdf_utils.py) — Watermark token scrubber (`strip_watermark_tokens`, cleaning diagonal `TEST SPECIMEN` glyph artifacts while preserving `Q1..Q4` and booking statuses `F`/`P`), INR parser preserving `None` vs explicit `0.0`, PDF password unlocking, OCR fallback, and Y-sorted OCR table row reconstruction.
- [bank_payroll_parser.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/bank_payroll_parser.py) — Multi-page deterministic parser for `BANK_STATEMENT`, `BANK_INTEREST_CERTIFICATE`, `FIXED_DEPOSIT_ADVICE`, `SALARY_SLIP`, `GPF_STATEMENT`, and `SUPPORTING_CERTIFICATE` (Payroll TDS Correction Note).
- [test_phase2_document_extraction_acceptance.py](file:///D:/projects/ca%20Bharat/backend/tests/test_phase2_document_extraction_acceptance.py) — Phase 02 OCR, classification, end-to-end fixture, provenance, immutability, mutation, password/corrupt PDF, and spreadsheet acceptance test suite.

### Modified Modules
- [form16_parser.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/form16_parser.py) — Form 16 Part A (quarterly rows, independent annual totals, 12 Form 24G/BIN records), multi-page Form 16 Part B (17(1), Sec 10, Sec 16, Chapter VI-A gross/qualifying/deductible, employer tax computation flagged `is_employer_computation_only=True`), and strict `FORM_16A` isolation (`tds_classification="NON_SALARY"`, `part_a` omitted).
- [form26as_parser.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/form26as_parser.py) — Assessee name extraction fix, `INITIAL` vs `CORRECTED` statement versioning (`is_corrected_statement`, `statement_as_on`), deductor totals, and full per-transaction booking extraction (`13` rows per file), never summing initial and corrected versions.
- [ais_tis_parser.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/ais_tis_parser.py) — Separate `AIS` vs `TIS` `source_type`, Part B1 `tds_tcs_entries`, Part B2 `sft_entries` (`overlaps_with="TDS-194A"`), exact `feedback_status` (`"No feedback"`), and overlap-safe totals.
- [structured_doc_extractor.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/structured_doc_extractor.py) & [hybrid_extractor.py](file:///D:/projects/ca%20Bharat/backend/app/parsers/hybrid_extractor.py) — Local OCR fallback, `BankAndPayrollExtractor` delegation, spatial OCR row reconstruction, and structured `field_evidence` generation for PDF/Image/XLSX/CSV.
- [routes_documents.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_documents.py) & [routes_storage.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_storage.py) — `FORM_16A` routed to `OTHER_PROOF` (non-salary), `manual_document_type` & `document_password` upload params, `PATCH /api/documents/{doc_id}/classification`, `document_id` stamping onto `field_evidence`, fail-closed `PARSING_FAILED` on locked/corrupt PDFs, and `/api/storage/health` OCR status.

---

## 4. Field-by-Field Extraction & Source Page Evidence (`Government_Employee_20L`)

| Source File (Pages) | Document Type | Key Extracted Fields & Values | Evidence & Source Citations |
| --- | --- | --- | --- |
| `01_Form_16_Part_A.pdf` (2 pp.) | `FORM_16_PART_A` | `certificate_no`: `"TEST-SAL-2026-001"`, `employer_tan`: `"PNET00000Z"`, `employee_pan`: `"ZZZPK0000Z"`, `period`: `01/04/2025`–`31/03/2026`, `quarters`: 4 (`Q1`–`Q4`), `bin_records`: **12** Form 24G vouchers (`TEST24G01`..), `reported_annual_totals`: paid `2,000,000.0`, TDS deducted/deposited `192,400.0` | `5` top-level `field_evidence` entries on Page 1 (e.g. `bbox=[418.25, 293.52, 443.0, 305.53]`, `PYMUPDF_PDFPLUMBER`) + `page_number`/`table_row` per BIN row across pages 1–2 |
| `02_Form_16_Part_B.pdf` (3 pp.) | `FORM_16_PART_B` | `salary_us_17_1`: `2,000,000.0`, `perquisites_us_17_2`: `0.0`, `gross_salary`: `2,000,000.0`, `standard_deduction_us_16ia`: `75,000.0`, `income_chargeable_under_salaries`: `1,925,000.0`, `chapter_via_schedule` 80C gross: `144,000.0` / deductible: `0.0`, `opting_out_115bac`: `"NO"`, `tax_on_total_income`: `185,000.0`, `health_and_education_cess`: `7,400.0`, `net_tax_payable`: `192,400.0`, `is_employer_computation_only`: `True`; `salary_components_optional`: all `None` | `60` `field_evidence` records spanning **Pages [1, 2, 3]** (e.g. `part_b.salary_us_17_1` at Page 1 `bbox=[518.0, 228.52, 554.0, 240.53]`) |
| `03_Form_16A_Bank_Interest_Q4.pdf` (2 pp.) | `FORM_16A` | `tds_classification`: `"NON_SALARY"`, `is_salary_tds`: `False`, `part_a` omitted, `certificate_reference`: `"TEST-FD-Q4-001"`, `deductor_tan`: `"PNET00001Z"`, `section`: `"194A"`, `quarter`: `"Q4"` (`TEST26Q04`), `amount_paid_credited`: `60,000.0`, `tax_deducted`/`tax_deposited`: `6,000.0`, `cin_challans`: `1` (`TEST-BSR`, `TEST-CIN-01`) | `3` `field_evidence` entries on Page 1 + `payment_transactions` (Page 1 `table_row=3`) & `cin_challans` (Page 2 `table_row=3`) |
| `04_Form_26AS_Initial.pdf` (2 pp.) | `FORM_26AS` | `statement_version`: `"INITIAL"`, `statement_as_on`: `"11/06/2026"`, `taxpayer_name`: `"Vikram Kulkarni"`, Salary TAN `PNET00000Z` deposited: **`190,400.0`** (`UNMATCHED`), Non-salary 194A TAN `PNET00001Z` deposited: `6,000.0`, `total_tax_deducted`: `198,400.0`, `total_tax_deposited`: **`196,400.0`**, `transactions`: **13** | `6` `field_evidence` entries on Page 1 + `page_number`/`table_row` per Part A transaction (`165,000.0` / `16,000.0`, `booking_status="F"`, etc.) |
| `follow_up/04_Form_26AS_Corrected.pdf` (2 pp.) | `FORM_26AS` | `statement_version`: `"CORRECTED"`, `is_corrected_statement`: `True`, `statement_as_on`: `"20/06/2026"`, Salary TAN `PNET00000Z` deposited: **`192,400.0`** (`MATCHED`), Non-salary 194A deposited: `6,000.0`, `total_tds_credit_claimed`: **`198,400.0`**, `transactions`: **13** | Uploaded as `version_number=2` without summing Initial & Corrected totals; `6` `field_evidence` entries + 13 row citations |
| `05_AIS.pdf` (1 p.) | `AIS` | `source_type`: `"AIS"`, `tds_tcs_entries`: **2** (`TDS-192` `2,000,000.0`/`192,400.0`, `TDS-194A` `60,000.0`/`6,000.0`), `sft_entries`: **2** (`SFT` term deposit interest `60,000.0` flagged `overlaps_with="TDS-194A"`, savings interest `4,000.0`), `feedback_status`: `"No feedback"`, `total_reported_income`: `2,064,000.0`, `total_tds_reported`: `198,400.0` | `4` `field_evidence` entries on Page 1 (`ais.TDS-192` `bbox=[360.0, 244.52, 396.0, 256.53]`, `ais.TDS-194A`, SFTs) |
| `06_TIS.pdf` (1 p.) | `TIS` | `source_type`: `"TIS"`, `tis_source_wise_summary`: 3 entries (`Salary` `2,000,000.0`, `Deposit interest` `60,000.0`, `Savings interest` `4,000.0`), `total_reported_income`: `2,064,000.0` | `4` `field_evidence` entries on Page 1 (`tis.TDS-192` `bbox=[365.0, 192.52, 401.0, 204.53]`, etc.) |
| `07_Bank_Statement_Full_Year.pdf` (3 pp.) | `BANK_STATEMENT` | `opening_balance`: `850,000.0`, `closing_balance`: `269,100.0`, `total_credits`: `1,719,100.0`, `total_debits`: `2,300,000.0`, `salary_credits_identified`: `1,661,100.0`, `savings_interest_credits_identified`: `4,000.0`, `non_income_fd_principal_transfers`: `800,000.0`, `transaction_count`: **42**, `running_balance_reconciled`: `True` | `7` `field_evidence` summary citations + `page_number`/`table_row` per transaction across Pages 1–3 (`debit`/`credit` preserved as `None` when blank in table) |
| `08_Bank_Interest_Certificate.pdf` (1 p.) | `BANK_INTEREST_CERTIFICATE` | `fd_gross_interest`: `60,000.0` (`TEST-FD-001`, principal `800,000.0`, `7.50%`), `savings_interest_credits`: 4 quarterly entries = `4,000.0`, `total_gross_interest`: `64,000.0`, `total_tds`: `6,000.0`, `net_interest_credited`: `58,000.0` | `5` `field_evidence` entries on Page 1 (`PYMUPDF_PDFPLUMBER`) |
| `09_Fixed_Deposit_Advice.pdf` (1 p.) | `FIXED_DEPOSIT_ADVICE` | `deposit_reference`: `"TEST-FD-001"`, `principal_amount`: `800,000.0`, `fy_gross_interest`: `60,000.0`, `tds_on_annual_payout`: `6,000.0`, `net_interest_credit`: `54,000.0`, `is_principal_transfer_non_income`: `True` | `5` `field_evidence` entries on Page 1 (`PYMUPDF_PDFPLUMBER`) |
| `10_GPF_Contribution_Statement.pdf` (1 p.) | `GPF_STATEMENT` | `gpf_reference`: `"TEST-GPF-001"`, `monthly_contributions`: **12** months (`Apr 2025`..`Mar 2026` at `12,000.0`/mo), `total_subscription`: `144,000.0` | `14` `field_evidence` entries & `14` citations on Page 1 |
| `salary_slips/01..12_PaySlip_*.pdf` (12 × 1 p.) | `SALARY_SLIP` | 12-month sum: `basic_pay`: `1,200,000.0`, `dearness_allowance`: `618,000.0`, `hra`: `180,000.0`, `other_taxable_allowance`: `2,000.0`, `gross_salary`: `2,000,000.0`, `gpf_subscription`: `144,000.0`, `professional_tax`: `2,500.0`, `tds_deducted`: `192,400.0`, `net_pay_credited`: `1,661,100.0` | `132` `field_evidence` entries & `132` citations (`11` per monthly PDF slip) |
| `follow_up/Payroll_TDS_Correction_Note.pdf` (1 p.) | `SUPPORTING_CERTIFICATE` | `march_tds_initial`: `14,400.0`, `march_tds_corrected`: `16,400.0`, `annual_tds_initial`: `190,400.0`, `annual_tds_corrected`: `192,400.0`, `difference_to_resolve`: **`2,000.0`** | `1` `field_evidence` entry + 3 structured line items on Page 1 |

---

## 5. Expected vs Actual Verification (`qa_expected/expected_values.json`)

Every extracted benchmark value in `test_phase2_government_employee_pack_end_to_end_and_evidence` matched `expected_values.json` exactly with **0 discrepancies**:

| Canonical Metric | Expected (`qa_expected`) | Actual Extracted | Source Document(s) | Match |
| --- | ---: | ---: | --- | --- |
| `gross_salary` | `2,000,000` | `2,000,000.0` | Form 16 Part A/B, AIS, TIS, 12 Salary Slips | Exact |
| `basic_pay` | `1,200,000` | `1,200,000.0` | 12 Salary Slips sum | Exact |
| `dearness_allowance` | `618,000` | `618,000.0` | 12 Salary Slips sum | Exact |
| `hra_received` | `180,000` | `180,000.0` | 12 Salary Slips sum | Exact |
| `other_taxable_allowance` | `2,000` | `2,000.0` | 12 Salary Slips sum | Exact |
| `standard_deduction` | `75,000` | `75,000.0` | Form 16 Part B Sec 16(ia) | Exact |
| `income_chargeable_salary` | `1,925,000` | `1,925,000.0` | Form 16 Part B | Exact |
| `gpf_subscription` | `144,000` | `144,000.0` | GPF Statement, 12 Slips, Part B 80C gross | Exact |
| `professional_tax_paid` | `2,500` | `2,500.0` | 12 Salary Slips sum | Exact |
| `chapter_vi_a_deduction_new_regime` | `0` | `0.0` | Form 16 Part B Sec 80C deductible | Exact |
| `net_salary_bank_credits` | `1,661,100` | `1,661,100.0` | 12 Salary Slips sum & Bank Statement salary credits | Exact |
| `fd_interest_gross` | `60,000` | `60,000.0` | Bank Interest Cert, Form 16A, AIS, TIS | Exact |
| `savings_interest` | `4,000` | `4,000.0` | Bank Interest Cert, Bank Statement, AIS, TIS | Exact |
| `income_other_sources` | `64,000` | `64,000.0` | Bank Interest Cert & AIS/TIS non-overlapping sum | Exact |
| `salary_tds_form16` | `192,400` | `192,400.0` | Form 16 Part A (12 BINs), Part B, 12 Slips | Exact |
| `initial_salary_tds_deposited_26as` | `190,400` | `190,400.0` | Form 26AS Initial (TAN `PNET00000Z`) | Exact |
| `corrected_salary_tds_deposited_26as` | `192,400` | `192,400.0` | Form 26AS Corrected (TAN `PNET00000Z`) | Exact |
| `initial_salary_tds_difference` | `2,000` | `2,000.0` | Payroll TDS Correction Note | Exact |
| `bank_tds` | `6,000` | `6,000.0` | Form 16A (`194A`), Interest Cert, 26AS, AIS | Exact |
| `corrected_total_tds_credit` | `198,400` | `198,400.0` | Form 26AS Corrected (`192,400 + 6,000`) | Exact |
| `bank_opening_balance` | `850,000` | `850,000.0` | Bank Statement Full Year | Exact |
| `bank_closing_balance` | `269,100` | `269,100.0` | Bank Statement Full Year | Exact |
| `bank_credits` | `1,719,100` | `1,719,100.0` | Bank Statement Full Year (42 txns) | Exact |
| `bank_debits` | `2,300,000` | `2,300,000.0` | Bank Statement Full Year (42 txns) | Exact |
| `fd_principal_transfer_non_income` | `800,000` | `800,000.0` | Bank Statement & Fixed Deposit Advice | Exact |

---

## 6. Unsupported / Failure Handling, Missing Values & Audit Immutability

- **Unknown / Missing Fields vs Explicit Zero (`0.0`):** In Form 16 Part B (`salary_components_optional`), bank debit/credit blank cells, and missing totals, absent source values stay `None` (`null` in JSON) with `processing_status="MISSING_IN_SOURCE"` rather than being coerced to `0.0`. Explicit `"Rs. 0.00"` source entries (e.g., perquisites, 80C deductible under 115BAC) parse strictly as `0.0`.
- **Password-Protected PDFs:** Uploading an AES-256 encrypted PDF without `document_password` fails closed cleanly with `processing_status="PARSING_FAILED"`. Supplying valid `document_password` unlocks and extracts normally (`total_tax_deducted=112,000.0`, `PARSED`).
- **Corrupt / Unreadable PDFs:** Uploading invalid PDF bytes (`NOT_A_VALID_PDF_BYTES_12345`) returns `processing_status="PARSING_FAILED"` without crashing or fabricating values.
- **CA Correction Immutability:** `PATCH /api/documents/{doc_id}/fields/{field_key}` preserves original `extracted_data` (`2,000,000.0`) untouched while recording the override (`2,050,000.0`) + mandatory reason separately in `corrected_fields`.
- **De-Duplication (`409`):** Re-uploading an identical file SHA-256 within the same case when `reject_duplicate=true` returns HTTP `409`.
- **Spreadsheets (`XLSX` & `CSV`):** `openpyxl` ledger upload extracts `4,250.50` with `worksheet_cell` provenance; `csv` expense upload extracts `120,000.0` with `table_row` provenance.

---

## 7. Mutation & Adversarial Verification Results

Executed inside `backend/tests/test_phase2_document_extraction_acceptance.py`:
1. **Scanned Image-Only PDF (`test_phase2_local_ocr_and_rotated_scanned_pdf`):** Rendered `08_Bank_Interest_Certificate.pdf` at 200 DPI into a pure raster image-only PDF (verified 0 embedded text characters). Extracted via `WINDOWS_MEDIA_OCR` with `extraction_method="OCR_WINDOWS_MEDIA"`, recovering `"Vikram Kulkarni"`, `"64,000"`, and `"60,000"`.
2. **90°-Rotated Scan Recovery:** Rotated raster PNG 90 degrees (`ROTATE_90`) and verified automatic orientation detection (`rotation_applied=270`) recovered `"64,000"` accurately.
3. **Mutated Form 16 Part A with Original Fixture Filename (`01_Form_16_Part_A.pdf`):** Changed TDS to `2,85,000.00` and TAN to `DELM99999Z`; extracted `285000.0` and `"DELM99999Z"` (proving zero filename/fixture hardcoding).
4. **Mutated Form 16 Part B (`02_Form_16_Part_B.pdf` filename):** Changed Salary 17(1) to `24,50,000.00`, Perquisites 17(2) to `0.00`, omitted `basic_pay`; extracted `2450000.0`, `0.0`, `net_tax_payable=309400.0`, and `basic_pay=None`.
5. **Mutated Form 26AS (`04_Form_26AS_Initial.pdf` filename):** Changed Salary TDS to `2,85,000.00` and FD Interest/TDS to `95,000.00` / `9,500.00`; extracted `total_tds_credit_claimed=294500.0`.

---

## 8. Final Verification Test Results

| Check Suite | Command | Result | Notes |
| --- | --- | --- | --- |
| Phase 02 Acceptance Suite | `python -m pytest backend/tests/test_phase2_document_extraction_acceptance.py -v` | **4 passed, 1 warning in 10.18s** | Zero failures, zero skipped tests |
| Full Backend Regression Suite | `python -m pytest backend/tests -q` | **119 passed, 1 warning in 95.11s** | All Phase 01, Phase 02 & legacy tests green |
| Frontend Unit & Integration Suite | `npm test` (`vitest run`) | **14 test files passed (47 tests) in 20.00s** | Zero failures |
| Frontend Production Build | `npm run build` (`vite build`) | **Built in 647ms (608 modules transformed)** | Clean `dist/` output |

> **Scope Boundary & Next Phase:** Phase 02 Document Classification & Extraction is complete and verified. Excel workbook export (`03_extracted_excel/`), final tax computation / ITR mapping (`Phase 03`), and Git commit/push were **not** started per Phase 02 boundaries and owner-approval rules.
