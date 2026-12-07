# Controlled Real Chartered Accountant Pilot Protocol (Phase 08 Section 16)

> **Important Status Notice:** Synthetic benchmark verification (Phases 01–08) does NOT substitute for independent review by a practicing Chartered Accountant using real anonymized taxpayer documents and live comparison against the Income Tax Department offline utility.

## 1. Eligible Pilot Scope (Restricted Supported Scope Only)
During initial controlled pilot testing, enroll **only**:
- **Salaried Resident Individuals (`ITR-1 Sahaj`, <= ₹50L)** with Form 16 (Part A/B), Form 26AS, AIS/TIS, Bank Interest Certificates, and Bank Statements.
- Out-of-scope cases (`ITR-2` capital gains, `ITR-3` full schedules, `ITR-5`, `ITR-6`, `ITR-7`, Tax Audit u/s 44AB, foreign assets Schedule FA) **must not** be finalized via automated filing JSON export until dedicated modules are certified.

## 2. Independent Double-Blind Comparison Checklist
For each pilot taxpayer case prepared independently by the practicing CA:
1. Extract & review taxpayer documents inside CA Bharat AI locally (anonymize/consent recorded under DPDP consent log).
2. Independently prepare the same AY 2026-27 return in the CA's existing practice workflow / ITD offline utility.
3. Record exact variances across all 8 checkpoints:
   - [ ] Extracted Salary u/s 17(1), Exemptions u/s 10, Deductions u/s 16
   - [ ] Income Head Classification (Salary vs HP vs Other Sources vs Exempt Agri)
   - [ ] TDS / TCS / Advance Tax Credits (Form 26AS match)
   - [ ] Allowable Deductions (New Regime 115BAC vs Old Regime Chapter VI-A)
   - [ ] Gross Tax, Rebate 87A, Surcharge & Marginal Relief, Cess, Sec 288B Rounding
   - [ ] ITR Form Selection Accuracy (Rule 12)
   - [ ] Mapped Official ITR-1 JSON Schema Node Values & Mandatory Validations
   - [ ] Final Net Payable / Refund vs Official Utility Output

## 3. Acceptance & Expansion Gate
- **Pass Criterion:** Zero unresolved rupee variance (`₹0` / `<= ₹10` rounding explainable by Sec 288B) and 100% human CA sign-off across >= 5 consecutive pilot ITR-1 cases.
- **No Unreviewed Auto-Filing:** Human CA review & manual portal acknowledgement upload remain mandatory.
