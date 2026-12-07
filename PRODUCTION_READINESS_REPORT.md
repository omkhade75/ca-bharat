# CA Bharat AI — Production Readiness & Release Assessment Report (Phase 08)

**Assessment Date:** 7 December 2026  
**Final Readiness Classification:** **`CONTROLLED CA PILOT READY` (Restricted to Verified ITR-1 Scope) — `NOT READY` for Unrestricted Multi-Form Production**

> Per strict release governance, passing automated tests alone does NOT authorize unrestricted production rollout. Live comparison against the Income Tax Department offline Java/JSON utility and an independent double-blind pilot with a practicing Chartered Accountant on authorized anonymized taxpayer cases remain external prerequisites before expanding beyond the controlled pilot.

---

## 1. Strict Local-Only & Architectural Compliance
- **Storage & Database:** `100%` local SQLite (`DATABASE_URL=sqlite:///...`) + confined firm/client/AY directories (`D:\CA_Bharat_Local_Data\firms\<firm_id>\<client_id>_<Name>\AY_2026_27\`). Configurable via `CA_BHARAT_DATA_ROOT` / `installer\Setup_CA_Bharat_AI.ps1`.
- **Zero Cloud AI / External Storage:** Runtime code (`backend/app/`) verified free of OpenAI, Anthropic, Gemini, Supabase, Firebase, or S3 calls; explicit runtime fail-closed guards block cloud database URLs when `LOCAL_ONLY_MODE=true`.
- **Local Offline OCR Active:** Verified on this workstation via `local_ocr.get_ocr_status()`: `WINDOWS_MEDIA_OCR` (`en-GB`, `en-US`) active and extracting scanned image-only & rotated PDFs locally (Tesseract binary not installed on host OS; WinRT local OCR provides zero-network extraction).

---

## 2. Supported Document Registry (`GET /api/filing/document-coverage`)
Cataloged across **`20` document categories** in `backend/app/registry/document_coverage_registry.py`:
- **Supported (`12`):** Salary Certificates (Form 16 Part A/B, 12 monthly payslips), Non-Salary TDS (Form 16A, Form 16B), Form 26AS (Initial/Corrected), AIS & TIS, Bank Statements (PDF/CSV/XLSX), Interest & FD Advice Certificates, Business/Professional Invoices, GST Returns (`GSTR-1`, `GSTR-3B`, GST vouchers), Sales & Purchase Registers, Operating/Wage/Farm Expense Records, Financial Statements (P&L, Balance Sheet), Property & Rent Records (`RENT_AGREEMENT`, `RENT_RECEIPT`, `MUNICIPAL_TAX_RECEIPT`), Agricultural Records (`7/12` Land Record, Mandi Crop Receipts, Farm Declarations).
- **Partial (`5`):** Tax Payment Challans (Challan 280 standalone layout partial), Housing/Business Loan Certificates, Capital Gains / AIS `SFT-017` Broker Statements, Chapter VI-A Certificates (`80C`/`80D`/`80G` standalone receipts).
- **Explicitly Unsupported (`3` — fail closed / manual CA workflow):** Form 16C/16D variants inside non-salary, Prior-Year ITRs / Brought-Forward Loss Schedules (`PRIOR_YEAR_ITRS`), and Tax Audit Reports (`Form 3CA/3CB/3CD`).

---

## 3. Extraction Accuracy & Real-World Multi-Layout Evidence
Tested across synthetic fixtures (`Government_Employee_20L`, `CA_Bharat_AI_Document_Database_V3`) AND independently constructed diverse layouts (`backend/tests/test_phase8_real_world_layouts_and_accuracy.py`, recorded in `investor_demo_evidence/core_backend_final/phase8_layout_accuracy.json`):

| Layout / Format Tested | Key Extracted Values | Accuracy Result |
|---|---|---|
| Independent 2-Col Corporate Form 16 Part B (Indian lakhs `12,34,567.00`) | Gross `1,234,567.00`, Std Ded `75,000.00` | **100% Matched** |
| AES-256 Password-Protected PDF (Wrong/Missing vs Authorized Password) | Un-unlocked -> `PARSING_FAILED` (`PASSWORD_REQUIRED`), Unlocked -> `1,850,000.00` | **100% Matched** |
| Image-Only Scanned Interest Certificate PDF (`Windows.Media.Ocr`) | OCR text extracted, status `PARSED` | **100% Matched** |
| 90°-Rotated Scanned PDF (`local_ocr` orientation scoring & deskew) | OCR text recovered cleanly, status `PARSED` | **100% Matched** |
| Multi-Page Repeated-Header Form 26AS (`Sec 192 + Sec 194A`) | Total TDS `114,700.00` (`110,500 + 4,200`) | **100% Matched** |
| Synthetic `Government_Employee_20L` (`26` docs) & V3 `02_shopkeeper` (`72`), `04_student` (`21`), `03_company` (`75`), `05_farmer` (`21`) | All primary amounts, TDS, BS (`3,681,000`), P&L (`1,100,000`/`1,550,000`), Agri (`384,000`) verified against independent inspection | **Verified** |

*Honesty Note:* Accuracy metrics reflect structured synthetic and independently constructed test templates; un-tested real-world employer/bank exotic PDF templates and handwritten/low-DPI scans (<120 DPI) will exhibit lower accuracy and trigger CA manual review (`CA_REVIEWED` / `MANUAL_INPUT_REQUIRED`).

---

## 4. Statutory Rule Coverage & ITR-1..ITR-7 Support Matrix
- **AY Isolation (`backend/app/registry/statutory_versions.py`):** Dedicated rulesets for `AY 2024-25`, `AY 2025-26`, and `AY 2026-27` (Income-tax Act, 1961); `Tax Year 2026-27` (Income-tax Act, 2025) remains explicitly unsupported/fail-closed.
- **Tax Engine Enhancements (`backend/app/engine/tax_calculator.py`):** Verified AY-versioned slabs, New vs Old Regime Standard Deduction (`₹75,000` / `₹50,000`), Sec 87A rebate excluding special-rate CG, Sec 111A (`20%`/`15%`) & Sec 112A (`12.5%` over `₹1.25L`), Surcharge (`10%–25%` New / `10%–37%` Old) **with Statutory Marginal Relief verified at ₹50,50,000 (`surcharge = ₹35,000.00`)**, 4% Cess, and Sec 288B rounding. Sec 234A/234B/234C/234F remain explicitly `UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS` unless verified filing dates/challans exist.
- **ITR-1..ITR-7 Matrix (`GET /api/filing/itr-support-matrix`):**
  - **`ITR-1 (Sahaj)`:** **`SUPPORTED_FOR_LOCAL_PREP_WITH_CA_REVIEW`** (`542` schema nodes mapped, Draft-04 validation, local `ITR_1_Prepared.pdf` + `ITR_1_Filing_Worksheet.xlsx`). Edge schedules (`Schedule 80U`, Sec 89 relief Form 10E) explicitly marked `UNSUPPORTED`.
  - **`ITR-2`, `ITR-3`, `ITR-4`:** **`ELIGIBILITY_AND_CALCULATION_PARTIAL`** (Rule 12 routing & income/tax calculations active; full official CBDT filing JSON builders/exports unsupported).
  - **`ITR-5`, `ITR-6`, `ITR-7`:** **`UNSUPPORTED` / `UNSUPPORTED_PREVIEW_ONLY`** (`ITR-6` corporate P&L/BS preview explicitly blocks individual slabs & finalization).

---

## 5. Duplicate Detection, Revision Management & Failure Recovery Evidence
Verified by `backend/tests/test_phase8_failure_recovery_and_security.py` and `test_phase7_security_and_mutations_acceptance.py`:
- **Upload Integrity & Cross-Customer Guard:** Disguised `.exe` (`MZ...`) and HTML/XSS payloads rejected with `HTTP 400`. Documents containing another real taxpayer's PAN (`BBBBB2222B` uploaded under `AAAAA1111A`) flagged `pan_mismatch=True` (`document_state=REVIEW_REQUIRED`) and blocked at the Finalization Gate.
- **4-Level Duplicate & Revision Detection (`backend/app/services/duplicate_detector.py`):**
  - `LEVEL_1_EXACT_HASH`: Renamed identical bytes flagged `"Already uploaded"`.
  - `LEVEL_2_NORMALIZED_CONTENT`: Rescanned/re-exported PDF with different SHA-256 metadata flagged `"Possible duplicate"`.
  - `LEVEL_3_DOCUMENT_IDENTITY`: Revised Form 26AS (`80,000 -> 95,000`) flagged `"Revised document"` with field-level diff; `POST /api/documents/{doc_id}/resolve-revision` marks prior version `SUPERSEDED` (`is_latest_version=False`), prevents summing old+new TDS, and invalidates stale downstream CA approvals.
  - `LEVEL_4_FINANCIAL_EVENT`: Corroborates matching statutory events across complementary docs while preserving distinct Q1–Q4 transactions of equal amounts (`₹8,000`).
- **Chaos & Recovery Tested:** Simulated Disk Full (`ENOSPC`) rolled back cleanly with `0` partial SQLite rows; `12`-page large PDF extracted; corrupt/truncated PDF flagged `PARSING_FAILED`; isolated backup/restore recovered missing vault files cleanly; Finalization Gate (`GET /api/filing/client/{id}/finalization-gate`) blocked corporate/synthetic/unreviewed returns across all 11 prerequisites.

---

## 6. Security, Privacy & Local Installer Verification
- **Production Security:** `STRICT_PRODUCTION_SECURITY=true` confirmed blocking `/api/auth/session` with `HTTP 403`; bcrypt password hashing, JWT expiry, cross-firm RBAC (`401`/`403`), folder isolation (`<client_id>_<Name>`), secret-free audit logs, and `.gitignore` + `git ls-files` exclusion of `*.db`/`backend/.env`/`CA_Bharat_Local_Data/` verified.
- **CA Installer & Operations Suite:** Created `installer\Setup_CA_Bharat_AI.ps1` (verified `PS1_PARSE_ERRORS=0`), `Start_CA_Bharat_AI.bat`, `Backup_CA_Bharat_Data.bat`, `Restore_CA_Bharat_Data.bat`, `Update_And_Migrate.bat`, `docs\CA_LOCAL_USER_GUIDE.md`, and `docs\CONTROLLED_CA_PILOT_PROTOCOL.md`.

---

## 7. Regression & Browser Test Summary (Executed After Final Edits)
- **Complete Backend Pytest (`python -m pytest backend/tests -v`):** **`139 passed`**, `0` failed, `0` skipped (`324.59s`).
- **Frontend Vitest (`npm test -- --run`):** **`15 files / 50 tests passed`**, `0` failed (`17.08s`).
- **Production Vite Build (`npm run build`):** **`609` modules built** in `744ms` (`exit code 0`).
- **Live Browser Verification (`http://127.0.0.1:5173`):** Landing Page (Light & Dark themes), CA Sign-In, Dashboard, Customer Directory, Firm Settings, Document Intelligence, Tax Reconciliation, ITR Workbench, and Insights & Delivery rendered with **`0` console errors** and **`0` HTTP 500 responses**.

---

## 8. Official Utility Verification, Pilot Status & Remaining External Blockers
1. **External Income Tax Department Utility Comparison (`NOT RUN — EXTERNAL DEPENDENCY`):** Live ITD Java/offline desktop utility is not installed on this workstation, and official e-Filing Gazette PDF Notification `45/2026` URLs return `HTTP 403 Access Denied` on programmatic download. JSON payloads are locally validated against bundled CBDT AY 2024-25..2026-27 Draft-04 JSON schemas (`POST /api/filing/statutory-resources/verify-local`), which does NOT guarantee live ITD portal acceptance until compared against the official utility.
2. **Controlled Real CA Pilot (`PRE-PILOT — EXTERNAL CA & ANONYMIZED REAL FILES REQUIRED`):** All synthetic benchmarks pass, and `docs\CONTROLLED_CA_PILOT_PROTOCOL.md` is ready; actual independent sign-off by a practicing CA on >= 5 anonymized real taxpayer `ITR-1` cases remains pending external CA participation.
3. **Unimplemented Scope Remains Blocked:** Full `ITR-2` (Schedule CG/FA), `ITR-3` (full BP/BS/Depreciation XML/JSON), `ITR-4`, `ITR-5`, `ITR-6`, `ITR-7`, Tax Audit `3CD`, and `Tax Year 2026-27` (2025 Act) remain explicitly non-finalizable.
