<div align="center">

# 🇮🇳 CA Bharat AI
### **Intelligent Indian Tax Preparation, Reconciliation & Statutory Compliance Suite**

*Built for Practicing Chartered Accountants, Tax Firms & Article Assistants — Combining Deterministic Income Tax Logic, Local Document OCR & Mandatory Partner Sign-Off*

[![Live Frontend](https://img.shields.io/badge/Live%20Web%20App-ca--bharat--ai.onrender.com-10B981?style=for-the-badge&logo=render&logoColor=white)](https://ca-bharat-ai.onrender.com)
[![Live Backend API](https://img.shields.io/badge/Live%20API%20Docs-ca--bharat--backend.onrender.com-2563EB?style=for-the-badge&logo=fastapi&logoColor=white)](https://ca-bharat-backend.onrender.com/docs)
[![Statutory Scope](https://img.shields.io/badge/AY%202024--25%20to%202026--27-ITR--1%20to%20ITR--7-F97316?style=for-the-badge&logo=bookstack&logoColor=white)](#4--statutory-support-matrix-ay-2024-25-to-ay-2026-27--ty-2026-27)

[![Tests Passing](https://img.shields.io/badge/Verified%20Tests-185%20Backend%20%2B%2051%20Frontend-16A34A?style=flat-square&logo=pytest&logoColor=white)](#7--technology-stack--verified-test-baseline)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![React 19](https://img.shields.io/badge/React-19%20%2B%20Vite%208-0EA5E9?style=flat-square&logo=react&logoColor=white)](https://react.dev/)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind%20CSS-v4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![Local-First Vault](https://img.shields.io/badge/Privacy-100%25%20Local%20Encrypted%20Vault-6366F1?style=flat-square&logo=shield&logoColor=white)](#6--where-client-data-is-stored-local-laptop-vault)

</div>

---

## 🌐 Live Deployment Links (Try Immediately)

| Service | Live URL | Purpose |
|---|---|---|
| 🟢 **CA Bharat AI Web App (Frontend)** | **[https://ca-bharat-ai.onrender.com](https://ca-bharat-ai.onrender.com)** | Interactive CA dashboard, document upload, reconciliation & ITR studio |
| 🔵 **Backend REST API** | **[https://ca-bharat-backend.onrender.com](https://ca-bharat-backend.onrender.com)** | FastAPI tax calculation, extraction & statutory schema engine |
| 📘 **Interactive Swagger API Docs** | **[https://ca-bharat-backend.onrender.com/docs](https://ca-bharat-backend.onrender.com/docs)** | Explore & test every backend endpoint directly in the browser |
| 💓 **API Health Check** | **[https://ca-bharat-backend.onrender.com/health](https://ca-bharat-backend.onrender.com/health)** | Live server status verification |

### 🔑 Instant Demo Login Accounts (For Live Preview)

| Role | Email | Password | What You Can Do |
|---|---|---|---|
| 👨‍⚖️ **CA Partner** | `ca.partner@cabharat.demo` | `DemoPartner!2026` | Full access: upload docs, reconcile, override tax, **Partner Approve**, archive/delete clients |
| 👩‍💼 **CA Staff / Article** | `ca.staff@cabharat.demo` | `DemoStaff!2026` | Upload documents, run extractions & tax prep, submit cases for Partner review |

> [!TIP]
> **First time visiting the Render link?** Since it runs on Render's free tier, the backend may sleep after inactivity — allow **30–50 seconds** on the first request for the server to wake up.

> [!IMPORTANT]
> **Synthetic Demo vs. Real Client Data Privacy:**  
> - Use **[https://ca-bharat-ai.onrender.com](https://ca-bharat-ai.onrender.com)** only for **testing, walkthroughs, and synthetic demo packs** (Render free-tier storage resets on redeploy).  
> - For **real practicing CA client files** (PANs, Form 16, bank statements, AIS), install using [`installer/Setup_CA_Bharat_AI.ps1`](installer/Setup_CA_Bharat_AI.ps1) so SQLite, OCR, and encrypted client folders stay **100% offline on your own Windows laptop** — with zero cloud storage, zero Supabase, and zero external document AI APIs.

---

## 1. 💡 What Is CA Bharat AI?

Preparing an Indian Income Tax Return manually means opening 6–10 PDFs and spreadsheets (`Form 16`, `Form 26AS`, `AIS`, `TIS`, `Bank Statements`, `GST Returns`, `Broker Capital Gains`), typing figures into Excel, catching TDS mismatches, comparing Old vs. New Tax Regime, and cross-checking CBDT validation rules.

**CA Bharat AI automates the tedious preparation while keeping the Chartered Accountant in final control:**

- 🔍 **Reads Real Tax Documents Automatically:** Extracts numbers from native PDFs, scanned/rotated PDFs (offline Windows OCR), Excel, CSV, and JSON files — attaching **exact page numbers & raw text proof (`SourceCitation`)** to every figure.
- 🛡️ **Zero Guessing / Strict Null Rule:** If a number is missing or unreadable in a document, CA Bharat AI keeps it `null` (blank) and alerts the CA — **never inventing or defaulting missing tax data to `0`**.
- 🔁 **Cross-Format Duplicate & Mismatch Shield:** Catches duplicate uploads across `PDF`, `Excel`, and `CSV`, wrong-PAN documents, wrong Assessment Year uploads, and `Form 16 vs. 26AS vs. AIS` TDS/income mismatches before return generation.
- ⚖️ **Deterministic Indian Tax Engine:** Computes Old vs. New Regime (`Sec 115BAC`), Assessment Year-specific rules (`AY 2024-25` to `AY 2026-27`), surcharge, marginal relief, rebates (`87A`), and `234A/B/C/F` interest/fees.
- 📊 **CA-Ready Outputs (Not Just JSON):** Generates human-readable **Prepared ITR PDFs**, **Multi-Sheet Excel Filing Worksheets (`.xlsx`)**, **Reconciliation & Validation Reports**, **CA Summary Markdown**, and **ITD JSON packages**.
- ✍️ **Mandatory Partner Sign-Off:** Every case goes through `PENDING_CA_REVIEW -> CA_APPROVED`. Missing fields or unresolved mismatches block finalization.

---

## 2. 🚀 How Anyone Can Use CA Bharat AI (6 Simple Steps)

Whether you are a Chartered Accountant, article assistant, or reviewer exploring the live demo at **[https://ca-bharat-ai.onrender.com](https://ca-bharat-ai.onrender.com)**, follow this simple workflow:

```text
  [1. Sign In] ──▶ [2. Add Client] ──▶ [3. Upload Docs] ──▶ [4. Reconcile] ──▶ [5. Compute Tax] ──▶ [6. Partner Approve & Download]
```

1. **Log In:** Open **[https://ca-bharat-ai.onrender.com](https://ca-bharat-ai.onrender.com)** and sign in with `ca.partner@cabharat.demo` / `DemoPartner!2026` (or register your own local CA firm when running on your laptop).
2. **Select or Onboard a Taxpayer (`Clients`):** View pre-loaded sample clients or click **Add Client** (`Name`, `PAN`, `Individual / HUF / Firm / Company / Trust`, `Assessment Year 2026-27`).
3. **Upload Tax Documents (`Document Intelligence`):** Drag and drop `Form 16 Part A/B`, `Form 16A`, `Form 26AS`, `AIS`/`TIS`, `Bank Statements`, `GST` files, or `Broker Capital Gains` reports. Inspect extracted numbers alongside their exact PDF page citations and watch automatic alerts for duplicates or wrong PAN/AY files.
4. **Verify & Reconcile Mismatches (`Tax Reconciliation & Workbench`):** Review side-by-side comparisons (`Form 16` vs. `Form 26AS` vs. `AIS` / `Turnover` vs. `GSTR-1`). Click **Accept Source** or enter a documented **CA Manual Override** with remarks.
5. **Compute & Compare Tax (`Tax Computation`):** Compare **New Regime (`115BAC`)** vs. **Old Regime** side by side with full head-wise breakdown (`Salary`, `House Property`, `Capital Gains`, `Business/Presumptive`, `Other Sources`, `Chapter VI-A Deductions`, `Cess`, `Interest 234A/B/C`).
6. **Generate Deliverables & Partner Sign-Off (`ITR Studio` & `Download Center`):** Click **Generate Preparation Package** to download clean `.pdf` summaries, `.xlsx` Excel workbooks, and `.json` files. A `CA_PARTNER` signs off (`CA_APPROVED`), and the JSON is cross-checked in the official **ITD Desktop Offline Utility** (`incometax.gov.in`) prior to manual e-Filing upload.

---

## 3. 📁 Repository Structure

```text
ca-bharat/
├── 📂 src/                               # React 19 + Vite 8 + Tailwind CSS v4 Frontend
│   ├── assets/                           # Branding & UI assets
│   ├── components/
│   │   ├── common/                       # Reusable inputs, status pills, modals & error boundaries
│   │   ├── layout/                       # Sidebar navigation, header bar & Light/Dark mode toggle
│   │   ├── modules/                      # Feature workspaces: Firm/Clients, Document Intelligence,
│   │   │                                 #   Reconciliation, ITR Studio, Client Portal & Downloads
│   │   └── workflow/                     # Multi-stage filing & Partner approval flows
│   ├── context/                          # Auth, firm & theme React state providers
│   ├── i18n/                             # English / Hindi UI localization
│   ├── services/                         # Backend REST client (VITE_API_URL or 127.0.0.1 local)
│   └── App.jsx / main.jsx                # Routing & app bootstrap
│
├── 📂 backend/                           # FastAPI + Python 3.11+ + SQLite Backend
│   ├── app/
│   │   ├── api/                          # REST endpoints: auth, clients, documents, reconcile,
│   │   │                                 #   calculate, filing, workbench, storage & encrypted backup
│   │   ├── db/                           # SQLAlchemy ORM models, seed demo data & SQLite session
│   │   ├── engine/                       # TaxCalculator, ITRSelectionEngine (Rule 12),
│   │   │                                 #   entity_tax_engines (ITR-5/6/7), income_tax_act_2025 (TY 2026-27)
│   │   ├── models/                       # Strict Pydantic schemas for documents, citations & tax heads
│   │   ├── parsers/                      # Deterministic parsers (Form 16, 26AS, AIS/TIS, Bank,
│   │   │                                 #   Challan 280, Broker CG, GST, VDA, 80G, 29B, 10B) + local_ocr.py
│   │   ├── registry/                     # Versioned Act registries (1961 Act vs 2025 Act),
│   │   │                                 #   OfficialSchemaRegistry, ITRScheduleRegistry & ITR_SUPPORT_MATRIX
│   │   ├── schemas/official_cbdt/        # Bundled official CBDT Draft-04 JSON schemas & Validation Rules PDFs
│   │   │   ├── ay_2024_25/               # Official ITR-1..ITR-4 schemas
│   │   │   ├── ay_2025_26/               # Official ITR-1..ITR-4 schemas
│   │   │   └── ay_2026_27/               # Official ITR-1..4 schemas + ITR-5/6/7 reference schemas & rules PDFs
│   │   ├── services/                     # Canonical case aggregator, Fernet vault, duplicate detector,
│   │   │                                 #   reconciler, finalization gate, PDF/Excel/JSON generators
│   │   ├── main.py                       # FastAPI app setup & middleware
│   │   └── config.py                     # Security & local-only runtime flags
│   ├── sample_data/                      # Synthetic sample taxpayer document packs
│   ├── tests/                            # 185 automated Pytest unit, API, security & E2E tests
│   └── requirements.txt                  # Python dependencies
│
├── 📂 installer/                         # One-Click Windows 10/11 Local Setup & Lifecycle Scripts
│   ├── Setup_CA_Bharat_AI.ps1            # Initializes private vault, keys, SQLite DB & checks local OCR
│   ├── Start_CA_Bharat_AI.bat            # Starts local backend (127.0.0.1:8000) & UI (127.0.0.1:5173)
│   ├── Backup_CA_Bharat_Data.bat         # Creates encrypted local backup archives with retention
│   ├── Restore_CA_Bharat_Data.bat        # Restores encrypted local backups & runs integrity check
│   └── Update_And_Migrate.bat            # Updates app code safely without touching client data or .env
│
├── 📂 demo_data/                         # Demo datasets & sample artifacts
├── 📂 investor_demo_evidence/            # Synthetic verification outputs & ITD utility comparison kit
│   ├── core_backend_final/               # Measured layout accuracy & multi-customer extraction comparison
│   ├── phase_09/                         # Statutory audit & duplicate regression matrices
│   ├── phase_09c_itr1_release_pack/      # Synthetic Government Employee ITR-1 full release pack
│   └── phase_12_itd_utility_kit/         # Synthetic 10-case comparison pack for official ITD utility
│
├── 📄 CA_BHARAT_AI_SUPPORTED_SCOPE.md    # Exact supported vs. blocked form & statutory scope
├── 📄 CA_INSTALLATION_GUIDE.md           # Full Windows setup, key escrow & backup/restore manual
├── 📄 CA_USER_GUIDE.md                   # Daily step-by-step operator workflow for CAs
├── 📄 FINAL_ACCEPTANCE_CHECKLIST.md      # Automated test matrix + practicing CA pilot sign-off checklist
├── 📄 FINAL_PRODUCTION_READINESS_REPORT.md # Release readiness summary & honest external limitations
├── 📄 render.yaml                        # Render Blueprint deploying frontend + backend demo services
└── 📄 start_local.ps1                    # Developer local PowerShell runner
```

---

## 4. 📊 Statutory Support Matrix (`AY 2024-25` to `AY 2026-27` & `TY 2026-27`)

| Form | Status | Included Statutory Coverage | Official JSON & Validation |
|---|---|---|---|
| **ITR-1 (Sahaj)** | 🟢 **Supported for Reviewed Prep** | Salary (`15–17`), `16(ia)` (`₹75k`/`₹50k`), `Sec 10`, 1 House Property, `57(iia)` Family Pension, `80C`, `80CCD(1B)/(2)` (`CGOV`/`SGOV`/`OTH`/`PE`), `80D` (Self/Parents + `₹5k` preventive + senior medical), `80DD`, `80E`, `80G`, `80GGA`, `80U`, `80TTA`/`80TTB`, `Sec 89(1)` + `87A` + `234A/B/C/F` | Bundled Draft-04 Schema & Validation Rules verified locally |
| **ITR-2** | 🟢 **Supported for Reviewed Prep** | Multi-HP (`Sec 71(3A)` `₹2L` loss cap), Capital Gains (`111A`/`112A` Jan 31, 2018 grandfathering/`112`), CYLA/BFLA/CFL losses, `ScheduleFA`/`FSI`/`AL`, **`ScheduleVDA` (`115BBH` 30%, zero loss set-off)**, **`Schedule115AD`** (FII/FPI), `80DD`/`80G`/`80GGA` | Bundled Draft-04 Schema & Validation Rules verified locally |
| **ITR-3** | 🟢 **Supported for Reviewed Prep** | `ManufacturingAccount`, `TradingAccount`, `PARTA_PL`, `PARTA_BS`, `ScheduleDPM`/`DEP` (`Sec 32` depreciation), `PARTA_OI` (`36`/`37`/`40`/`40A`/`43B`), `ScheduleBP`, `ScheduleGST`, `AuditInfo` (`3CA`/`3CB`-`3CD`), `ScheduleVDA`, `Schedule115AD`, `80DD`/`80G`/`80GGA` | Bundled Draft-04 Schema & Validation Rules verified locally |
| **ITR-4 (Sugam)** | 🟢 **Supported for Reviewed Prep** | `Sec 44AD` (`6%`/`8%`, `₹2Cr`/`₹3Cr`), `Sec 44ADA` (`50%`, `₹50L`/`₹75L`), `Sec 44AE` goods carriages, `Form 10-IEA` opt-out tracking, `80DD`, `80G`, `80U` | Bundled Draft-04 Schema & Validation Rules verified locally |
| **ITR-5** | 🟡 **Workpapers & Computation** | Partnership Firms / LLPs / AOPs: `Sec 40(b)` partner interest (`<=12%`) & AY-tiered remuneration, LLP `44AD`/`44ADA` block, AOP `40(ba)`/`167B`, `30%` flat + `12%` surcharge w/ MR, `Sec 115JC` AMT + `115JD` credit + PDF/Excel/JSON | AY 2026-27 Schema & Rules PDF stored for reference; **portal JSON export blocked** |
| **ITR-6** | 🟡 **Workpapers & Computation** | Companies (never uses individual slabs): `115BAA` (`25.168%`), `115BAB` (`17.16%`), Normal Domestic (`25%`/`30%`), Foreign (`35%`/`40%`), `MAT u/s 115JB` (`15%`), `115JAA` credit, `Form 29B` UDIN gate + PDF/Excel/JSON | AY 2026-27 Schema & Rules PDF stored for reference; **portal JSON export blocked** |
| **ITR-7** | 🟡 **Workpapers & Computation** | Trusts (`12AB`/`10(23C)`): `15%` accumulation & `85%` application, `11(1)(d)` corpus, `Form 9A`/`10`, `Sec 115BBC` anonymous donations (`30%`), `115BBI`, `Form 10B`/`10BB` UDIN audit gate + PDF/Excel/JSON | AY 2026-27 Schema & Rules PDF stored for reference; **portal JSON export blocked** |
| **Income-tax Act, 2025 (`TY 2026-27`)** | 🔒 **Estimator Only / Filing Blocked** | Isolated `IncomeTaxAct2025Engine` (`Sec 202` slabs, `Sec 19` `₹75k` std ded, `Sec 156` `₹12L`/`₹60k` rebate, `Sec 200` corp) completely separated from 1961 Act returns | Official TY 2026-27 CBDT schemas **not yet publicly released** (filing blocked) |

> [!WARNING]
> **Mandatory Compliance Notice:** CA Bharat AI **never** auto-submits returns directly to `incometax.gov.in`. All generated JSONs must be validated by the practicing CA inside the official **Income Tax Department (ITD) Desktop Offline Utility** prior to filing.

---

## 5. 💻 How to Install Locally (For Real CA Practice)

### Option A: Windows 10/11 One-Click CA Workstation Setup (Recommended for Real Clients)

1. Install **Python 3.11+** and **Node.js 20+** on your Windows 10/11 laptop.
2. Clone the repository into a permanent folder (e.g. `D:\CA_Bharat_AI`):
   ```powershell
   git clone https://github.com/omkhade75/ca-bharat.git D:\CA_Bharat_AI
   cd D:\CA_Bharat_AI
   ```
3. Run the first-time local setup script:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\installer\Setup_CA_Bharat_AI.ps1
   ```
   This creates `D:\CA_Bharat_Local_Data`, generates local encryption keys inside `backend\.env`, enforces `LOCAL_ONLY_MODE=true` & `DISABLE_EXTERNAL_AI=true`, initializes `ca_bharat.db`, and checks offline `Windows.Media.Ocr`. **Back up `DOCUMENT_ENCRYPTION_KEY` and `BACKUP_ENCRYPTION_KEY` safely offline.**
4. Launch the app daily by double-clicking:
   ```text
   installer\Start_CA_Bharat_AI.bat
   ```
   Opens your private CA workspace locally in your browser (`127.0.0.1`).
5. Use `installer\Backup_CA_Bharat_Data.bat` for encrypted local backups, `installer\Restore_CA_Bharat_Data.bat` to verify restoration, and `installer\Update_And_Migrate.bat` to pull new code safely without touching client files or `.env`.

### Option B: Developer Two-Terminal Mode

```powershell
# Terminal 1 — Frontend Dev Server
npm install
npm run dev

# Terminal 2 — FastAPI Backend Server
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:PYTHONPATH = "."
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

---

## 6. 🗄️ Where Client Data Is Stored (Local Laptop Vault)

When installed locally, client files **never** sit inside the Git code folder. Everything is stored cleanly by Firm, Customer, and Assessment Year inside `CA_BHARAT_DATA_ROOT` (default **`D:\CA_Bharat_Local_Data\`**):

```text
D:\CA_Bharat_Local_Data\
├── database\
│   └── ca_bharat.db                          # Local SQLite DB (clients, extracted facts, audit log)
├── backups\                                  # Fernet-encrypted .zip backups (with retention cleanup)
├── exports\                                  # Firm-wide export staging
├── logs\                                     # Local diagnostic logs (secrets & PANs masked)
└── firms\
    └── <firm_id>\                            # Firm isolation partition
        └── <client_id>_<Customer_Name>\      # Taxpayer folder (PAN/Aadhaar excluded from path)
            └── AY_2026_27\                   # Assessment Year partition
                ├── 01_original_documents\    # Uploaded PDFs, scans, XLSX, CSV (Fernet AES-encrypted)
                ├── 02_extracted_json\        # Parsed JSONs with page citations & strict nulls
                ├── 03_extracted_excel\       # Consolidated extraction Excel (.xlsx) workbooks
                ├── 04_validation\            # Pre-filing validation & mandatory checks
                ├── 05_reconciliation\        # Form 16 vs 26AS vs AIS vs GST variance reports
                ├── 06_tax_computation\       # Old vs New Regime tax calculation breakdown
                ├── 07_itr_preparation\       # Prepared ITR PDF, Excel Worksheet, JSON & CA Report
                └── 08_financial_insights\    # Annual financial insights PDF & advisory summary
```

> [!NOTE]
> **Safe Deletion:** Archiving a client soft-locks their records cleanly (`Archived` badge + **Restore Taxpayer** button). Permanent deletion is restricted strictly to an authorized `CA_PARTNER` with explicit confirmation warnings and an atomic filesystem cleanup journal so only that client's files are removed.

---

## 7. ⚙️ Technology Stack & Verified Test Baseline

| Layer | Technologies Used |
|---|---|
| **Frontend** | React `19.2.0`, React Router `6.30.1`, Vite `8.0.16`, Tailwind CSS `4.2.1`, Recharts `3.8.1`, Lucide React |
| **Backend** | FastAPI, Python `3.11+` (tested on `3.13.5`), Pydantic v2, SQLAlchemy ORM, PyMuPDF (`fitz`), `pdfplumber`, OpenPyXL, `cryptography` (`Fernet`) |
| **Local Vault & OCR** | SQLite (`ca_bharat.db`), Fernet AES-128-CBC + HMAC-SHA256 encrypted local files, offline `Windows.Media.Ocr` / `tesseract` |

### ✅ Verified Automated Baseline

- 🧪 **Backend Suite (`python -m pytest backend/tests -q` with `PYTHONPATH=backend`):** **`185 passed, 0 failed`**
- ⚛️ **Frontend Suite (`npm test -- --run`):** **`15` test files passed, `51` tests passed**
- 📦 **Production Build (`npm run build`):** **`609` modules built cleanly**

---

## 8. 📚 Release & Operator Documentation

- [`FINAL_PRODUCTION_READINESS_REPORT.md`](FINAL_PRODUCTION_READINESS_REPORT.md) — Complete release status, known blockers & honest disclosures
- [`CA_BHARAT_AI_SUPPORTED_SCOPE.md`](CA_BHARAT_AI_SUPPORTED_SCOPE.md) — Exact statutory coverage & blocked workflows
- [`CA_INSTALLATION_GUIDE.md`](CA_INSTALLATION_GUIDE.md) — Full Windows installation, key escrow, backup & restore guide
- [`CA_USER_GUIDE.md`](CA_USER_GUIDE.md) — Daily practicing CA guide & workflow
- [`FINAL_ACCEPTANCE_CHECKLIST.md`](FINAL_ACCEPTANCE_CHECKLIST.md) — Automated verification matrix + CA pilot sign-off checklist
