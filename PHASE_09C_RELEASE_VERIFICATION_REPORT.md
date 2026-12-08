# Phase 09C — Final ITR-1 Release Verification Report

> **Verification Scope**: Pre-Phase 10 Release Gate Verification building on Phases 01–09B (`163` backend tests, `51` frontend tests, Vite `609`-module production build)  
> **Release Classification**: **Controlled Real CA Local Desktop Release (`ITR-1 Sahaj` Limited-Practice Beta with Mandatory CA Partner Review)** — **NOT** unrestricted multi-form production  
> **Git Status**: Clean local commit prepared without `git push` (owner approval required before pushing or beginning Phase 10)

---

## 1. ITR-1 Completeness Audit (`42/51` Applicable Fields & `542` Structural Schema Nodes)

Verified on the synthetic Government Employee benchmark (`Vikram Kulkarni`, PAN `ZZZPK0000Z`, `AY 2026-27`, `NEW_REGIME_115BAC`) and recorded in [itr1_completeness_report.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09c_itr1_release_pack/itr1_completeness_report.json):

### A. Breakdown of the `42 / 51` (`82.4%`) Workbench Ratio
- **Total ITR-1 Workbench fields defined (`ITRScheduleRegistry`)**: **`54`**
- **Not applicable (`3`)**:
  1. `house_property.gross_rent_received` (`ScheduleHP.AnnualRentReceived`) — **Not applicable**
  2. `house_property.municipal_tax_paid` (`ScheduleHP.MunicipalTaxPaid`) — **Not applicable**
  3. `house_property.home_loan_interest_24b` (`ScheduleHP.InterestBorrowedCapital24b`) — **Not applicable**
- **Applicable fields (`54 - 3`)**: **`51`**
- **Populated fields**: **`42`** (including extracted salary, FD/savings interest, TDS credits, 115BAC calculations, and CA Partner tax sign-off)
- **Remaining `9` unpopulated applicable fields (individually classified)**:
  1. `personal_info.dob_or_doi` (`PersonalInfo.DOB`) — **Manual CA input required** (`MANDATORY`)
  2. `personal_info.father_name` (`PersonalInfo.FatherName`) — **Manual CA input required** (`MANDATORY`)
  3. `personal_info.address_line` (`PersonalInfo.Address`) — **Missing required information** (`MANDATORY`)
  4. `personal_info.city` (`PersonalInfo.City`) — **Missing required information** (`MANDATORY`)
  5. `personal_info.pin_code` (`PersonalInfo.PinCode`) — **Missing required information** (`MANDATORY`)
  6. `personal_info.mobile` (`PersonalInfo.MobileNo`) — **Missing required information** (`MANDATORY`)
  7. `bank_details.bank_name` (`BankAccountDtls.BankName`) — **Missing required information** (`MANDATORY`)
  8. `bank_details.ifsc_code` (`BankAccountDtls.IFSCCode`) — **Missing required information** (`MANDATORY`)
  9. `bank_details.account_number` (`BankAccountDtls.BankAccountNo`) — **Missing required information** (`MANDATORY`)

### B. Distinction Between `542` Structural Schema Nodes & Implemented Mappings
- The `542` figure (`build_complete_itr1_field_inventory("2026-27")`) is a **structural schema inventory** walking every node of `ITR-1_2026_Main_V1.1.json`:
  - **Container / object nodes**: **`94`**
  - **Leaf primitive nodes**: **`448`**
  - **Total structural inventory entries**: **`542`**
- **Actual implemented official JSON leaf mappings populated for this ITR-1 case** (`OfficialCBDTPayloadBuilder.build_official_json`): **`129`** leaf paths.
- Across all `542` structural nodes on the benchmark pack: `CA_REVIEWED: 62`, `CALCULATED: 26`, `CONFIRMED_ZERO: 51`, `EXTRACTED: 1`, `MANUAL_INPUT_REQUIRED: 10`, `MISSING_REQUIRED: 62`, `NOT_APPLICABLE: 146`, `UNSUPPORTED: 184`.

### C. Finalization Gate & Filing-Ready Safety Fix
- Fixed a defect in [finalization_gate.py](file:///D:/projects/ca%20Bharat/backend/app/services/finalization_gate.py) (`validation_report_json` -> `last_validation_report_json`) and added a live Workbench mandatory-field check (`missing_fields_count` / mandatory `manual_input_required` / `validation_errors`) so `MANDATORY_AND_SCHEMA_VALIDATION` blocks `ready_for_filing` (`False`) whenever **any** applicable mandatory field is missing or fails schema checks.
- Hardened `ClientPortalTaxSummary.filing_ready` in [routes_portal.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_portal.py) so incomplete or unvalidated cases never report `filing_ready=True`.

---

## 2. Invoice Deduplication Safety Verification

Verified in [duplicate_detector.py](file:///D:/projects/ca%20Bharat/backend/app/services/duplicate_detector.py), `test_phase9c_invoice_dedup_safety_and_ambiguous_ca_review`, and [duplicate_detection_results.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09c_itr1_release_pack/duplicate_detection_results.json):

- Added `_normalize_date_iso` (`12/10/2025` <-> `2025-10-12`) and strengthened missing-GSTIN / missing-date ambiguity checks so missing supplier GSTIN on one side triggers **`REVIEW_REQUIRED` (`requires_ca_review: true`)** instead of auto-deduplicating.
- Verified measured assertions:
  - Identical amount (`₹1,18,000`) + same supplier + same date with different invoice numbers (`INV-0045` vs `INV-0046`): **NOT merged** (`is_duplicate: false`).
  - Leading-zero normalization (`INV-0045` vs `INV-45`, `12/10/2025` vs `2025-10-12`): **Caught as duplicate**, while preserving original identifier **`"INV-45"`**.
  - Different Supplier GSTIN (`27AABCU9603R1ZM` vs `27BBBBB0000R1Z9`) with identical invoice number & amount: **NOT merged**.
  - Different Financial Years (`2025-10-12` vs `2026-10-12`) with identical invoice number & supplier: **NOT merged**.
  - Credit Note vs Debit Note (`CREDIT_NOTE` vs `DEBIT_NOTE`, same ref/supplier/amount): **NOT merged**.

---

## 3. Tax Calculation Boundary (`₹7,310` Payable) & External Utility Status

Verified in [tax_calculator.py](file:///D:/projects/ca%20Bharat/backend/app/engine/tax_calculator.py) and [tax_calculation_ay2026_27.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09c_itr1_release_pack/tax_computation/tax_calculation_ay2026_27.json):

- **`₹7,310` is BASE Tax Payable After TDS ONLY** (`rounded_base_tax_liability ₹2,05,710 - total_prepaid_tax ₹1,98,400 = base_tax_payable_before_interest_fees ₹7,310`), **NOT** a final payable amount including Sec `234A`/`234B`/`234C`/`234F` interest & fees.
- When `filing_date` and challan dates are absent, the engine explicitly sets:
  - `interest_fee_status`: `"UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS"`
  - `unresolved_adjustments_note`: explicitly states sections `234A/234B/234C`, `234F`, filing date, and self-assessment challans are unresolved and **not** treated as final portal payable balance.
- When a late filing date (`2026-10-15`) IS supplied on the same numbers, Sec `234B`/`234C` remain `₹0` (shortfall `< ₹10,000`), while Sec `234A` (`₹219`) and Sec `234F` (`₹5,000`) calculate deterministically (`tax_due_amount = ₹12,530`).
- **Official ITD AY 2026-27 Common Offline Utility (`ITDe-Filing-2026-Setup-1.2.5.zip`, 45.7 MB)**: **Remains `PENDING` / externally blocked** due to upstream connection resets during download; zero comparison outputs were fabricated.

---

## 4. Local Security, Key Recovery & Statutory Retention Alignment

Verified in [storage_service.py](file:///D:/projects/ca%20Bharat/backend/app/services/storage_service.py), [routes_storage.py](file:///D:/projects/ca%20Bharat/backend/app/api/routes_storage.py), and [backup_and_restore_evidence.json](file:///D:/projects/ca%20Bharat/investor_demo_evidence/phase_09c_itr1_release_pack/backup_and_restore_evidence.json):

- **Encrypted Storage at Rest**: Uploaded vault files on disk start with Fernet `gAAAAA` ciphertext headers; plaintext markers are absent from raw `.enc` storage files.
- **SQLite Protection**: Enforces local SQLite (`LOCAL_ONLY_MODE=true` fail-closed against cloud URLs) with `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, `PRAGMA foreign_keys=ON`.
- **Backup Restoration & Safe Key Recovery**: Added `BackupKeyManager.get_key_recovery_diagnostics()` confirming strict key independence (`DOCUMENT_ENCRYPTION_KEY` vs `BACKUP_ENCRYPTION_KEY`) via non-secret SHA-256 12-char fingerprints only; wrong backup keys fail closed with `HTTP 403`. Encrypted backup verification & isolated directory restore succeeded (`INTEGRITY_VERIFIED: true`).
- **Statutory Record Retention Alignment**: Added `BackupRecoveryService.get_retention_alignment_status()` and explicit `STATUTORY_MILESTONE` exemption (`ca_bharat_statutory_*.zip` / `?statutory_milestone=true`) so rolling disaster-recovery pruning (`BACKUP_RETENTION_COUNT=10`, `BACKUP_RETENTION_DAYS=90`) **never** prunes primary `6–8` year encrypted vaults, Legal Hold records, or statutory milestone archives (`conflict_with_statutory_retention: false`).
- **Zero External Transmission**: Static scan across `backend/app/` confirmed **0** imports of `openai`, `anthropic`, `google.generativeai`, `supabase`, `firebase_admin`, or `boto3`.

---

## 5. Synthetic Release Verification Package (`investor_demo_evidence/phase_09c_itr1_release_pack/`)

Generated deterministically from synthetic `backend/sample_data/government_employee_20l` (`ZZZPK0000Z`, zero real taxpayer files, zero secrets):

- `original_specimens/` (10 core PDFs + Corrected Form 26AS + 12 monthly salary slips)
- `extracted_consolidated/` (`Consolidated_Financials.json`, `Consolidated_Audit_Workpaper.xlsx`, `document_extractions_summary.json`)
- `consolidated_workpaper/` (`ITR_1_Filing_Worksheet.xlsx`, `ITR_1_CA_Preparation_Report.md`)
- `reconciliation/` (`01_initial_reconciliation_report.json`, `02_corrected_reconciliation_report.json`)
- `tax_computation/` (`tax_calculation_ay2026_27.json`)
- `itr1_prepared/` (`ITR_1_Prepared.pdf`, `ITR_1_Validation_Report.json`)
- `itr1_completeness_report.json`
- `duplicate_detection_results.json`
- `restart_persistence_evidence.json`
- `backup_and_restore_evidence.json`

---

## 6. Post-Edit Regression Verification & Remaining External Blockers

- **Backend (`python -m pytest backend/tests -q`, `PYTHONPATH=backend`)**: **`163 passed`**, `0` failed, `0` skipped (`505.77s`).
- **Frontend (`npm test -- --run`)**: **`15 test files / 51 tests passed`**, `0` failed (`20.33s`).
- **Frontend Production Build (`npm run build`)**: **`609` modules built cleanly** in `838ms` (`exit code 0`).
- **Remaining Honest External Blockers**:
  1. **Official ITD Common Offline Utility v1.2.5 (`ITDe-Filing-2026-Setup-1.2.5.zip`)**: Live execution and field-by-field comparison against the official desktop utility remain **PENDING** external manual download after upstream connection resets (`incometax.gov.in`).
  2. **Clean Second Windows PC Verification**: Remains **PENDING** testing on a separate Windows machine without pre-installed developer toolchains (`WINDOWS_MEDIA_OCR` verified on primary host; Tesseract binary not installed).
  3. **Controlled Practicing CA Pilot**: Live double-blind sign-off by a practicing CA on anonymized real `ITR-1` cases and allotment of a registered `SW[0-9]{8}` Software ID remain external prerequisites before unrestricted production claims.
  4. **Scope Boundaries Preserved**: `ITR-2` through `ITR-7`, Tax Audit (`3CA/3CB/3CD`), and `Tax Year 2026-27` (`Income-tax Act, 2025`) remain blocked from filing finalization.
