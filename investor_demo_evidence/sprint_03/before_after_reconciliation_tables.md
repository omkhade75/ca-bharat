# Before vs After Multi-Source Reconciliation Tables — Sprint 03

## 01_salary — Rahul Sharma
| Row ID | Discrepancy Category | Field | Source A | Source B | Diff (B-A) | After Adopted | Final Status | CA Note |
|---|---|---|---:|---:|---:|---:|---|---|
| `row-salary-gross` | Matched / Verified | Gross Salary u/s 17(1) + 17(2) | 960000.0 | 960000.0 | None | 960000.0 | RESOLVED |  |
| `row-tds-192` | Tax credit mismatch | Salary TDS Credit u/s 192 | 48000.0 | 46000.0 | -2000.0 | 48000.0 | RESOLVED | Verified corrected TRACES Form 26AS Rs 48,000. |

## 02_shopkeeper — Amit Patil
| Row ID | Discrepancy Category | Field | Source A | Source B | Diff (B-A) | After Adopted | Final Status | CA Note |
|---|---|---|---:|---:|---:|---:|---|---|
| `row-shop-interest` | Potential missing income | Interest income (Declared vs AIS / Bank Certificate) | 12000.0 | 18000.0 | 6000.0 | 18000.0 | RESOLVED | Confirmed savings interest certificate Rs 18,000. |
| `row-shop-bank-credits` | Non-income transaction | Bank credits vs sales | 4200000.0 | 4268000.0 | 68000.0 | 4200000.0 | RESOLVED | Excluded Rs 50,000 loan & Rs 18,000 interest from shop turnover. |
| `row-shop-municipal-tax` | Missing supporting evidence | Municipal tax evidence | None | None | None | 12000.0 | RESOLVED | Verified municipal tax receipt Rs 12,000. |

## 03_company — Apex Technologies Demo Pvt. Ltd.
| Row ID | Discrepancy Category | Field | Source A | Source B | Diff (B-A) | After Adopted | Final Status | CA Note |
|---|---|---|---:|---:|---:|---:|---|---|
| `row-company-revenue` | Unrecorded business invoice | Revenue reconciliation | 8500000.0 | 8650000.0 | 150000.0 | 8650000.0 | RESOLVED | Booked unposted invoice INV-150 (1,50,000) to Revenue & Receivables. |

## 04_student — Rohan Deshmukh
| Row ID | Discrepancy Category | Field | Source A | Source B | Diff (B-A) | After Adopted | Final Status | CA Note |
|---|---|---|---:|---:|---:|---:|---|---|
| `row-shop-interest` | Matched / Verified | Interest income (Declared vs AIS / Bank Certificate) | 8000.0 | 8000.0 | 0.0 | 8000.0 | RESOLVED |  |
| `row-student-receipts` | Potential missing income | Professional receipts | 300000.0 | 320000.0 | 20000.0 | 320000.0 | RESOLVED | Confirmed Rs 3,20,000 freelance receipts per invoice register. |
| `row-student-bank-credits` | Non-income transaction | Bank credits vs invoices | 320000.0 | 348000.0 | 28000.0 | 320000.0 | RESOLVED | Excluded Rs 20,000 family maintenance transfer + Rs 8,000 interest. |
