# CA BHARAT AI — PRACTICING CA USER GUIDE (SUPERVISED PILOT)

## 1. First Login & Security Hygiene
1. Open `http://127.0.0.1:5173` via `installer\Start_CA_Bharat_AI.bat`.
2. Register your **CA Partner** firm account (`Role: CA_PARTNER`).
3. Store all real client folders under your configured local `D:\CA_Bharat_Local_Data\firms\` directory — never upload real client documents to external cloud folders or AI portals.

---

## 2. Standard Filing Workflow (`ITR-1` to `ITR-4`)
1. **Onboard Taxpayer (`Clients`):** Enter Name, PAN, Legal Type (`INDIVIDUAL`, `HUF`, `PARTNERSHIP_FIRM`, `COMPANY`, `TRUST`), Assessment Year (`2026-27`), Address, Mobile, Email, and Bank details.
2. **Upload Documents (`Document Intelligence`):**
   - Supported: `Form 16 Part A/B`, `Form 16A`, `Form 26AS`, `AIS`/`TIS` (PDF & JSON), `Challan 280`, `Bank Statements`, `Salary Slips`, `GST Invoices/GSTR-1/3B/2B`, `Broker Capital Gains CSV/XLSX/PDF`, `VDA Crypto Statements`, `80G/80GGA Receipts`, `Partnership Deeds`, `Form 29B`, `Form 10B/10BB`.
   - **Review Alerts:** Never ignore `DUPLICATE_DETECTED`, `Cross-customer PAN mismatch`, or `Assessment Year mismatch` warnings. Duplicates never double-count revenue/TDS; revised Form 26AS/16 automatically supersedes old approvals.
3. **Reconcile & Verify (`Tax Reconciliation & Workbench`):**
   - Inspect every side-by-side discrepancy (`Form 16` vs `Form 26AS` vs `AIS`, `Turnover` vs `GSTR-1`) and click **Accept Source** or **Manual Override** with CA notes.
   - Verify source document page citations (`raw_text` & `page_number`). Unknown/missing values stay blank (`null`), never zero.
4. **Compute & Compare Tax (`Tax Computation`):**
   - Compare **New Regime (`115BAC`)** vs **Old Regime**; check **Sec 80CCD(2)** employer category (`CGOV`/`SGOV`/`OTH`/`PE`), **Sec 80D** Self vs Parents limits, **Sec 80G(5D)** `> ₹2,000` cash blocks, **Sec 115BBH VDA**, **Sec 89(1)** Form 10E warning, and unresolved **234A/B/C/F** note if filing date isn't entered yet.
5. **Prepare Deliverables (`ITR Preparation` & `Download Center`):**
   - Generates `ITR_<N>_Prepared.pdf`, `ITR_<N>_Filing_Worksheet.xlsx`, `ITR_<N>_Preparation.json`, `ITR_<N>_Validation_Report.json`, and `ITR_<N>_CA_Preparation_Report.md`.
   - Only `CA_PARTNER` can mark **CA Partner Approve**.
6. **External Utility / Portal Verification:**
   - Validate exported JSON inside the official ITD Desktop Offline Utility (`incometax.gov.in`) before submitting on the e-Filing portal. Record the 15-digit Portal Acknowledgement No. inside CA Bharat AI after manual filing.

---

## 3. Entity Returns (`ITR-5`, `ITR-6`, `ITR-7`) & Customer Lifecycle
- **ITR-5 / ITR-6 / ITR-7:** CA Bharat AI computes statutory liabilities (`Sec 40(b)`, `115JC`, `115BAA`/`115BAB`/`115JB MAT`, `12AB`/`15%`/`85%`/`115BBC`) and outputs `.pdf`, `.xlsx`, `.json`, and `.md` preparation workpapers, while explicitly keeping unattended portal JSON export blocked pending full CBDT node mapping.
- **Archive vs Permanent Purge:** Use **Archive Customer** first to retain statutory files safely under soft-lock. **Permanent Delete** is restricted strictly to authorized `CA_PARTNER` with explicit confirmation and retention/backup warning.
