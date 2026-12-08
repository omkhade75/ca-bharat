# CA Bharat AI — Production Readiness & Release Assessment Report (Phase 09 / 09B)

**Assessment Date:** 8 December 2026  
**Final Readiness Classification:** **`ITR-1 (Sahaj) Limited-Practice Beta / Controlled Real CA Local Desktop Release` (Mandatory CA Partner Review Required; Cross-Check Against Official ITD Offline Utility v1.2.5 Before Portal Submission) — `NOT READY` for Unrestricted Multi-Form (`ITR-2..7`) or `Tax Year 2026-27` (2025 Act) Production**

> Per strict release governance, automated test passes validate internal statutory math, local storage confinement, duplicate protection, and Draft-04 schema conformance, but do NOT authorize unattended filing or multi-form rollout. Live comparison using the official Income Tax Department Common Offline Utility v1.2.5 on Windows and clean second-PC installer validation remain external prerequisites before expanding beyond a controlled single-workstation CA pilot.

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
- **Tax Engine Enhancements (`backend/app/engine/tax_calculator.py`):** Verified AY-versioned slabs (`AY 2024-25`, `2025-26`, `2026-27`), New vs Old Regime Standard Deduction (`₹75,000` / `₹50,000`), Sec `80CCD(2)` employer-category ceilings (`CGOV`/`SGOV` 14% Old & New; `OTH`/`PSU` 10% Old / 14% New; `PE` blocked; `Basic+DA` salary base), independent Sec `80D` Self vs Parents buckets + cash preventive checkup (`<= ₹5,000`) + senior medical expenditure + anti-spillover guard, Sec `57(iia)` Family Pension `min(1/3, ₹25k New / ₹15k Old)`, Sec `80U` (₹75k/₹1.25L Old + `Form 10-IA`/UDID tracking), Sec `89(1)` relief applied post-Cess with Form 10E provenance warning, Dividend & CG 15% Surcharge Cap above ₹2 Cr, Sec 87A rebate + marginal relief, 4% Cess, and Sec 288A/288B rounding. Sec 234A/234B/234C/234F remain explicitly `UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS` unless verified filing dates/challans exist.
- **ITR-1..ITR-7 Matrix (`GET /api/filing/itr-support-matrix`):**
  - **`ITR-1 (Sahaj)`:** **`SUPPORTED_FOR_LOCAL_PREP_WITH_CA_REVIEW`** (`542` schema nodes mapped, AY 2024-25..2026-27 Draft-04 validation, Part A `EmployerCategory`, Sec `80CCD(2)`, `Schedule 80D`, `Schedule 80U`, `Section 89`, local `ITR_1_Prepared.pdf` + `ITR_1_Filing_Worksheet.xlsx`). Edge schedules (`Schedule 80DD / 80G / 80GGA / 80GGC / 80EE / 80EEA / 80EEB`) and manual Form 10E / Form 10-IA PDF attachments remain explicitly tracked as unsupported.
  - **`ITR-2`, `ITR-3`, `ITR-4`:** **`ELIGIBILITY_AND_PARTIAL_PREVIEW_ONLY`** (Rule 12 routing & income/tax calculations active; full official CBDT filing JSON builders/exports unsupported).
  - **`ITR-5`, `ITR-6`, `ITR-7`:** **`UNSUPPORTED` / `UNSUPPORTED_PREVIEW_ONLY`** (`ITR-6` corporate P&L/BS preview explicitly blocks individual slabs & finalization).

---

## 5. Duplicate Detection, Revision Management & Failure Recovery Evidence
Verified by `backend/tests/test_phase8_failure_recovery_and_security.py` and `test_phase7_security_and_mutations_acceptance.py`:
- **Upload Integrity & Cross-Customer Guard:** Disguised `.exe` (`MZ...`) and HTML/XSS payloads rejected with `HTTP 400`. Documents containing another real taxpayer's PAN (`BBBBB2222B` uploaded under `AAAAA1111A`) flagged `pan_mismatch=True` (`document_state=REVIEW_REQUIRED`) and blocked at the Finalization Gate.
- **4-Level Duplicate & Revision Detection (`backend/app/services/duplicate_detector.py`):**
  - `LEVEL_1_EXACT_HASH`: Renamed identical bytes flagged `"Already uploaded"`.
  - `LEVEL_2_NORMALIZED_CONTENT`: Rescanned/re-exported PDF with different SHA-256 metadata flagged `"Possible duplicate"`.
  - `LEVEL_3_DOCUMENT_IDENTITY`: Revised Form 26AS (`80,000 -> 95,000`) flagged `"Revised document"` with field-level diff; `POST /api/documents/{doc_id}/resolve-revision` marks prior version `SUPERSEDED` (`is_latest_version=False`), prevents summing old+new TDS, and invalidates stale downstream CA approvals.
  - `LEVEL_4_FINANCIAL_EVENT`: Corroborates matching statutory events across complementary docs, detects overlapping `BANK_STATEMENT` transaction windows, and detects **cross-format invoice duplicates (`PDF <-> XLSX <-> CSV`)** & partial register row overlaps via normalized identity tuples (`supplier_gstin`, `invoice_number_norm` with leading-zero normalization, `invoice_date`/FY, `taxable_amount`, `cgst`/`sgst`/`igst`, `transaction_type` preserving `CREDIT_NOTE` vs `DEBIT_NOTE`) while ensuring superseded/duplicate documents or duplicate rows never inflate consolidated revenue, expenditure, GST, or tax credits (`pdf_excel_invoice_duplicate_caught: true`).
- **Chaos, Deletion Journal & Recovery Tested:** Simulated Disk Full (`ENOSPC`) rolled back cleanly with `0` partial SQLite rows; `12`-page large PDF extracted; corrupt/truncated PDF flagged `PARSING_FAILED`; isolated encrypted backup/restore with configurable retention (`BACKUP_RETENTION_COUNT=10`, `BACKUP_RETENTION_DAYS=90`) recovered missing vault files cleanly; `DeletionJournalService` (`logs/deletion_journal.json` + startup/manual sweep) safely tracks and sweeps post-commit filesystem orphans; Finalization Gate (`GET /api/filing/client/{id}/finalization-gate`) blocked corporate/synthetic/unreviewed returns across all 11 prerequisites.

---

## 6. Security, Privacy & Local Installer Verification
- **Production Security:** `STRICT_PRODUCTION_SECURITY=true` confirmed blocking `/api/auth/session` with `HTTP 403`; bcrypt password hashing, JWT expiry, cross-firm RBAC (`401`/`403`), folder isolation (`<client_id>_<Name>`), secret-free audit logs, and `.gitignore` + `git ls-files` exclusion of `*.db`/`backend/.env`/`CA_Bharat_Local_Data/` verified.
- **CA Installer & Operations Suite:** Created `installer\Setup_CA_Bharat_AI.ps1` (verified `PS1_PARSE_ERRORS=0`), `Start_CA_Bharat_AI.bat`, `Backup_CA_Bharat_Data.bat`, `Restore_CA_Bharat_Data.bat`, `Update_And_Migrate.bat`, `docs\CA_LOCAL_USER_GUIDE.md`, and `docs\CONTROLLED_CA_PILOT_PROTOCOL.md`.

---

## 7. Regression & Browser Test Summary (Executed After Final Edits — Phase 09B)
- **Complete Backend Pytest (`python -m pytest backend/tests -q`, `PYTHONPATH=backend`):** **`159 passed`**, `0` failed, `0` skipped (`471.83s`).
- **Frontend Vitest (`npm test -- --run`):** **`15 files / 51 tests passed`**, `0` failed (`27.60s`).
- **Production Vite Build (`npm run build`):** **`609` modules built** in `1.04s` (`exit code 0`).
- **Full Windows Installer Run (Without `-SkipPipInstall`):** Verified `installer\Setup_CA_Bharat_AI.ps1` end-to-end (`exit 0`), generating two independent Fernet keys (`DOCUMENT_ENCRYPTION_KEY`, `BACKUP_ENCRYPTION_KEY`), hydrating `backend/.env` in `config.py`, registering first-time CA Partner (`200`), verifying SQLite WAL (23 tables, 13 migrations), restart retention, and `STRICT_PRODUCTION_SECURITY=true` demo block (`403`). **Clean second Windows OS verification remains `PENDING`**.
- **Live Browser Verification (`http://127.0.0.1:5173`):** Verified Archived pill badge + `Restore Taxpayer`, end-to-end `GOVEP9911K` government-employee lifecycle (`12/12` PDFs + duplicate rejection + initial->corrected Form 26AS resolution + `₹7,310` payable New Regime + ITR-1 prep `42/51` + CA Sign-Off + PDF/Excel downloads + `12/12` original & `173` artifact files on disk + insights HTTP 200 after `insights_agent.py` list-coercion fix + backend restart persistence + Partner hard-delete `186` files / `0` orphans) with **`0` console errors** and **`0` HTTP >= 400 errors**.

---

## 8. Official Utility Verification, Pilot Status & Remaining External Blockers
1. **External Income Tax Department Offline Utility Comparison (`BLOCKED BY EXTERNAL DOWNLOAD RESET — NOT FABRICATED`):** Inspected `https://www.incometax.gov.in/iec/foportal/downloads/income-tax-returns` (`200 OK`) and identified the official AY 2026-27 Common Offline Utility (`ITR-1..ITR-4`): `ITDe-Filing-2026-Setup-1.2.5.zip` (`45.7 MB` / `47,963,254` bytes, v1.2.5 released `16-Oct-2026`, Windows `.exe` installer with no separate Java runtime requirement). Automated download dropped mid-transfer at `23,855,104` bytes (`ReadTimeout` / `curl (35) Recv failure: Connection was reset` / `curl (28)`). Live utility execution will resume immediately once the owner completes the manual browser download; JSON payloads currently validate against bundled CBDT AY 2024-25..2026-27 Draft-04 JSON schemas (`ITR-1_2026_Main_V1.1.json`).
2. **Clean Second Windows Machine Test (`PENDING`):** Verified on primary Windows development workstation (`WINDOWS_MEDIA_OCR` active; Tesseract binary not installed); clean second Windows PC acceptance remains pending.
3. **Controlled Real CA Pilot (`PRE-PILOT — EXTERNAL CA & ANONYMIZED REAL FILES REQUIRED`):** All synthetic benchmarks pass, and `docs\CONTROLLED_CA_PILOT_PROTOCOL.md` is ready; actual independent sign-off by a practicing CA on >= 5 anonymized real taxpayer `ITR-1` cases remains pending external CA participation.
4. **Unimplemented Scope Remains Blocked:** Full `ITR-2` (Schedule CG/FA), `ITR-3` (full BP/BS/Depreciation XML/JSON), `ITR-4`, `ITR-5`, `ITR-6`, `ITR-7`, Tax Audit `3CD`, and `Tax Year 2026-27` (2025 Act) remain explicitly non-finalizable.
