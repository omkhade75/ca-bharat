# Single client: government salaried employee

Vikram Kulkarni | Senior Engineer | Gross salary Rs. 20,00,000 | FY 2025-26, AY 2026-27.

**Every PDF is a synthetic test specimen, not an issued document or exact official PDF copy.** Form 16 Part A/B and Form 16A follow the notified section and field organization. Form 26AS, AIS and TIS are source-informed reconstructions, not verified pixel-identical portal layouts. Pay slips, bank statements, GPF and FD records are fictional institution-specific examples. Original blank PDF downloads failed; official reference links are in reference/. No logos, seals, QR codes, authentic signatures or valid government references are provided.

## Upload instructions
1. Create one isolated synthetic client using onboarding/Client_Intake_and_Document_Checklist.pdf. Use a test identity and AY 2026-27. Do not attempt real PAN verification or filing.
2. Upload PDF files in upload_first/ (including salary_slips/). For Form 16 Part A and Part B select corresponding salary document categories. If your app only has combined Form 16 category, classify the two as related parts, not separate salary sources.
3. Extract PDFs and save independently to Excel and JSON. Compare results to qa_expected only after extraction. The initial Form 26AS shows March salary TDS credit Rs. 2,000 lower than payroll; bank Form 16A TDS is Rs. 6,000.
4. Upload follow_up/04_Form_26AS_Corrected.pdf and Payroll_TDS_Correction_Note.pdf only after detecting the discrepancy. Corrected Form 26AS supersedes initial statement; never sum both.
5. Reconcile and review. Map to ITR-1 candidate only after confirming eligibility. Use null for unavailable fields, not numeric zero. Never upload QA CSV/JSON or use them as runtime extraction inputs.

## Critical extraction details
- Salary is Rs. 20 lakh gross, not net bank credits. Form 16, AIS, TIS and monthly slips all describe the same salary.
- Government book adjustment uses Form 24G/BIN rather than bank challans; fictitious references clearly labeled TEST.
- Employer did not include bank interest in payroll computation. Annual return includes gross FD interest Rs. 60,000 and savings interest Rs. 4,000. Form 16A is for interest only. No Form 16B because no property purchase is assumed.
- Initial 26AS deposited salary credit Rs. 1,90,400 vs Rs. 1,92,400 deducted. Corrected statement supplies full credit.
- FD principal transfer Rs. 8 lakh comes from pre-existing savings; not income. Rent and personal spending are not claimed as deductions.
- Employee joined before the assumed pension transition and is modeled on legacy GPF, with no employer NPS contribution. Pay components and GPF assumptions are fictional, not a verified pay matrix or pension entitlement.
- All computations assume new tax regime, no relief, no special-rate income and resident individual; ITR-1 eligibility subject to CA. Gross GPF contribution Rs. 1,44,000 is not an 80C deduction under new regime. Professional tax deducted in payroll is not deductible under new regime. Expected tax Rs. 2,05,710 rounded and remaining Rs. 7,310 after corrected TDS; no additional tax-payment challan is fabricated.
- PAN/TAN/bank identifiers are test placeholders and may intentionally fail official validation. Aadhaar/contact/actual account validation are absent, so official filing must be blocked.
