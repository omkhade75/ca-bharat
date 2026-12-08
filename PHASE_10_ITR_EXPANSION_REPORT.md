# PHASE 10 — ITR-2, ITR-3 & ITR-4 STATUTORY COVERAGE EXPANSION REPORT

> **Date**: 2026-12-08  
> **Baseline Commit**: `5e01010` (`origin/main`)  
> **Scope**: Statutory calculation, local document extraction, AY 2026-27 official CBDT Draft-04 schema mapping/validation, and PDF/Excel/JSON deliverables for **`ITR-4` (Priority 1)**, **`ITR-2` (Priority 2)**, and **`ITR-3` (Priority 3)** while preserving `ITR-1`, strict local SQLite/storage architecture, and existing UI workflows. (`ITR-5`, `ITR-6`, `ITR-7` remain explicitly unsupported/blocked.)

---

## 1. Executive Summary & Test Results

| Verification Suite | Command Executed | Scope / Result |
| --- | --- | --- |
| **Complete Backend Pytest Suite** | `python -m pytest backend/tests -q` (from repo root with `PYTHONPATH=backend`) | **`170 passed`, 0 failed, 0 skipped** (includes all 163 baseline tests + 7 new Phase 10 ITR-4/ITR-2/ITR-3 tests) |
| **Complete Frontend Vitest Suite** | `npm test -- --run` (zero frontend code edits) | **`15 Test Files / 51 passed`, 0 failed** |
| **Frontend Production Bundle** | `npm run build` | **`609 modules transformed`**, built cleanly in `936ms` |
| **Priority 1 — `ITR-4` Targeted Tests** | `tests/test_phase10_itr4.py` | **3 passed**: Sec 44AD/44ADA/44AE + 5% cash gate + Firm `ITR4`, Shopkeeper (`02_shopkeeper`) E2E, Freelancer (`44ADA`) E2E |
| **Priority 2 — `ITR-2` Targeted Tests** | `tests/test_phase10_itr2.py` | **2 passed**: Multi-HP Sec 71(3A) cap, Sec 112A Sec 55(2)(ac) grandfathering, CYLA/BFLA/CFL (LTCL vs STCG block), Schedule FA/FSI/AL, Broker CSV E2E |
| **Priority 3 — `ITR-3` Targeted Tests** | `tests/test_phase10_itr3.py` | **2 passed**: Sec 32 depreciation blocks (`>=180` full / `<180` half), PartA_OI disallowances, Sec 44AB audit, Trading/P&L/BS/GST, BS imbalance & missing-auditor gates, Books E2E |

All financial storage, parsing, PDF/Excel generation, and Draft-04 JSON schema validations execute **100% locally** on Windows SQLite + local encrypted filesystem storage without Supabase, cloud storage, or external document-processing APIs.

---

## 2. Priority-by-Priority Implementation Summary

### Priority 1 — `ITR-4` (Sugam — Sec 44AD / 44ADA / 44AE)
- **Statutory Logic (`TaxCalculator.evaluate_presumptive_income` in `backend/app/engine/tax_calculator.py`)**:
  - **Sec 44AD**: 6% minimum presumptive profit on digital/banking-channel receipts (`digital_receipts`) + 8% minimum on cash/other receipts; standard `₹2 Crore` turnover cap extended to **`₹3 Crore`** strictly when cash receipts `<= 5%` of total turnover.
  - **Sec 44ADA**: 50% minimum presumptive profit on professional receipts; standard `₹50 Lakh` cap extended to **`₹75 Lakh`** strictly when cash receipts `<= 5%`.
  - **Sec 44AE (Goods Carriages)**: Enforces `<= 10` total vehicles owned; computes statutory floor at **`₹1,000 × gross vehicle weight (tonnes) × months`** for heavy goods vehicles (`> 12 MT`) and **`₹7,500 × months`** for light/other goods vehicles (`<= 12 MT`).
  - Rejects below-floor declared presumptive income and flags **Form 10-IEA** requirement when business taxpayers opt out of the New Regime (`115BAC`).
- **Official AY 2026-27 Draft-04 Schema Mapping (`ITR-4_2026_Main_V1.1.json`, `601` inventory entries across `29` sections)**:
  - Supports Individual (`I`), HUF (`H`), and Partnership Firm (`F`, `Verification.Capacity="P"`) statuses.
  - Populates `ScheduleBP` (`NatOfBus44AD/44ADA/44AE`, `PersumptiveInc44AD/44ADA`, `GoodsDtlsUs44AE`, `TurnoverGrsRcptForGSTIN`, `FinanclPartclrOfBusiness`), `IncomeDeductions` (`Section89`, `Sec80C`/`80D`/`80U`, `80CCD(2)`), `TaxComputation` (`IntrstPay` without non-schema `TotalIntrstPay`), `TDSonSalaries`, and `TDSonOthThanSals` (`TDSonOthThanSalDtls` with mapped `TDSSection` enum codes such as `94J-B` and omitting `DeductedYr` unless prior-year `BroughtFwdTDSAmt > 0`).
- **Deliverables & Endpoints (`routes_filing.py` & `itr_preparation_service.py`)**:
  - Multi-form `/api/filing/itr-inventory`, `/api/filing/client/{client_id}/prepare`, `/api/filing/client/{client_id}/prepared-pdf`, `/api/filing/client/{client_id}/filing-worksheet-excel`, and `/api/filing/document-coverage` producing `ITR_4_Prepared.pdf`, `ITR_4_Filing_Worksheet.xlsx`, `ITR_4_Preparation.json`, `ITR_4_Validation_Report.json`, and `ITR_4_CA_Preparation_Report.md`.
  - Fixed canonical workbench sync in `canonical_service.py` and `itr_preparation_service.py` so CA overrides on `business_profession.*` and `personal_info.*` propagate end-to-end through `TaxCalculator`, `ITRSelectionEngine`, and Finalization Gate.

---

### Priority 2 — `ITR-2` (Capital Gains, Multiple House Properties, Loss Set-Off, FA/FSI & Schedule AL)
- **Statutory Logic (`TaxCalculator` in `backend/app/engine/tax_calculator.py` & `tax_models.py`)**:
  - **Multi-Property House Property**: Aggregates multiple `S` (self-occupied) and `L`/`D` (let-out / deemed let-out) properties (`BalanceALV = GrossRent - MunicipalTax`, 30% deduction u/s 24(a), Sec 24(b) interest); enforces **`₹0` self-occupied Sec 24(b) & New Regime HP loss block**, and **`₹2,00,000` Old Regime Sec 71(3A) inter-head cap** with excess carried forward.
  - **Capital Gains & Grandfathering (`compute_112a_scrip_taxable`)**: Special rates for AY 2025-26/2026-27 (`20%` STCG 111A, `12.5%` LTCG 112A above `₹1,25,000`, `12.5%` LTCG 112; earlier AY rates preserved for 2024-25), Section 87A strictly isolated to normal slab tax, and scrip-wise **Sec 55(2)(ac)** grandfathering (`max(Cost, min(FMV_31Jan2018, SaleValue))` for pre-`2018-01-31` acquisitions -> `"BE"` / `"AE"`).
  - **CYLA / BFLA / CFL (`evaluate_loss_setoff_and_carryforward`)**: STCL sets off against both STCG and LTCG (`Sec 70(2)`); LTCL sets off **strictly against LTCG only** (`Sec 70(3)` — cannot offset STCG or Salary/HP/OS); brought-forward HP/STCL/LTCL offset in `ScheduleBFLA`; unabsorbed losses carry forward to `ScheduleCFL`.
- **Document Extraction (`parse_broker_capital_gains_file` in `real_world_parsers.py` & `document_validation.py`)**:
  - Multi-format broker CSV/XLSX/PDF extraction now parses quantities/units, ISINs, acquisition/sale dates, 31-Jan-2018 FMV, transfer expenses, and emits structured `schedule_112a_rows`, aggregating cleanly across multiple broker statements without overwriting.
- **Official AY 2026-27 Draft-04 Schema Mapping (`ITR-2_2026_Main_V1.2.json`, `1,991` inventory entries across `46` sections)**:
  - Emits Draft-04 valid `PartA_GEN1`, `ScheduleS` (salary with integer `PinCode`), multi-row `ScheduleHP` (`PropertyDetails` with `AddressDetailWithZipCode`), `ScheduleCGFor23`, scrip-wise `Schedule112A`, `ScheduleOS`, `ScheduleCYLA`, `ScheduleBFLA`, `ScheduleCFL`, `ScheduleVIA` (including New Regime Employer NPS `80CCD(2)`), `Schedule80C`, `Schedule80D`, `ScheduleSI`, `ScheduleFSI`, `ScheduleFA` (Foreign Bank & Equity/RSU), `ScheduleAL` (`> ₹1 Cr` threshold in AY 2025-26/2026-27), `ScheduleTDS1`, `ScheduleTDS2`, `PartB-TI` (corrected `ShortTerm20Per` / `LongTerm12_5Per`), and `PartB_TTI`.
  - Fixed Draft-04 `multipleOf` validation precision bug in `OfficialSchemaValidator` (`Decimal` modulo instead of IEEE-754 float `% 0.0001`).
  - Enforces statutory blocks when `AssetOutIndiaFlag == "YES"` lacks `ScheduleFA`/`ScheduleFSI` or when `TotalIncome` exceeds `ScheduleAL` threshold without `ScheduleAL`.

---

### Priority 3 — `ITR-3` (Business & Profession — Books, Sec 32 Depreciation, PartA_OI, 44AB Audit & GST)
- **Statutory Logic (`TaxCalculator.evaluate_itr3_business_and_depreciation`)**:
  - **Sec 32 WDV Block Depreciation**: Computes full-rate depreciation (`opening_wdv + additions_gt_180 - realization_gt_180`) plus **half-rate depreciation (`rate / 2`)** on `< 180` day put-to-use additions across `PM_15`, `PM_30`, `PM_40`, `BLDG_10`, `FURN_10`, and `INTANGIBLE_25` blocks.
  - **PartA_OI & ScheduleBP Reconciliation**: Reconciles Accounting `book_profit` by adding back book depreciation and `PARTA_OI` disallowances (`Sec 36`, `37`, `40`, `40A(3)`, `43B`) and deducting IT Act Sec 32 depreciation and Sec 43B amounts actually paid before due date.
  - **Sec 44AB Tax Audit Thresholds**: Tracks audit liability above `₹1 Cr` (`₹10 Cr` when cash receipts/payments `<= 5%`) and `₹50 Lakh` profession, automatically shifting due date to `2026-10-31` when audited.
- **Official AY 2026-27 Draft-04 Schema Mapping (`ITR-3_2026_Main_V1.1.json`, `3,469` inventory entries across `69` sections)**:
  - Emits Draft-04 valid `PartA_GEN1`, `PartA_GEN2.AuditInfo`, nested-compliant `PARTA_BS` (`PropFund.ResrNSurp`, `LoanFunds.SecrLoan.RupeeLoan`, `CurrAssetLoanAdv.CurrAsset.CashOrBankBal`, `CurrLiabilitiesProv`), `TradingAccount`, `PARTA_PL` (actual P&L or `NoBooksOfAccPL`), `PARTA_OI` (`MethodOfAcct` `"MERC"`/`"CASH"`, nested Sec 36/37/40/40A/43B wrappers), `ScheduleDPM`, `ScheduleDEP`, `ITR3ScheduleBP`, `ScheduleGST` (`TurnoverGrsRcptForGSTIN`), `ScheduleVIA`, `ScheduleTDS2`, `ScheduleCYLA`, `ScheduleBFLA`, `PartB-TI`, and `PartB_TTI`.
  - Enforces Category-A statutory gates for **Balance Sheet imbalances (`STATUTORY_ITR3_BS_IMBALANCE`)**, **missing Sec 44AB Auditor Name/PAN (`STATUTORY_ITR3_AUDIT_DETAILS_MISSING`)**, and **GST vs Trading Account turnover divergence warnings (`STATUTORY_ITR3_GST_TURNOVER_MISMATCH`)**.

---

## 3. Updated ITR Support Matrix (`backend/app/registry/itr_support_matrix.py`)

| Form | Status | Official Draft-04 Inventory | Statutory Calculation & Preparation PDF/Excel/JSON |
| --- | --- | --- | --- |
| **ITR-1** | `SUPPORTED_FOR_LOCAL_PREP_WITH_CA_REVIEW` | `542` entries (`28` sections) | Salary, 1 HP, Other Sources, 80D/80U/80CCD(2), Sec 89, TDS1/2, Verified E2E |
| **ITR-2** | `SUPPORTED_FOR_LOCAL_PREP_WITH_CA_REVIEW` | `1,991` entries (`46` sections) | Multi-HP, CG 111A/112/112A (Sec 55(2)(ac)), CYLA/BFLA/CFL, FA/FSI, AL, Verified E2E |
| **ITR-3** | `SUPPORTED_FOR_LOCAL_PREP_WITH_CA_REVIEW` | `3,469` entries (`69` sections) | Trading/P&L/BS, Sec 32 Dep (`ScheduleDPM`/`DEP`), `PartA_OI`, 44AB Audit, `ScheduleGST`, Verified E2E |
| **ITR-4** | `SUPPORTED_FOR_LOCAL_PREP_WITH_CA_REVIEW` | `601` entries (`29` sections) | 44AD/44ADA/44AE + 5% cash gate, Firm/HUF/Ind, GSTIN, `ScheduleBP`/`TDS2`, Verified E2E |
| **ITR-5** | `UNSUPPORTED` | `0` (blocked) | Partnership Firm/LLP regular 40(b)/AMT unsupported |
| **ITR-6** | `UNSUPPORTED_PREVIEW_ONLY` | `0` (blocked) | Corporate P&L/BS ingestion preview only; 115BAA/MAT blocked |
| **ITR-7** | `UNSUPPORTED` | `0` (blocked) | Trusts/10B/10BB/Sec 11-12A blocked |

---

## 4. Remaining Unsupported Sub-Schedules & Pending External Validations

### Unimplemented Sub-Schedules (Explicitly Scoped Out)
1. Minor Chapter VI-A sub-schedules (`Schedule 80DD`, `80G`, `80GGA`, `80GGC`, `80E`, `80EEA`, `80EEB`).
2. `Schedule VDA` (`115BBH` crypto/VDA transactions), `Schedule 115AD` (FII), non-resident DTAA capital gains overrides, and `Schedule ESOP` tax-deferral blocks.
3. `ITR-3` `ManufacturingAccount`, detailed `ScheduleDOA` building/ships line-item blocks, speculative / Sec 35AD business schedules, and standalone **Form 3CA/3CB-3CD** utility XML/JSON submission export.
4. Automated Section 234A/234B/234C computation when actual filing date or advance tax challan dates are not supplied by the CA.

### Pending External Verification Blockers (Not Claimed Complete)
1. **ITD Common Offline Utility (`v1.2.5` / Portal) Import Test**: Official JSON exports are verified locally against official CBDT AY 2026-27 Draft-04 schemas (`ITR-1_2026_Main_V1.1.json`, `ITR-2_2026_Main_V1.2.json`, `ITR-3_2026_Main_V1.1.json`, `ITR-4_2026_Main_V1.1.json`), but have not yet been imported into the live Windows ITD Desktop Offline Utility executable.
2. **Clean Second Windows Machine Installation**: Fresh non-dev PC installation & runtime packaging check remains pending.
3. **Practicing Chartered Accountant Acceptance**: Independent external CA field acceptance across real client packs remains pending.
