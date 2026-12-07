# CA Bharat AI | V3 synthetic financial document database
FY 2025-26 / AY 2026-27. All people, counterparties, identifiers and transactions are fictitious. Every PDF page is marked DEMO ONLY and NOT VALID FOR FILING OR PAYMENT. No issued certificates, valid PAN/GSTIN/CIN, registration numbers, signatures, official seals, QR codes or government acknowledgement are included. Use test-mode identity creation only. Do not attempt to file or present these specimens as authentic records.

## How to test
1. Create one case from the corresponding profile.json (identity/profile only). Unknown legal identifiers are null; use your isolated demo mechanism. Do not modify validation in production.
2. Upload the case's upload_first PDFs as original evidence. The initial bank statement covers the entire modeled FY, including credits for which explanations are not yet supplied. Do not upload the QA database, expected JSON or alternative CSVs alongside original documents.
3. Run extraction, review and reconciliation. Upload follow_up documents only when reviewing the flagged issue. A corrected statement replaces the prior version; do not count both. The Form 16A, 26AS, AIS/TIS, invoice, and bank records are overlapping evidence, not separate income.
4. Use alternative_inputs only in an isolated CSV parser test; registers repeat source PDFs and must not double-count income.
5. Compare output against qa_expected AFTER extraction, never seed application data. The SQLite reference database is a standalone test oracle, not your application's database or an official ITR JSON. Do not import into runtime. Unknown fields must remain null. Filing-ready return values and statutory corporate tax are deliberately not computed.

## Cases
01 Salary: new scenario salary 1,500,000 (changed from V2), payroll TDS 97,500 vs initial 26AS 95,500. Corrected 26AS restores 2,000. Savings interest 12,000 is separate.
02 Shop: actual-profit hardware sales 4,200,000 excluding GST; purchases 2,500,000; wages 600,000; book profit 1,100,000; separately 180,000 rent, 12,000 municipal tax, 18,000 interest versus 12,000 declared, and loan principal 50,000. Monthly stock-lot B2B invoices assume all stock sold. GST amounts not business income.
03 Company: books 8,500,000 vs outward supplies 8,650,000; missing 150,000 invoice with GST and TDS; expenses 7,100,000; corrected pre-tax profit 1,550,000. Unpaid invoice receivable is net of credited TDS. Balance sheet is a pre-tax working, not statutory accounts. ITR-6 preview only.
04 Freelancer: gross fees 320,000 vs declaration 300,000. Four separate quarterly Form 16A specimens, 32,000 TDS, bank fee receipts 288,000, 48,000 expenses, 8,000 interest, 20,000 parent gift pending CA review. This case has changed from V2 to include actual TDS.
05 Farmer: 600,000 gross crop receipts vs declared 500,000; 6,000 charges and 210,000 cultivation costs; 384,000 net agricultural income; 36,000 savings interest; 80,000 crop loan. ITR-2 candidate only if filing required. No statutory tax computation.

## Limitations
Formats are source-informed realistic training specimens, not copies of government-issued forms. Full statutory fields, exact portal layouts, actual registration, full payroll compliance, applicable GST compliance/e-invoicing, full audit statements, and legal validity are not certified. GST rates/ITC and payment timings are scenario assumptions for controlled extraction tests. Actual application extraction accuracy has not been tested here. Do not treat a successful fixture check as CA approval. No personal data or real customer records. Financial source and bank arithmetic are checked; intended initial discrepancies are not errors.
