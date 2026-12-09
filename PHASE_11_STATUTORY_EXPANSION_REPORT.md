# PHASE 11 — REMAINING ITR FORMS & STATUTORY FRAMEWORK REPORT

**Project:** CA Bharat AI  
**Baseline Commit:** `b7a58064ece879e63c7b67a2d53b9bdc1ffc2ece` (170 backend tests, 51 frontend tests passing)  
**Verified Final Status:** **182 backend tests passed (0 failed)** | **51 frontend tests passed (15 test files)** | **Production Vite build passed (609 modules)**  
**Git Status:** Phase 11 changes remain local & uncommitted awaiting owner review and explicit commit/push approval.  
**Data Governance:** Strictly local SQLite + AES-encrypted customer directories; zero Supabase, cloud storage, or external financial document APIs used.

---

## 1. Summary of Completed Phase 11 Modules

| Scope | Implemented Statutory Rules & Engine Coverage | Deliverables & Schema Status | Tests Verified |
|---|---|---|---|
| **ITR-1 to ITR-4 Statutory Gaps** | Sec `80DD` (flat ₹75,000 normal / ₹1,25,000 severe, Old Regime only), Sec `80G` (4 buckets, `10%` of Adjusted GTI qualifying limit prioritized to 100% bucket before 50%, Sec `80G(5D)` cash > ₹2,000 disallowance), Sec `80GGA` (cash > ₹2,000 disallowance & PGBP income blocker), Sec `115BBH` VDA (30% flat, strictly zero deduction beyond cost of acquisition, zero loss set-off across VDA or other heads, excluded from Sec `87A` rebate), Sec `115AD` (FII/FPI interest/dividend @ 20%, STCG `111A` @ 20%/15%, other STCG @ 30%, LTCG `112A`/`112` @ 12.5%), `ManufacturingAccount` (Cost of Goods Produced), Tax Audit `3CA/3CB-3CD` metadata. | Draft-04 Official CBDT JSON schedules validated cleanly against bundled AY 2026-27 schemas (`ITR-1` `Schedule80DD`, `ITR-2` `Schedule80G` & `ScheduleVDA`, `ITR-3` `ManufacturingAccount` & `Schedule115AD`). | `test_phase11_itr1_to_4_gaps.py` (**6 passed**) |
| **ITR-5 (Firms / LLPs / AOPs / BOIs)** | `TaxCalculator.compute_firm_llp_tax`: Sec `40(b)(iv)` partner interest <= 12% p.a., Sec `40(b)(v)` AY-specific working partner remuneration ceiling (`₹3,00,000` or 90% on first `₹6,00,000` + 60% balance in AY 2025-26/2026-27 vs first `₹3,00,000` in AY 2024-25), AOP Sec `40(ba)` / `167B`, LLP Sec `44AD(6)`/`44ADA(1)` presumptive exclusion check, Firm flat `30%` + `12%` surcharge (> ₹1 Cr w/ marginal relief) + 4% cess, AMT u/s `115JC` (18.5% / 9% IFSC) & `115JD` credit C/F/utilization, Partner Schedule split. | Structured `ITR_5_Prepared.pdf`, `ITR_5_Filing_Worksheet.xlsx`, `ITR_5_Preparation.json`, `ITR_5_Validation_Report.json`, `ITR_5_CA_Preparation_Report.md` persisted to `07_itr_preparation/`. Official CBDT Draft-04 JSON schema **not bundled locally** -> marked `official_schema_verified=False`. | `test_phase11_itr5_itr6_itr7.py` |
| **ITR-6 (Companies — Non-Sec 11)** | `TaxCalculator.compute_corporate_tax`: Individual slabs NEVER applied. Supports Sec `115BAA` (22% + mandatory 10% surcharge + 4% cess = 25.168%, MAT waived, `32(1)(iia)` disallowed), Sec `115BAB` (15% mfg / 22% non-mfg + 10% surcharge + 4% cess, MAT waived), Normal Domestic (25% turnover <= ₹400 Cr else 30% + 7%/12% surcharge w/ exact marginal relief), Foreign Company (35% AY 2025-26+ vs 40% AY 2024-25 + 2%/5% surcharge w/ marginal relief), MAT u/s `115JB` (15% Book Profit), `115JAA` MAT credit, and Form `29B` UDIN gate. | Structured `ITR_6_Prepared.pdf`, `ITR_6_Filing_Worksheet.xlsx`, `ITR_6_Preparation.json`, `ITR_6_Validation_Report.json`, `ITR_6_CA_Preparation_Report.md`. Official CBDT Draft-04 JSON schema **not bundled locally** -> marked `official_schema_verified=False`. | `test_phase11_itr5_itr6_itr7.py` |
| **ITR-7 (Trusts & Charitable Institutions)** | `TaxCalculator.compute_trust_itr7_tax`: Sec `12AB`/`10(23C)` registration check, Sec `11(1)(d)` corpus Sec `11(5)` compliance, Sec `11(1)(a)` 15% unconditional accumulation & 85% application test, Form `9A` deemed application & Form `10` (Sec `11(2)`) accumulation, Sec `115BBC` anonymous donations (taxed @ 30% above max(₹1L, 5% total donations)), Sec `115BBI` specified income @ 30%, Form `10B`/`10BB` audit gate above ₹2,50,000, strict blockers for missing registration/audit/Sec 13/115TD. | Structured `ITR_7_Prepared.pdf`, `ITR_7_Filing_Worksheet.xlsx`, `ITR_7_Preparation.json`, `ITR_7_Validation_Report.json`, `ITR_7_CA_Preparation_Report.md`. Official CBDT Draft-04 JSON schema **not bundled locally** -> marked `official_schema_verified=False`. | `test_phase11_itr5_itr6_itr7.py` (**5 passed**, incl. end-to-end DB/disk persistence) |
| **Income-tax Act, 2025 (`TY 2026-27`)** | Dedicated isolated module `IncomeTaxAct2025Engine` (`2025_TY2026_27`, effective 01 Apr 2026): authoritative 1961 -> 2025 section map (Sec `202` slabs, Sec `19` ₹75k std ded, Sec `156` ₹12L/₹60k rebate, Sec `196`/`198` CG, Sec `200` corp 22%, Sec `206` MAT, Sec `35(e)` firm `40(b)`, Sec `123` `80C`), individual Tax Year `2026-27` advance-tax estimator & corporate Sec `200`/`206` estimator. Preserves 1961 Act AY `2024-25..2026-27` untouched and keeps 1961 engine fail-closed on `Tax Year 2026-27`. | `official_return_schemas_released=False` & `portal_json_filing_blocked=True` (no unnotified return schemas fabricated). | `test_phase11_act_2025_framework.py` (**1 passed**) |
| **Document Parsing & Ingestion Extensions** | Added `phase11_entity_parsers.py` & wired into `routes_documents.py` (strictly guarded against Form 16/26AS/AIS/TIS hijacking): `parse_vda_crypto_file` (CSV/XLSX/PDF w/ 194S & per-tx hash), `parse_donation_80g_receipt` (`80G`/`80GGA`, `80G(5D)` > ₹2k cash flag), `parse_partnership_deed_or_remuneration`, `parse_corporate_mat_29b`, `parse_trust_10b_10bb_or_receipt`. Preserves `null` (`None`) for unextracted fields and `SourceCitation` evidence dicts. | Integrated into local upload pipeline & canonical snapshot persistence (`entity_inputs`, `vda_transactions`, `sec_115ad_details`, `manufacturing_account`). | Verified via unit & full upload integration tests |

---

## 2. Modified & Created Files

### Created
- `backend/app/engine/entity_tax_engines.py` — `ITR-5`, `ITR-6`, `ITR-7` deterministic statutory engines
- `backend/app/engine/income_tax_act_2025.py` — Separate isolated `Income-tax Act, 2025` (`TY 2026-27`) engine & section mapping
- `backend/app/parsers/phase11_entity_parsers.py` — Specialized `VDA`, `80G/80GGA`, `Partnership Deed`, `Form 29B`, and `Form 10B/10BB` parsers
- `backend/app/services/entity_itr_preparation.py` — Local PDF/Excel/JSON/Markdown deliverables builder for `ITR-5`, `ITR-6`, `ITR-7`
- `backend/tests/test_phase11_itr1_to_4_gaps.py` — `80DD`, `80G`, `80GGA`, `115BBH` VDA, `115AD`, `ManufacturingAccount` + Draft-04 validation tests
- `backend/tests/test_phase11_itr5_itr6_itr7.py` — `ITR-5`, `ITR-6`, `ITR-7` calculations, parsers & DB/disk deliverables tests
- `backend/tests/test_phase11_act_2025_framework.py` — `Income-tax Act, 2025` (`TY 2026-27`) isolation & `Sec 202`/`156`/`200` verification
- `PHASE_11_PROGRESS.md` & `PHASE_11_STATUTORY_EXPANSION_REPORT.md`

### Updated
- `backend/app/models/tax_models.py` — Added `vda_transactions`, `sec_115ad_details`, `manufacturing_account`, `entity_inputs`, `sec_80dd_*`, `sec_80g_entries`, `sec_80gga_*`, and result fields (`deduction_80dd_eligible`, `vda_*`, `sec_115ad_tax`, `amt_115jc_*`, `entity_tax_details`)
- `backend/app/engine/tax_calculator.py` — Implemented `_compute_80dd_eligible`, `_compute_80g_eligible`, `_compute_80gga_eligible`, `evaluate_vda_115bbh`, `evaluate_sec_115ad`, `evaluate_manufacturing_account`, plus `compute_firm_llp_tax`, `compute_corporate_tax`, `compute_trust_itr7_tax`
- `backend/app/services/official_schema_validator.py` — Mapped `Schedule80DD`, `Schedule80G`, `Schedule80GGA`, `ScheduleVDA`, `Schedule115AD`, `ManufacturingAccount`, `ScheduleSI` (`5BBH`/`5AD1i`), and `PartB-TI` VDA/115AD balancing across `ITR-1..ITR-4`
- `backend/app/services/itr_preparation_service.py` — Routed `ITR-5`/`6`/`7` to `prepare_entity_itr_deliverables`
- `backend/app/services/canonical_service.py` — Preserved `entity_inputs`, `vda_transactions`, `sec_115ad_details`, `manufacturing_account` across canonical snapshot rebuilds
- `backend/app/api/routes_documents.py` — Wired Phase 11 specialized parsers with statutory guardrails
- `backend/app/registry/itr_support_matrix.py` — Updated `ITR-1..ITR-7` capabilities honestly while preserving `official_schema_mapping_supported: False` where CBDT JSON schemas are not bundled locally

---

## 3. Official Schema Inventory & Remaining Blockers

1. **Bundled Official CBDT Draft-04 JSON Schemas (`backend/app/schemas/official_cbdt/`):**
   - Verified on disk for **`ITR-1`, `ITR-2`, `ITR-3`, and `ITR-4`** across AY `2024-25`, `2025-26`, and `2026-27`.
   - **Not bundled on disk:** `ITR-5`, `ITR-6`, `ITR-7` CBDT Draft-04 JSON schemas and **Income-tax Act, 2025 (`Tax Year 2026-27`)** return schemas. Per Phase 11 compliance rules, unbundled/unreleased portal schemas were **not invented**, and portal JSON finalization for `ITR-5`, `ITR-6`, `ITR-7`, and `TY 2026-27` remains strictly blocked (`official_schema_verified=False`).
2. **External Verification Items Explicitly Kept Pending:**
   - **Official ITD Desktop Offline Utility comparison:** Direct cross-check against official Windows offline utility remains pending external manual execution.
   - **Independent Chartered Accountant practice UAT:** Real-firm client sign-off remains pending CA review.
   - **Tax Year 2026-27 official CBDT forms:** Advance-tax/estimation engine (`IncomeTaxAct2025Engine`) is active and isolated; return filing awaits CBDT schema publication.

---

## 4. Test & Build Verification Output

- **Backend Full Regression Suite:** `python -m pytest backend/tests -q` -> **`182 passed, 0 failed`** (`397.33s`, 1 deprecation warning from PyMuPDF `fitz`)
- **Frontend Unit & Integration Suite:** `npm test -- --run` -> **`15 test files passed, 51 tests passed`** (`25.12s`)
- **Frontend Production Build:** `npm run build` -> **`609 modules transformed, built in 998ms`** (`dist/assets/index-C0MpCtfh.js`)
