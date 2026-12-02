# CA Bharat AI | Investor demo fixtures

All records are fictional, explicitly labelled synthetic, and use invalid taxpayer identity placeholders. Never upload them to the government portal. FY 2025-26 / AY 2026-27 is the chosen demo period. These simplified PDFs resemble financial source records but are not official certificates.

## How to use
1. Create each profile from `profile.json` using your demo onboarding workflow; keep it isolated from real taxpayers.
2. Upload the files in `upload_first/` to the matching case. CSV and XLSX equivalents represent the same source; upload one version only, or test duplicate detection intentionally.
3. Run actual extraction, validation and reconciliation. The expected values in `qa_expected/` are test oracles only; never seed extracted values or calculations from them.
4. Upload documents in `follow_up/` after reviewing the initial issues. Confirm evidence and corrections through the CA UI. Re-run validation, calculate and generate Excel and ITR mapping from the canonical snapshot.
5. Compare extracted amounts and book arithmetic to QA expectations. These are NOT certified statutory tax computations. Tax rules, eligibility, required fields and official schedule names must be checked against the applicable official AY artifacts. Missing mandatory identity/filing data must stay missing, never be fabricated.

## Case coverage
- 01 salary: TDS credit mismatch; overlapping source deduplication.
- 02 shopkeeper: actual business profit, rent, interest, loan classification and missing municipal tax evidence.
- 03 company: P&L, balance sheet, GST/invoice reconciliation; ITR-6 preparation preview only.
- 04 student freelancer: consulting receipts, bank interest, family support classification and conditional presumptive treatment.

Official form/schema reference: https://www.incometax.gov.in/iec/foportal/downloads/income-tax-returns (select AY 2026-27).
