# CA Bharat AI — Real-World CA Practice Readiness & Upgrade Report

**Date:** 7 December 2026  
**Scope:** Engineering upgrade enabling real-world Indian taxpayer document ingestion, statutory senior-citizen & capital-gains direct tax math, Sections 234A/234B/234C/234F computation, Render/Linux hosting stability, and verified local Windows CA deployment.

---

## 1. Executive Verdict for Practicing Chartered Accountants

- **Local Windows Workstation (`ITR-1` Salaried/Pension/Interest + Supporting Schedules):** **Ready for Real-World CA Preparation & Workpaper Use** (with mandatory CA review sign-off).
- **Multi-Form (`ITR-2` / `ITR-3` / `ITR-4`) Tax Computation & Reconciliation:** Upgraded with real broker Capital Gains, standalone Challan 280, Form 16C/16D, Portal AIS `.json`, and borderless Indian bank PDF ingestion for accurate CA computation, Excel workpapers, and reconciliation; **official CBDT JSON finalization gate (`evaluate_finalization_gate`) remains restricted to `ITR-1`** until external ITD offline utility validation completes for ITR-2/3/4.
- **Hosted `render.yaml` Preview (`ca-bharat-backend` free plan):** Preview/demo only — uses ephemeral SQLite storage (`sqlite:///./ca_bharat.db`) and lacks a Linux Tesseract binary. Real CA client files must remain on the **local Windows installation** (`installer/Setup_CA_Bharat_AI.ps1`).

---

## 2. Detailed Changes Implemented

### A. Statutory Direct Tax Engine Upgrades
1. **Senior Citizen (`60–79`) & Super Senior Citizen (`80+`) Old Regime Slabs ([`statutory_versions.py`](backend/app/registry/statutory_versions.py), [`tax_calculator.py`](backend/app/engine/tax_calculator.py)):**
   - Added `_OLD_REGIME_SLABS_SENIOR` (`0–₹3L` @ 0%) and `_OLD_REGIME_SLABS_SUPER_SENIOR` (`0–₹5L` @ 0%).
   - Added `resolve_taxpayer_age(dob_or_doi, assessment_year)` & `get_old_regime_slabs_for_age(age)` wired from `routes_calculate.py` using each taxpayer's `dob_or_doi`.
   - Enabled **Section `80TTB`** (`₹50,000` ceiling across savings + FD interest) for taxpayers aged `>= 60` under Old Regime while preserving **Section `80TTA`** (`₹10,000`) for `< 60`.
2. **Old Regime Special-Rate Capital Gains Separation ([`tax_calculator.py`](backend/app/engine/tax_calculator.py)):**
   - Extracted shared `_compute_special_cg_tax(income, norm_ay)` so **both** `compute_new_regime` and `compute_old_regime` tax `STCG u/s 111A` (`20%`/`15%`), `LTCG u/s 112A` (`12.5%` above `₹1.25L` / `10%` above `₹1L`), and `LTCG u/s 112` (`12.5%`/`20%`) separately from slab rates, exclude special-rate CG from Section 87A rebate, and pass proper `slab_tax_income` into marginal surcharge relief.
3. **Exact Section 87A Proviso Marginal Relief (AY 2026-27 `₹12L` Rebate) ([`tax_calculator.py`](backend/app/engine/tax_calculator.py)):**
   - Replaced the `diff < max * 2.5` heuristic with the exact statutory rule capping slab tax at `(taxable_income - threshold)` whenever `slab_tax > diff`.
4. **Deterministic Sections `234A / 234B / 234C / 234F` Computation ([`tax_calculator.py`](backend/app/engine/tax_calculator.py), [`tax_models.py`](backend/app/models/tax_models.py)):**
   - Added `TaxCalculator.compute_interest_and_late_fee(...)` computing `interest_234a`, `interest_234b`, `interest_234c` (with Jun 12%/Sep 36% statutory cushions), and `late_fee_234f` (`₹5,000` / `₹1,000`) whenever `filing_date` (and optional quarterly advance-tax installments) are supplied. When `filing_date` is absent, preserves fail-safe status `UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS`.

### B. Real-World Indian Financial Document Parsers
1. **Borderless Indian Bank Statement PDFs ([`pdf_utils.py`](backend/app/parsers/pdf_utils.py), [`bank_payroll_parser.py`](backend/app/parsers/bank_payroll_parser.py)):**
   - Added `extract_borderless_text_tables()` using coordinate text column alignment strictly inside `BankAndPayrollExtractor._parse_bank_statement()` when bordered grid tables are empty (preserving vector/text parsing on Form 16/26AS/AIS).
   - Added support for `DD MMM YYYY` (`05 Apr 2025`) dates, single `Amount` + `Dr`/`Cr` columns and inline `Dr`/`Cr` amounts, multi-line wrapped narration continuations, and Indian bank interest tokens (`sb int`, `int.pd`, `interest paid`, `cr int`).
2. **Real Income Tax Portal AIS `.json` Parser ([`real_world_parsers.py`](backend/app/parsers/real_world_parsers.py), [`routes_documents.py`](backend/app/api/routes_documents.py), [`duplicate_detector.py`](backend/app/services/duplicate_detector.py)):**
   - Added `parse_portal_ais_json()` supporting official `incometax.gov.in` AIS JSON sections (`tdsTcsDetails`, `sftDetails`, `partB1`, `partB2`, `interestDetails`, `dividendDetails`), UTF-8 BOM handling in `duplicate_detector.py`, and `.json` ingestion in `/api/documents/upload`.
3. **Standalone Challan 280 / ITNS 280 PDFs ([`real_world_parsers.py`](backend/app/parsers/real_world_parsers.py), [`doc_classifier.py`](backend/app/parsers/doc_classifier.py), [`document_validation.py`](backend/app/services/document_validation.py)):**
   - Added `parse_challan_280_pdf()` extracting 7-digit BSR Code, Challan Serial No, Deposit Date, Minor Head (`100`/`300`/`400`), PAN, AY, and Total Tax Paid with PyMuPDF coordinates, wired into `derive_validated_tax_inputs_from_db()`.
4. **Broker Capital Gains (`Zerodha / Groww / CAMS`) CSV, XLSX & PDF ([`real_world_parsers.py`](backend/app/parsers/real_world_parsers.py), [`routes_documents.py`](backend/app/api/routes_documents.py), [`document_validation.py`](backend/app/services/document_validation.py)):**
   - Added `parse_broker_capital_gains_file()` parsing tradewise & summary statements into `stcg_111a`, `stcg_slab`, `ltcg_112a`, `ltcg_112`, sale consideration, acquisition cost, and pre/post **July 23, 2024** LTCG tracking.
5. **Form 16C (`Sec 194-IB`) & Form 16D (`Sec 194M`) Support ([`doc_classifier.py`](backend/app/parsers/doc_classifier.py), [`form16_parser.py`](backend/app/parsers/form16_parser.py)):**
   - Classified and parsed Form 16C rent TDS and Form 16D contractor/professional TDS separately from salary Form 16.
6. **Updated Coverage Registry ([`document_coverage_registry.py`](backend/app/registry/document_coverage_registry.py)):**
   - Updated registry entries accurately across `NON_SALARY_TDS_CERTIFICATES`, `AIS_AND_TIS`, `BANK_STATEMENTS`, `TAX_PAYMENT_CHALLANS`, and `INVESTMENT_CAPITAL_GAINS_STATEMENTS`.

### C. Customer Database Storage, Retrieval by Name & Real-World Resilience
1. **Customer Lookup & Complete Document Retrieval by Name ([`routes_clients.py`](backend/app/api/routes_clients.py)):**
   - Added `?q=` search filtering on `GET /api/clients` (name, PAN, email, mobile, or storage folder slug).
   - Added `GET /api/clients/by-name/{customer_name}/documents` returning matched firm customers (exact & partial, safely handling duplicate names via unique `<client_id>_<Name>` slugs), all uploaded DB documents (`uploaded_documents`), and all physical stage files (`01_original_documents` .. `08_financial_insights`).
2. **Portable Vault Storage Re-Anchoring ([`storage_service.py`](backend/app/services/storage_service.py)):**
   - Added safe mount/drive recovery in `PrivateStorageService.read_private_file()` so migrated or restored backups referencing previous drives/mounts re-anchor strictly inside `get_storage_root()` while keeping path-traversal (`..`) blocked (`HTTP 403`).
3. **Mixed Digital + Scanned PDF OCR & Auto-Unlock Passwords ([`pdf_utils.py`](backend/app/parsers/pdf_utils.py), [`routes_documents.py`](backend/app/api/routes_documents.py)):**
   - Upgraded `open_pdf_with_text_and_ocr()` to inspect pages individually and OCR scanned pages inside mixed digital/scanned multi-page PDFs (previously skipped whenever Page 1 had `>= 20` characters).
   - Expanded `_build_client_unlock_passwords()` to automatically test TRACES/AIS (`pan_lower + DDMMYYYY`, `PAN + DDMMYYYY`), `DDMMYYYY`/`DDMMYY`, and Bank PDF (`NAME4 + DDMM`/`DDMMYYYY`) combinations before prompting.
   - Applied `strict_null_clean()` before DB JSON persistence to prevent `NaN`/`Infinity` crashes, enabled UTF-8 BOM handling in `inspect_file_integrity_and_mime()`, added `.json` to the frontend upload picker in [`DocumentIntelligenceModule.jsx`](src/components/modules/document-intelligence/DocumentIntelligenceModule.jsx), and hardened PostgreSQL `search_path` initialization in [`session.py`](backend/app/db/session.py).

### D. Render Hosted Connectivity & POSIX Path Fixes (`bf0e5c1`)
- Updated `getApiBaseUrl()` in [`src/services/apiClient.js`](src/services/apiClient.js) so `.onrender.com` / `https:` hosted origins route to `https://ca-bharat-backend.onrender.com` even when `VITE_LOCAL_ONLY` is unset, while `localhost` / `127.0.0.1` remain strictly local.
- Updated `get_local_data_root()` in [`backend/app/db/session.py`](backend/app/db/session.py) and [`backend/app/config.py`](backend/app/config.py) so Linux containers ignore Windows `D:/...` drive-letter paths and resolve `./local_data` cleanly.
- Added `HEAD /` support in [`backend/app/main.py`](backend/app/main.py) and explicit Render env defaults in [`render.yaml`](render.yaml).

---

## 3. Verified Test & Build Evidence (Executed After Final Code Edits)

- **Complete Backend Pytest (`python -m pytest backend/tests -q`):** **`145 passed, 1 warning in 320.58s`** (`0` failed, `0` skipped), including the 5 real-world end-to-end tests in [`backend/tests/test_real_ca_daily_readiness.py`](backend/tests/test_real_ca_daily_readiness.py).
- **Frontend Vitest (`npm test -- --run`):** **`15` test files passed, `51` tests passed** (`0` failed).
- **Frontend Production Build (`npm run build`):** **`609` modules transformed cleanly in `658ms`**.

---

## 4. Known Boundaries Still Requiring Human / External Steps

1. **ITR-2 through ITR-7 Portal Filing:** `evaluate_finalization_gate` (`backend/app/services/finalization_gate.py`) permits e-filing finalization only for `ITR-1`. Full portal XML/JSON builders & compliance checks for `ITR-2` (Schedule FA/AL/scrip-wise 112A), `ITR-3` (full BS/P&L/Sec 32 depreciation JSON), `ITR-4` verification, `ITR-5/6/7`, `Form 3CA/3CB/3CD`, and `Tax Year 2026-27` (Income-tax Act, 2025) are outside unrestricted production finalization.
2. **Official ITD Utility & Software ID Verification:** Local validation checks Draft-04 CBDT schemas on disk (`portal_acceptance_verified=False`, `SWCreatedBy="UNREGISTERED_CA_BHARAT_LOCAL"`). Cross-validation inside the official Income Tax Department Offline Utility on anonymized real filings and registration of `CBDT_REGISTERED_SOFTWARE_ID` are external prerequisites before unattended live submission.
3. **Host Environment Constraint:** Scanned/image OCR uses `Windows.Media.Ocr` (active on Windows) or local `tesseract` binary (absent on default Linux Render containers). Handwritten or `<120 DPI` scans still require manual verification inside Document Intelligence.
