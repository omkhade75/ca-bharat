# CA Bharat AI — Investor Demonstration Walkthrough Guide (Sprint 03)

This guide walks an investor or practicing Chartered Accountant through the unified 10-stage CA Bharat AI workflow using live, unparsed synthetic source documents.

---

## Pre-Demo Verification Checklist
1. Ensure backend (`uvicorn app.main:app --port 8000`) and frontend (`npm run dev -- --port 5173`) are running locally.
2. Open `http://localhost:5173` and sign in as a CA Partner (or register an isolated demo practice firm).
3. **Zero Fabricated Metrics:** Before uploading files into a scenario, financial KPIs and ITR fields remain empty (`0` or `MISSING` / `MANUAL_INPUT_REQUIRED`) rather than pre-filled.

---

## Act 1 — Practice Operations Overview (2 Minutes)
1. Start on **Mission Control (`/dashboard`)**.
2. Point out the **7 live practice KPIs** powered by `GET /api/firm/operations/queue`: Total Customers, Active Tax Cases, Docs Awaiting Extraction, Missing Docs Cases, Recon Discrepancies, Awaiting CA Review, and Prepared Workpapers.
3. Show the **10-Stage Navigation Strip**, case distribution bar chart, and live audit stream.
4. Click **`Add New Customer`** to briefly show conditional onboarding (AY selector, declared Income Sources checkboxes, Business/Student profile fields, DPDP Consent) and **Initial Empty Financials** guarantee, then return or click **`Investor Demo`**.

---

## Act 2 — End-to-End Customer Story (`02_shopkeeper` Recommended Flagship) (5 Minutes)
Click **Firm & Clients (`Stage 1`) -> Scenario Cards** (or open the optional **`Guided Demo`** drawer in the top Customer Workspace Bar):

1. **Clean Reset (`Stage 1`):** Click **`Reset Case`** on `02_shopkeeper` (`Amit Patil • DEMO-02`). Show that only `DEMO-02` resets to empty state while all other customers (`DEMO-01`, `DEMO-03`, `DEMO-04`, and real clients) stay untouched.
2. **Dynamic Checklist & Multi-File Batch Upload (`Stage 2`):** Navigate via **`Continue: Docs`**. Upload the initial files from `demo_data/CA_Bharat_AI_Demo_Data/02_shopkeeper/upload_first/` (including duplicate `.csv` + `.xlsx` ledgers to demonstrate automatic deduplication).
3. **Deterministic Extraction & Source Evidence (`Stage 3` & `Stage 4`):** Click **Extracted Review** and **Validation (`Stage 4`)**. Show:
   - SHA-256 document checksums, page numbers, spreadsheet row anchors, and non-duplicate ledger line items (**₹42,00,000** sales, **₹31,00,000** expenses, **₹1,80,000** rent).
   - **No Salary Noise:** Irrelevant Salary head stays cleanly `NOT_APPLICABLE`.
4. **Cross-Source Reconciliation (`Stage 5`):** Click **`Continue: Reconcile`**. Point out the 3 real issues detected automatically:
   - **Interest income (`₹12,000` vs `₹18,000`):** AIS / Bank Interest Certificate shows `+₹6,000` undeclared interest.
   - **Bank credits vs Sales (`₹42,00,000` vs `₹42,68,000`):** `+₹68,000` excess bank credits flagged as **`Non-income transaction`** (`₹50,000` loan + `₹18,000` interest), preventing inflated turnover.
   - **Municipal Tax Evidence:** Explicitly flagged `MISSING` (`None`) instead of silently assuming `₹0`.
5. **Follow-Up Proof & CA Resolution (`Stage 5 -> Stage 6`):** Upload `municipal_tax_receipt.pdf` (`₹12,000`), `interest_certificate.pdf`, and `loan_confirmation.pdf`; re-run reconciliation; resolve all 3 rows with CA audit notes. Click **`Continue: Compute`** to verify tax drops from **₹45,760** to **₹37,024** after verifying `₹12,000` municipal tax -> **₹1,17,600** net House Property income.
6. **Three-Panel ITR Preparation Studio & Complete Form Mode (`Stage 7` & `Stage 9`):** Open **`Continue: ITR Studio`**. Demonstrate:
   - Clicking any field in the Official ITR Panel highlights its center row and opens the exact PDF page/spreadsheet row on the left with Zoom (`-` / `100%` / `+`).
   - Toggle **Complete Form Mode** to show Copy buttons (raw unformatted integers like `4200000`), `Next Incomplete Field`, and direct manual Income Tax Portal handoff link.
   - Download **Concise Filing Worksheet PDF** (3 pages, `Portal:` raw copy values) and the **27-Sheet Excel Workpaper** (Tab 2 = `Filing Worksheet`, live `=` formulas).
7. **Engine 2 Insights (`Stage 10`):** Click **`Insights`**. Show Book Profit (**₹11,00,000**) explicitly separated from total taxable heads, non-revenue exclusions (`₹50,000` loan), and `Draft Insights (Pre-Approval)` governance status.

---

## Act 3 — Differentiated Scenarios Highlight (3 Minutes)
Quickly switch customers using the header Customer Switcher dropdown to prove strict cross-customer isolation and profile tailoring:
- **`01_salary` (`ITR-1`):** Form 16 vs corrected TRACES Form 26AS (`₹48,000` TDS verified), **₹0** tax u/s 87A, House Property cleanly marked `NOT_APPLICABLE`.
- **`03_company` (`ITR-6` Preview):** GST vs Books `INV-150` (`+₹1,50,000` reconciled -> **₹86,50,000** revenue, **₹15,50,000** PBT, **₹61,50,000** Assets), while Sec 32 Tax Depreciation and MAT 115JB / Sec 115BAA tax calculation are transparently blocked as `UNSUPPORTED` for manual CA entry.
- **`04_student` (`ITR-3`):** Bank CSV/XLSX deduplicated, `₹20,000` family maintenance gift isolated from `₹3,20,000` freelance receipts, `Book Profit: N/A`, and Salary/HP fields cleanly hidden as `NOT_APPLICABLE`.

---

## Honest Scope & Boundary Statement for Investor Q&A
- **What runs live today:** Deterministic Python extraction (`PDF`/`CSV`/`XLSX`), ledger deduplication, validation findings, 3-way reconciliation, statutory AY 2026-27 computation (`ITR-1..4`), canonical snapshots & partner sign-off, 27-sheet Excel workpapers, 13-section CA Prep PDFs, Concise Filing Worksheet PDFs, and manual portal handoff.
- **What is intentionally gated/manual:** Corporate `ITR-6` final statutory tax calculation (`Sec 32`/`115JB`/`115BAA`), `ITR-5/6/7` official JSON exports, and live Income Tax Portal Type-2 ERI auto-submission.
