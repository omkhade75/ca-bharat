# PHASE 05 — OFFICIAL ITR PREPARATION & FILLED FORM OUTPUT REPORT

**Date:** 2026-12-07  
**Project:** CA Bharat AI (`D:\projects\ca Bharat`)  
**Assessment Year:** `2026-27` (`FY 2025-26`, Income-tax Act, 1961 — `1961_AY2026_27`)  
**Local Vault Root:** `D:\CA_Bharat_Local_Data` (`sqlite:///D:/CA_Bharat_Local_Data/database/ca_bharat.db`)  
**Pre-Phase-05 Backup:** `D:\CA_Bharat_Local_Data\backups\ca_bharat_pre_phase05_20261207_134719.db`  
**Git & Scope Gate:** Phase 05 only; strictly local deterministic processing with zero external AI calls, zero `qa_expected` runtime data, and uncommitted Git tree awaiting owner approval.

---

## 1. Official Tax Resources Inventory (Task 1)

| Official Resource | Version / Date | Source URL | Local File Path (`backend/app/schemas/official_cbdt/ay_2026_27/`) | Size (Bytes) | Verified SHA-256 | Status |
| --- | --- | --- | --- | ---: | --- | --- |
| **Official CBDT ITR-1 JSON Schema** | `ITR-1_2026_Main_V1.1` (30 Jun 2026) | `https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-06/ITR-1_2026_Main_V1.1.json` | `ITR-1_2026_Main_V1.1.json` | `148,921` | `6a0ef9f64065431879dcc724869d8455a640bcf11279d1818eb19f11448ce763` | Downloaded & Checksum Verified |
| **Official CBDT ITR-1 Validation Rules PDF** | `V1.0` (15 May 2026, 22 pages) | `https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-05/CBDT_e-Filing_ITR%201_Validation%20Rules_AY%202026-27.pdf` | `CBDT_e-Filing_ITR_1_Validation_Rules_AY_2026-27.pdf` | `555,796` | `fd0e447af6c0a6ed43c29697722c4d469f42d5e7a0bad54e21bd4600803a100a` | Downloaded & Checksum Verified |
| **Official CBDT Schema Change / Corrigendum Doc** | `V1.1` (30 Jun 2026, 5 pages) | `https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-07/ITR%201_Schema%20change%20document_AY2026-27_V1.1.pdf` | `ITR_1_Schema_change_document_AY2026-27_V1.1.pdf` | `226,726` | `86fd1bcf287877b5a4c8ff091cc57ddcfd51d21fc41260eacec4ca070811b393` | Downloaded & Checksum Verified |
| **Official Blank Notified ITR-1 (SAHAJ) Gazette PDF & Schedule-IT Corrigendum** | Notifications `45/2026` (`G.S.R. 226(E)`, 30 Mar 2026) & `57/2026` (`G.S.R. 262(E)`, 11 Apr 2026) | `https://incometaxindia.gov.in/Pages/downloads/income-tax-return.aspx` | — | — | — | **BLOCKED** (`HTTP 403 Access Denied` via `errors.edgesuite.net`) |

> **Honesty & Blocker Disclosure:** Because `www.incometaxindia.gov.in` returned `HTTP 403 Access Denied` to automated clients, no blank notified Gazette ITR-1 PDF could be downloaded into local storage without violating access-control rules. Rather than inventing a Gazette PDF overlay layout or fabricating page coordinates, `ITR_1_Prepared.pdf` renders a structured official-schema preparation form strictly ordered by `ITR-1_2026_Main_V1.1.json` and `CBDT_e-Filing_ITR_1_Validation_Rules_AY_2026-27.pdf`, stamped transparently with `OFFICIAL_PDF_OVERLAY = UNAVAILABLE` and `DEMO DATA — NOT FOR FILING` (for synthetic profiles). Registry support for `ITR-1`..`ITR-4` schemas (`ay_2024_25` through `ay_2026_27`) is preserved, while `ITR-5`, `ITR-6`, and `ITR-7` remain explicitly unsupported (`supported_for_validation = False`).

---

## 2. ITR Eligibility Verification (Task 2)

Evaluated deterministically in [itr_selector.py](file:///D:/projects/ca%20Bharat/backend/app/engine/itr_selector.py) and [routes_itr.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_itr.py) (with fixed database `DBTaxCase` AY lookup `_resolve_case_ay`):
- **Taxpayer Entity & Status:** `INDIVIDUAL`, `RESIDENT` (`ROR`, not `RNOR`/`NRI`).
- **Income Heads Evaluated:** Salary (`₹2,000,000.00`), House Property (`0` properties `<= 2` AY 2026-27 cap), Business/Profession (`₹0.00`), Capital Gains (`₹0.00`), Other Sources (`₹64,000.00` = `₹60,000` FD + `₹4,000` Savings).
- **Ceilings & Disqualifiers:** Gross Total Income `₹2,064,000.00 <= ₹50,00,000`, Agricultural Income `<= ₹5,000`, zero foreign assets/foreign relief/unlisted equity/company directorship/deferred ESOP/brought-forward loss.
- **Confirmed Result:** **`ITR-1 (Sahaj)`** (rationale evaluated from statutory conditions, never occupation alone).

---

## 3. Complete Official Field Coverage Matrix (Task 3)

Generated programmatically from the verified `ITR-1_2026_Main_V1.1.json` Draft-04 schema inside [itr_schedule_registry.py](file:///D:/projects/ca%20Bharat/backend/app/registry/itr_schedule_registry.py) (`build_complete_itr1_field_inventory("2026-27")`), resolving every `$ref`, `allOf`, and repeating array `[]`:
- **Total Official Sections & Schedules Covered:** **`28` sections** (`542` schema entries, `448` leaf fields).
- **Mandatory Sections (`9`):** `CreationInfo`, `Form_ITR1`, `PersonalInfo`, `FilingStatus`, `ITR1_IncomeDeductions`, `ITR1_TaxComputation`, `TaxPaid`, `Refund`, `Verification`.
- **Conditional & Specialized Schedules (`19`):** `TDSonSalaries`, `TDSonOthThanSals`, `Schedule80C`, `ScheduleEA10_13A`, `Schedule80D`, `Schedule80E`, `Schedule80G`, `Schedule80GGA`, `Schedule80GGC`, `Schedule80DD`, `Schedule80U`, `Schedule80EE`, `Schedule80EEA`, `Schedule80EEB`, `ScheduleTDS3Dtls`, `ScheduleTCS`, `TaxPayments`, `LTCG112A`, `TaxReturnPreparer`.
- **Official Schema Mappings Upgraded for AY 2026-27 (`official_schema_validator.py` & `canonical_service.py`):**
  - `PersonalInfo.EmployerCategory`: Inferred `SGOV` (`State Public Works Department`).
  - `ITR1_IncomeDeductions`: Mapped `OthersInc.OthersIncDtlsOthSrc` itemization (`IFD = 60,000`, `SAV = 4,000`) and AY 2026-27 `TotalIncomeChargeableUnHP`.
  - `TDSonSalaries` + `TDSonOthThanSals`: Both populated from canonical `tds_entries` (`PNET00000Z` Salary TDS `₹192,400`, `PNET00001Z` 94A Interest TDS `₹6,000` on `₹60,000`, FY `'2025'`), enforcing CBDT Validation Rule P10 (`TDS1 + TDS2 == TaxPaid.TaxesPaid.TDS`) and Rule P13 (`Schedule80C` omitted & `Section80C = 0` under New Regime 115BAC).

---

## 4. Architecture & Generated Deliverables (Tasks 4–7)

Built [itr_preparation_service.py](file:///D:/projects/ca%20Bharat/backend/app/services/itr_preparation_service.py) and wired endpoints in [routes_filing.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_filing.py) (`GET /api/filing/itr1-inventory`, `POST /api/filing/client/{id}/prepare-itr1`, `GET /api/filing/client/{id}/itr1-prepared-pdf`, `itr1-preparation-json`, `itr1-worksheet`, `itr1-validation-report`) plus synthetic export blocks in `routes_clients.py` / `routes_filing.py`.

### Live Local Vault Artifacts (`D:\CA_Bharat_Local_Data`)
For `client-gov-emp-20l` (`Vikram Kulkarni`, Snapshot `v1`, Hash `3a934be23b90d9c1`), saved into `D:\CA_Bharat_Local_Data\firms\firm-sharma-01\client-gov-emp-20l_Vikram_Kulkarni\AY_2026_27\07_itr_preparation\`:

| Deliverable | File Size (Bytes) | SHA-256 Prefix | Verification Highlights |
| --- | ---: | --- | --- |
| `ITR_1_Prepared.pdf` | `186,638` | `844598b13256c52e` | Multi-page official-schema structured preparation form; `DEMO DATA — NOT FOR FILING` watermark on every page; blank unknown cells; review summary section; no fabricated signatures or ack no. |
| `ITR_1_Preparation.json` | `501,467` | `f77d40be8f3120f9` | Dual-representation JSON covering all `542` schema entries (`448` leaf fields) with strict JSON `null` (`None`) on unknown/conflict/NA/unsupported values and `0` on `CONFIRMED_ZERO`. |
| `ITR_1_Filing_Worksheet.xlsx` | `51,910` | `f598aa16fc510904` | Multi-sheet workbook (`Overview & Resources`, `Complete Field Inventory`, `Validation & Blocks`) with numeric formatting, blank unknown cells, and formula-injection sanitization; concise consolidated worksheet refreshed in `03_extracted_excel/`. |
| `ITR_1_Validation_Report.json` | `9,575` | `fb7e1718fc937e94` | Official Draft-04 & Category A rules check, explicit `portal_acceptance_disclaimer`, and export blocker audit. |
| `ITR_1_CA_Preparation_Report.md` | `11,875` | `54aea0612c902466` | CA preparation report summarizing eligibility, AY 2026-27 Sec 115BAC / 288B math, missing fields, and conflicts. |

### Dual-Representation Field Status Breakdown (`client-gov-emp-20l` Live Case & Finalized Test Case)
- **Live Vault (initial conflict state):** `EXTRACTED: 46`, `CALCULATED: 39`, `CONFIRMED_ZERO: 51`, `NOT_APPLICABLE: 144`, `MANUAL_INPUT_REQUIRED: 10`, `CONFLICT_AWAITING_REVIEW: 5` (`TaxPaid.TDS`, `TDSonSalaries` until Corrected 26AS CA review), `MISSING_REQUIRED: 57`, `UNSUPPORTED: 190` (`Schedule80G`..`TaxReturnPreparer`).
- **Missing Mandatory & Manual Fields Identified:** `PersonalInfo.Address.{ResidenceNo, LocalityOrArea, CityOrTownOrDistrict, PinCode}`, `PersonalInfo.AadhaarCardNo`, `Verification.Declaration.FatherName`, `Refund.BankAccountDtls` (placeholder IFSC/account where unverified), `ITR1_TaxComputation.IntrstPay.{IntrstPayUs234A, 234B, 234C, LateFilingFee234F}`, and `CreationInfo.SWCreatedBy` (unregistered vendor SW ID).
- **Official Filing Export Gate:** `official_export_allowed = False` for both `client-gov-emp-20l` (blocked by `SYNTHETIC_DEMO_CASE`, `MISSING_MANDATORY_FIELDS`, `UNRESOLVED_CONFLICTS`, `OFFICIAL_SCHEMA_VALIDATION_FAILED`, `CBDT_REGISTERED_SOFTWARE_ID_UNPROVISIONED`) and `/download-json` / `/export-offline-json` returning `HTTP 403`.
- **Non-Synthetic Eligible Profile Verified:** Confirmed full `Draft04Validator` + `OfficialSchemaValidator` pass (`schema_compliance_passed = True`, `category_a_validation_passed = True`, `passed = True`) inside `test_phase5_real_complete_itr1_payload_passes_official_draft04_schema`.

---

## 5. Actual Mapping & Regression Test Results (Task 8)

| Check Suite | Scope | Result |
| --- | --- | --- |
| **Phase 05 Acceptance Suite** (`backend/tests/test_phase5_official_itr_preparation.py`) | Official resources/checksums, Rule 12 eligibility, 542-node ITR-1 inventory, conflict vs finalized Gov Emp preparation, filled PDF watermark/blank checks, Excel worksheet, synthetic export 403, & clean Draft-04 pass | **`3 passed`**, `0 failed` |
| **Full Backend Regression Suite** (`python -m pytest backend/tests -q`) | All Phases 01–05, extraction, JSON/Excel persistence, validation, reconciliation, tax calculator, filing lifecycle, RBAC | **`127 passed`**, `1 warning` in `151.21s` |
| **Frontend Test Suite** (`npm test -- --run`) | All 14 Vitest files (`47 tests`) | **`14 passed` (`47 tests`)** in `15.33s` |
| **Frontend Build** (`npm run build`) | Production Vite bundle | **`608 modules`** built in `636ms` |

---

## 6. Remaining Statutory & Environment Limitations

1. **Gazette Blank Form PDF Unavailability:** `www.incometaxindia.gov.in` (`Notifications 45/2026 & 57/2026`) blocked automated downloads (`HTTP 403`), so `ITR_1_Prepared.pdf` is a structured schema-ordered preparation output rather than a blank Gazette PDF coordinate overlay.
2. **Registered CBDT Software Vendor ID (`^SW[0-9]{8}$`):** Not configured locally; `CreationInfo.SWCreatedBy` / `JSONCreatedBy` retain `UNREGISTERED_CA_BHARAT_LOCAL` and block live portal export unless provisioned.
3. **Portal Acceptance Boundary:** Passing local Draft-04 JSON Schema (`ITR-1_2026_Main_V1.1.json`) and Category-A validation checks does **not** constitute Income Tax e-Filing portal (`incometax.gov.in`) acceptance; actual submission and Section `234A`/`234B`/`234C`/`234F` computation still depend on portal pre-fill, filing date, and taxpayer e-verification.
4. **ITR-5, ITR-6, ITR-7:** Cataloged for notice transparency only and remain explicitly unsupported (`supported_for_validation = False`).
