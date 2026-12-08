# CA Bharat AI — Local-First Tax Preparation & Statutory Reconciliation Workbench

> **Core Philosophy:** **Deterministic Rules Engine + Local Document Intelligence + Mandatory CA Sign-off**  
> *"All client documents, SQLite records, OCR, financial calculations, and JSON/Excel workpapers run strictly on the CA's workstation — zero client PII is sent to external AI providers."*

---

## 1. Deployment Modes (Local Practice vs. Hosted Preview)

- **Recommended Production Mode (Local Windows Workstation):** Configured via [`installer/Setup_CA_Bharat_AI.ps1`](installer/Setup_CA_Bharat_AI.ps1) using local SQLite (`sqlite:///./ca_bharat.db`), private per-client storage under `CA_BHARAT_DATA_ROOT`, local PyMuPDF + `pdfplumber` parsing, and local `Windows.Media.Ocr` (with local `tesseract` fallback).
- **Hosted Preview (`render.yaml`):** [https://ca-bharat-ai.onrender.com](https://ca-bharat-ai.onrender.com) paired with [https://ca-bharat-backend.onrender.com](https://ca-bharat-backend.onrender.com). Intended strictly for interactive preview/demo — runs ephemeral SQLite storage (`sqlite:///./ca_bharat.db`, `ALLOW_SUPABASE=false`) without a Linux Tesseract binary.
- **Full Technical Audit:** See [`REAL_CA_DAILY_READINESS_REPORT.md`](REAL_CA_DAILY_READINESS_REPORT.md) for detailed module changes, live browser E2E results, and statutory scope boundaries.

---

## 2. Core Capabilities Implemented

### A. Statutory Direct Tax Engine (`AY 2024-25`, `AY 2025-26`, `AY 2026-27`)
- **Age-Aware Old Regime Slabs & Deductions:** General (`< 60`), Senior Citizen (`60–79`, `0–₹3L` @ 0%), and Super Senior Citizen (`80+`, `0–₹5L` @ 0%) slabs resolved dynamically from `dob_or_doi`, paired with **Section `80TTB`** (`₹50,000` deposit interest deduction for `>= 60`) and **Section `80TTA`** (`₹10,000` savings interest deduction for `< 60`).
- **Special-Rate Capital Gains Separation:** Both New (`Sec 115BAC`) and Old Regimes segregate `STCG u/s 111A`, `LTCG u/s 112A` (with pre/post July 23, 2024 rate awareness), and `LTCG u/s 112` from slab income, exclude special-rate CG from Section `87A` rebate, and compute accurate marginal surcharge relief.
- **Exact Section `87A` Proviso Marginal Relief:** Deterministic statutory cap (`slab_tax <= taxable_income - threshold`), including AY `2026-27` `₹12L` New Regime threshold.
- **Deterministic Interest & Late Fees (`Sec 234A / 234B / 234C / 234F`):** Exact quarterly advance-tax shortfall and filing-date interest/fee computation when filing date & challans are provided, preserving fail-safe `UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS` status when omitted.
- **Rule 12 ITR Form Eligibility (`ITR-1` to `ITR-4`):** Evaluates salary, house properties, business/presumptive `44AD`/`44ADA`, capital gains, directorships, and thresholds with full legal citations.

### B. Real-World Indian Tax Document Parsers
- **Form 16 (Part A & Part B), Form 16C (`194-IB`) & Form 16D (`194M`):** Extracts TRACES pipe-delimited quarterly TDS summary (`Q1..Q4`), Sec 17 salary breakup, standard deduction, and Chapter VI-A (`80C`, `80D`, etc.) deductions.
- **TRACES Form 26AS (Part A, B & D):** Multi-line TDS Deductor/TAN extraction (`192`, `194A`, dividends, etc.) and Part D Self-Assessment / Advance Tax Challan parsing.
- **Official Income Tax Portal AIS `.json` & PDF AIS/TIS:** Parses native `incometax.gov.in` AIS JSON sections (`tdsTcsDetails`, `sftDetails`, `partB1`, `partB2`, `interestDetails`, `dividendDetails`) alongside PDF AIS/TIS summaries.
- **Borderless Bank Statements & Interest Certificates:** Coordinate-column table extraction (`extract_borderless_text_tables`), `DD MMM YYYY` date parsing, inline/columnar `Dr`/`Cr` amounts, multi-line narration continuation, and interest-credit classification.
- **Standalone Challan 280 (`ITNS 280`) & Broker Capital Gains:** Extracts 7-digit BSR codes, Challan Serial Numbers, Deposit Dates, and Minor Heads (`100`/`300`/`400`), plus `Zerodha / Groww / CAMS` CSV/XLSX/PDF capital-gains statements.
- **Scanned Page OCR & Password Unlock:** Mixed digital/scanned PDFs inspect every page individually and OCR image-only pages; encrypted TRACES, AIS, and bank PDFs automatically test common PAN/DOB/name password patterns before prompting.

### C. Customer Vault Storage, Name Search & Data Integrity
- **Customer Lookup & Complete Document Retrieval by Name:**
  - `GET /api/clients?q=...` searches across customer name, PAN, email, mobile, and storage slug.
  - `GET /api/clients/by-name/{customer_name}/documents` retrieves matching client profiles (including duplicate-name disambiguation via `<client_id>_<Name>` folders), DB document metadata, and organized physical folders (`01_original_documents` .. `08_financial_insights`).
- **4-Level Duplicate & Revision Guardrails:** SHA-256 file hashing, normalized content comparison, certificate/invoice identity checks, financial-event deduplication, and version lineage with CA approval before overwriting verified numbers.
- **Portable Storage Re-Anchoring:** Safely re-anchors moved local vault paths inside `get_storage_root()` while blocking path traversal (`HTTP 403`).

---

## 3. Scope Boundaries & Disclosure

1. **Official Portal Finalization Scope (`ITR-1` Only):** `evaluate_finalization_gate` (`backend/app/services/finalization_gate.py`) restricts final return lock/JSON package emission to **`ITR-1`**. Multi-form tax computation (`ITR-2`, `ITR-3`, `ITR-4`) and workpapers are supported for CA review, while full portal schema builders and external ITD offline utility validation for `ITR-2` through `ITR-7` remain outside final filing scope.
2. **External ITD Offline Utility Verification:** Local JSON validation runs against bundled Draft-04 CBDT schemas (`portal_acceptance_verified=False`, `SWCreatedBy="UNREGISTERED_CA_BHARAT_LOCAL"`). Cross-verification in the official Income Tax Department Offline Utility and registration of `CBDT_REGISTERED_SOFTWARE_ID` are external prerequisites prior to unattended e-filing submission.
3. **OCR Hardware Dependency:** Scanned PDFs rely on local `Windows.Media.Ocr` (Windows) or `tesseract` (Linux/macOS); handwritten or `<120 DPI` scans require manual CA verification inside Document Intelligence.

---

## 4. Near-to-Real Sample Client Pack (`AY 2026-27`)

A realistic, mathematically reconciled 6-document test pack (using **strictly fictitious taxpayer details** modeled on real TRACES, Portal AIS `.json`, HDFC Bank, and ITNS 280 layouts) is included at [`sample_data/realistic_ca_client_ay2026_27/`](sample_data/realistic_ca_client_ay2026_27/) and can be regenerated via [`backend/scripts/generate_realistic_sample_pack.py`](backend/scripts/generate_realistic_sample_pack.py):

- **Assessee:** Prakash Narayan Kulkarni (`PAN: ABCPK7842L`, DOB: `1984-06-15`, Profile: `SALARIED`, AY `2026-27`, Expected: `ITR-1`)
- **Files Included (`MANIFEST.json`):**
  1. `01_Form16_PartAB_TRACES_AY2026_27.pdf` — Gross Salary `₹16,95,000` (`₹16,50,000` + `₹45,000` perquisites), Sec `192` TDS `₹1,42,000`, Chapter VI-A `80C ₹1,50,000` + `80D ₹25,000`
  2. `02_Form26AS_TRACES_AY2026_27.pdf` — Part A Salary TDS `₹1,42,000`, Part B FD Interest `₹82,000` (`194A` TDS `₹8,200`), Part D Advance Tax Challan `₹12,000`
  3. `03_Portal_AIS_AY2026_27.json` — Official `incometax.gov.in`-structured JSON (Salary `₹16,95,000`, FD `₹82,000`, Savings `₹21,400`, Dividend `₹18,500`)
  4. `04_HDFC_Bank_Statement_FY2025_26.pdf` — Opening `₹1,50,000`, Credits `₹14,07,900`, Debits `₹4,92,000`, Closing `₹10,65,900`
  5. `05_Challan_ITNS280_AdvanceTax.pdf` — Advance Tax (`Minor Head 100`) `₹12,000`
  6. `06_HDFC_Interest_Certificate_FY2025_26.pdf` — Savings `₹21,400` + FD `₹82,000` (`TDS ₹8,200`)

### Demo Sign-In Accounts
| Role | Email / Username | Password |
|---|---|---|
| **CA Partner** | `ca.partner@cabharat.demo` | `DemoPartner!2026` |
| **CA Senior Associate** | `ca.staff@cabharat.demo` | `DemoStaff!2026` |

---

## 5. Technology Stack

- **Frontend:** React `19.2.0`, Vite `8.0.16`, Tailwind CSS `4.2.1`, Recharts `3.8.1`, Lucide React
- **Backend:** FastAPI, Python `3.11+`, Pydantic v2, SQLAlchemy ORM, PyMuPDF (`fitz`), `pdfplumber`, OpenPyXL
- **Local Storage & OCR:** SQLite (`sqlite:///./ca_bharat.db`), `CA_BHARAT_DATA_ROOT`, `Windows.Media.Ocr` / `tesseract`
- **Testing:** Pytest + Pytest-Asyncio (Backend), Vitest + Testing Library (Frontend), Grafana k6 (`npm run test:perf`)

---

## 6. Verified Test & Build Status

Executed cleanly against the current commit:

- **Backend Pytest Suite (`python -m pytest backend/tests -q`):** **`148 passed, 1 warning in 326.18s (0:05:26)`** (`0` failed, `0` skipped)
- **Frontend Vitest Suite (`npm test -- --run`):** **`15` test files passed, `51` tests passed** (`0` failed)
- **Frontend Production Build (`npm run build`):** **`609` modules transformed in `828ms`**
- **Live Browser E2E Verification (`http://127.0.0.1:5173`):** Verified full workflow on `sample_data/realistic_ca_client_ay2026_27/` (`Prakash Narayan Kulkarni`, `ABCPK7842L`) across onboarding, search-by-name, 6-document extraction & verification, reconciliation (`6 Total / 1 Open`, intentional `DIV-001` `₹18,500` mismatch), tax computation (`GTI ₹18,16,900`, Recommended New Regime Tax `₹1,54,315`, Prepaid `₹1,62,200`, Refund `₹7,890`), ITR-1 Studio, CA Reports, and Financial Intelligence with `0` console errors and `0` HTTP `>= 400` responses.

---

## 7. Quick Start (Local Workstation)

```powershell
# 1. Clone the repository
git clone https://github.com/omkhade75/ca-bharat.git
cd ca-bharat

# 2. Frontend setup
npm install
npm run dev
# Frontend runs at http://localhost:5173

# 3. Backend setup (in a second terminal)
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:PYTHONPATH = "."
python -m uvicorn app.main:app --reload --port 8000
# Backend runs at http://localhost:8000
```

Alternatively, on Windows workstations, run [`installer/Setup_CA_Bharat_AI.ps1`](installer/Setup_CA_Bharat_AI.ps1) to configure a dedicated local CA data root and virtual environment.
