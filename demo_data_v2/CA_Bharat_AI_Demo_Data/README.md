# CA Bharat AI realistic document QA pack v2
All documents are fictional, unissued and not valid for filing. The 22 baseline PDFs replace the earlier simple-table specimens with form-style, certificate, invoice, bank and financial-statement layouts. They are NOT exact official TRACES, AIS or government downloads; no live identities or authentication are included. The legacy CSV/XLSX and profiles/QA expected data are retained.

## How to use
Create a new isolated demo case (or reset only that demo case). Upload files in that case's upload_first folder. CSV and XLSX versions are equivalent: choose one or test deduplication explicitly. Then resolve issues using follow_up. Never upload qa_expected, profile.json, manifest.json or source_file_hashes.json as evidence. Use profile.json only for onboarding.

## Optional parser tests
01_salary/optional_parser_tests/form16_part_b_scan.pdf is an image-only replacement for the text Part B; do not upload both as new income. 04_student/optional_parser_tests/form16a_non_salary_tds.pdf is a standalone alternative TDS parsing fixture (gross 80000, TDS 8000, net 72000). Do NOT mix it with the original student baseline; that case has gross bank receipts without withholding. The matching form26as_non_salary_tds.pdf in the optional folder is for the same alternate parser test. Use both in an isolated case to confirm one tax credit of 8000, not 16000. The alternative case is not a full replacement financial dataset.

## Scope
Form 16 is for relevant salary withholding; Form 16A for relevant non-salary withholding, not every customer. No invented zero TDS certificates for business/company cases. For official layouts and filing schemas use the Income Tax Department resources: https://www.incometax.gov.in/iec/foportal/downloads/income-tax-returns and https://www.incometax.gov.in/iec/foportal/ais-faq . The pack does not establish statutory tax accuracy.

## Known deliberate gaps
Missing statutory details are intentionally null / require CA input; corporate case remains preview only until full support is verified. No real taxpayer data. Form16 salary Part B contains employer computation fields for extraction, not a complete statutory certificate.
