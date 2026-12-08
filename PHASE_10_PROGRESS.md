# Phase 10 — Progress & Resumable Checkpoint Log

> **Started**: 2026-12-08  
> **Baseline**: Commit `5e01010` (`163` backend tests + `51` frontend tests passing; `609` Vite modules)  
> **Scope**: Expand statutory coverage, canonical extraction, tax calculation, official Draft-04 JSON schema mapping/validation, and PDF/Excel/JSON deliverables for **`ITR-4` (Priority 1) -> `ITR-2` (Priority 2) -> `ITR-3` (Priority 3)**. (`ITR-5`, `ITR-6`, `ITR-7` remain out of scope.)

---

## Status Tracker

| Module / Milestone | Status | Target Tests / Evidence |
| --- | --- | --- |
| **Baseline & Discovery** | `DONE` | Inspected `official_schema_registry`, `itr_selector`, `ITR-4` schema & `02_shopkeeper` fixture |
| **Priority 1 — `ITR-4` (Sugam)** | `DONE` | Verified `8/8` passing (`test_phase10_itr4.py`, `test_phase5_official_itr_preparation.py`, `test_hybrid_and_shopkeeper.py`) |
| **Priority 2 — `ITR-2`** | `DONE` | Verified `2/2` passing (`test_phase10_itr2.py`: Multi-HP, Sec 55(2)(ac) grandfathering, CYLA/BFLA/CFL, ScheduleFA/FSI/AL, Broker CSV end-to-end & Draft-04 PDF/XLSX/JSON) |
| **Priority 3 — `ITR-3`** | `DONE` | Verified `2/2` passing (`test_phase10_itr3.py`: Sec 32 block depreciation, PartA_OI adjustments, Sec 44AB audit, Trading/P&L/BS/GST, Draft-04 PDF/XLSX/JSON) |
| **Full Regressions & `PHASE_10_ITR_EXPANSION_REPORT.md`** | `DONE` | Updated `itr_support_matrix.py` (`542`/`1991`/`3469`/`601`); `170` backend pytest + `51` Vitest + `609` Vite build modules passed; report saved (`PHASE_10_ITR_EXPANSION_REPORT.md`) |

---

## Modified / Added Files Log
### Priority 3 (`ITR-3`) & Matrix / Regression Updates
- `backend/app/models/tax_models.py` (`depreciation_blocks`, `business_adjustments_oi`, `tax_audit_44ab`, `gst_reconciliation`, `itr3_business_summary`)
- `backend/app/engine/tax_calculator.py` (`evaluate_itr3_business_and_depreciation`: Sec 32 `>=180` / `<180` day depreciation blocks, `PartA_OI` disallowances/43B, Sec 44AB 1Cr/10Cr/50L audit checks)
- `backend/app/services/canonical_service.py` (ITR-3 `depreciation_blocks`, `business_adjustments_oi`, `tax_audit_44ab`, `gst_reconciliation` sync)
- `backend/app/services/official_schema_validator.py` (full `ITR3` Draft-04 builder for `PartA_GEN2.AuditInfo`, `PARTA_BS`, `TradingAccount`, `PARTA_PL`, `PARTA_OI`, `ScheduleDPM`, `ScheduleDEP`, `ITR3ScheduleBP`, `ScheduleGST`, `ScheduleTDS2`, `ScheduleVIA`, `ScheduleCYLA/BFLA`, `PartB-TI`, `PartB_TTI` + BS imbalance, 44AB auditor & GST reconciliation checks)
- `backend/app/services/itr_preparation_service.py` (ITR-3 canonical overlay -> PDF/Excel/JSON deliverables)
- `backend/app/registry/itr_support_matrix.py` (`ITR-1..ITR-4` updated to `SUPPORTED_FOR_LOCAL_PREP_WITH_CA_REVIEW`; `ITR-5/6/7` remain unsupported/blocked)
- `backend/tests/test_phase8_failure_recovery_and_security.py` (updated support matrix assertion for `ITR-1..ITR-4`)
- `backend/tests/test_phase10_itr3.py` (2 Priority-3 Sec 32, PartA_OI, Sec 44AB, BS imbalance & E2E books tests)

### Priority 2 (`ITR-2`)
- `backend/app/models/tax_models.py` (multi-HP `house_properties`, `capital_gains_scrips_112a`, `brought_forward_losses`, `foreign_assets`, `assets_and_liabilities`, `loss_setoff_summary`, `special_rate_income_tax`)
- `backend/app/engine/tax_calculator.py` (`compute_112a_scrip_taxable` w/ Sec 55(2)(ac) grandfathering, `evaluate_loss_setoff_and_carryforward` CYLA/BFLA/CFL & Sec 71(3A) 2L cap)
- `backend/app/parsers/real_world_parsers.py` (`parse_broker_capital_gains_file` units/FMV/transfer expenses & scrip-wise `schedule_112a_rows`)
- `backend/app/services/document_validation.py` (multi-CG aggregation + `schedule_112a_rows` & `house_properties` derivation)
- `backend/app/services/canonical_service.py` (ITR-2 `house_property_details`, `capital_gains`, `foreign_assets`, `assets_and_liabilities` canonical sync)
- `backend/app/registry/itr_schedule_registry.py` (`_OFFICIAL_SCHEMA_PATH_MAP["ITR-2"]` + signed CG rule support)
- `backend/app/services/official_schema_validator.py` (full `ITR2` Draft-04 builder for ScheduleS/HP/CGFor23/112A/OS/CYLA/BFLA/CFL/VIA/80C/80D/SI/FSI/FA/AL/TDS1/TDS2 + `Decimal` `multipleOf` precision fix + FA/AL statutory checks)
- `backend/app/services/itr_preparation_service.py` (ITR-2 canonical overlays for HP/CG/FA/AL -> PDF/Excel/JSON deliverables)
- `backend/tests/test_phase10_itr2.py` (2 Priority-2 multi-HP, grandfathering, CYLA/BFLA/CFL, FA/FSI/AL & broker CSV E2E tests)

### Priority 1 (`ITR-4`)
- `backend/app/models/tax_models.py` (presumptive election, digital/cash receipts, goods carriages, presumptive summary)
- `backend/app/engine/tax_calculator.py` (`evaluate_presumptive_income` Sec 44AD/44ADA/44AE + cash & tonnage limits + Form 10-IEA flag)
- `backend/app/services/canonical_service.py` (presumptive field sync + `business_profession` canonical payload)
- `backend/app/registry/itr_schedule_registry.py` (`_OFFICIAL_SCHEMA_PATH_MAP` + `build_complete_itr_field_inventory` for ITR-1..ITR-4)
- `backend/app/services/official_schema_validator.py` (`ITR4` Draft-04 builder + ScheduleBP/44AE/GSTIN/TDSonOthThanSalDtls + statutory checks)
- `backend/app/services/itr_preparation_service.py` (`ITRPreparationService` multi-form PDF/Excel/JSON/Markdown + canonical overlay sync)
- `backend/app/api/routes_filing.py` (`ITR-1..ITR-4` `/itr-inventory`, `/prepare`, `/prepared-pdf`, `/filing-worksheet-excel`, `/document-coverage`)
- `backend/app/registry/itr_support_matrix.py` (`ITR-4` local prep status updated)
- `backend/tests/test_phase10_itr4.py` (3 Priority-1 statutory, Shopkeeper 44AD & Freelancer 44ADA tests)

## Latest Checkpoints
- Priority 1 (`ITR-4`) verified with `8 passed` (`test_phase10_itr4.py` + `test_phase5_official_itr_preparation.py` + `test_hybrid_and_shopkeeper.py`). Starting Priority 2 (`ITR-2`).
