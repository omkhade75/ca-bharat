"""
Generates a realistic, mathematically reconciled 1-customer CA Bharat AI test pack (AY 2026-27)
modeled closely on real Indian portal & bank schemas using strictly fictitious taxpayer data.
"""

from __future__ import annotations

import json
from pathlib import Path
import fitz

OUT_DIR = Path(__file__).resolve().parent.parent.parent / "sample_data" / "realistic_ca_client_ay2026_27"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _save_text_pdf(filename: str, pages_lines: list[list[str]]) -> Path:
    doc = fitz.open()
    for lines in pages_lines:
        page = doc.new_page()
        y = 48
        for ln in lines:
            page.insert_text((38, y), ln, fontsize=9.0, fontname="cour")
            y += 14
            if y > 770:
                page = doc.new_page()
                y = 48
    out_path = OUT_DIR / filename
    doc.save(str(out_path))
    doc.close()
    return out_path


def main() -> None:
    # 1. Form 16 Part A & Part B (TRACES layout)
    _save_text_pdf(
        "01_Form16_PartAB_TRACES_AY2026_27.pdf",
        [
            [
                "FORM NO. 16",
                "[See rule 31(1)(a)]",
                "PART A - Certificate under section 203 of the Income-tax Act, 1961",
                "Certificate No. : TRACES26/F16/884210        Last Updated On : 15-May-2026",
                "Name and Address of the Employer : Sahyadri Engineering & Automation Pvt Ltd, Pune",
                "Name and Address of the Employee : Prakash Narayan Kulkarni, Kothrud, Pune 411038",
                "PAN of the Deductor : AABCS9123P            TAN of the Deductor : MUMS28491D",
                "PAN of the Employee : ABCPK7842L            Assessment Year : 2026-27",
                "Period with the Employer : From 01-Apr-2025 To 31-Mar-2026",
                "",
                "Summary of amount paid/credited and tax deducted at source thereon in respect of the employee",
                "Quarter | Receipt Numbers | Amount Paid/Credited | Tax Deducted | Tax Deposited / Remitted",
                "Q1      | FXA81021        | 4,23,750.00          | 35,500.00    | 35,500.00",
                "Q2      | FXB81044        | 4,23,750.00          | 35,500.00    | 35,500.00",
                "Q3      | FXC81089        | 4,23,750.00          | 35,500.00    | 35,500.00",
                "Q4      | FXD81112        | 4,23,750.00          | 35,500.00    | 35,500.00",
                "Total (Rs.)               | 16,95,000.00         | 1,42,000.00  | 1,42,000.00",
            ],
            [
                "FORM NO. 16 - PART B (Annexure)",
                "Employer : Sahyadri Engineering & Automation Pvt Ltd (TAN: MUMS28491D)",
                "Employee : Prakash Narayan Kulkarni (PAN: ABCPK7842L)    AY : 2026-27",
                "Details of Salary Paid and any other income and tax deducted",
                "1. Gross Salary",
                "   (a) Salary as per provisions contained in section 17(1) : Rs. 16,50,000.00",
                "   (b) Value of perquisites under section 17(2)            : Rs. 45,000.00",
                "   (c) Profits in lieu of salary under section 17(3)       : Rs. 0.00",
                "   (d) Total Gross Salary                                  : Rs. 16,95,000.00",
                "2. Less: Allowances exempt under section 10                : Rs. 0.00",
                "3. Net Salary (1(d) - 2)                                   : Rs. 16,95,000.00",
                "4. Deductions under section 16:",
                "   (a) Standard deduction under section 16(ia)             : Rs. 75,000.00",
                "   (b) Entertainment allowance under section 16(ii)        : Rs. 0.00",
                "   (c) Tax on employment under section 16(iii)             : Rs. 2,400.00",
                "5. Total amount of deductions under section 16             : Rs. 77,400.00",
                "6. Income chargeable under the head 'Salaries' (3 - 5)     : Rs. 16,17,600.00",
                "10. Deductions under Chapter VI-A:",
                "   (a) Deduction in respect of life insurance, PPF u/s 80C : Rs. 1,50,000.00",
                "   (g) Deduction in respect of health insurance u/s 80D    : Rs. 25,000.00",
                "11. Aggregate of deductible amount under Chapter VI-A      : Rs. 1,75,000.00",
                "12. Total taxable income                                   : Rs. 14,42,600.00",
            ],
        ],
    )

    # 2. Form 26AS (TRACES statement)
    _save_text_pdf(
        "02_Form26AS_TRACES_AY2026_27.pdf",
        [
            [
                "FORM 26AS - ANNUAL TAX STATEMENT UNDER SECTION 203AA OF THE INCOME-TAX ACT, 1961",
                "TRACES (TDS Reconciliation Analysis and Correction Enabling System)",
                "Permanent Account Number (PAN) : ABCPK7842L    Assessment Year : 2026-27    Financial Year : 2025-26",
                "Name of Assessee : Prakash Narayan Kulkarni",
                "",
                "PART A - Details of Tax Deducted at Source (Salary u/s 192)",
                "Sr | Name of Deductor                             | TAN        | Amount Paid/Credited | Tax Deducted | TDS Deposited | Status",
                "1  | Sahyadri Engineering & Automation Pvt Ltd    | MUMS28491D | 16,95,000.00         | 1,42,000.00  | 1,42,000.00   | F",
                "",
                "PART B - Details of Tax Deducted at Source (Non-Salary)",
                "Sr | Section | Name of Deductor | TAN        | Amount Paid/Credited | Tax Deducted | TDS Deposited | Status",
                "1  | 194A    | HDFC Bank Ltd    | MUMH19283B | 82,000.00            | 8,200.00     | 8,200.00      | F",
                "",
                "PART D - Details of Paid Refund / Advance Tax & Self-Assessment Tax Challans",
                "Sr | BSR Code | Date of Deposit | Challan Serial No | Minor Head | Amount",
                "1  | 0510002  | 15-Dec-2025     | 61842             | 100        | 12,000.00",
                "",
                "Total TDS Credit Claimed : Rs. 1,50,200.00    Total Advance Tax Paid : Rs. 12,000.00",
            ]
        ],
    )

    # 3. Portal AIS JSON (incometax.gov.in native format)
    ais_payload = {
        "taxpayerInfo": {
            "pan": "ABCPK7842L",
            "name": "Prakash Narayan Kulkarni",
            "assessmentYear": "2026-27",
            "financialYear": "2025-26",
        },
        "tdsTcsDetails": [
            {
                "infoCode": "TDS-192",
                "infoDescription": "Salary received under section 192",
                "informationSource": "Sahyadri Engineering & Automation Pvt Ltd",
                "tan": "MUMS28491D",
                "reportedValue": 1695000.0,
                "processedValue": 1695000.0,
                "tdsDeducted": 142000.0,
                "feedbackStatus": "No feedback",
            },
            {
                "infoCode": "TDS-194A",
                "infoDescription": "Interest other than interest on securities (Sec 194A)",
                "informationSource": "HDFC Bank Ltd",
                "tan": "MUMH19283B",
                "reportedValue": 82000.0,
                "processedValue": 82000.0,
                "tdsDeducted": 8200.0,
                "feedbackStatus": "No feedback",
            },
        ],
        "sftDetails": [
            {
                "infoCode": "INT-SAV",
                "infoDescription": "Interest from savings bank account (SFT-005)",
                "informationSource": "HDFC Bank Ltd - Kothrud Branch",
                "reportedValue": 21400.0,
                "processedValue": 21400.0,
                "tdsDeducted": 0.0,
                "feedbackStatus": "No feedback",
            },
            {
                "infoCode": "DIV-001",
                "infoDescription": "Dividend declared/distributed by companies",
                "informationSource": "CDSL / NSDL Listed Equities",
                "reportedValue": 18500.0,
                "processedValue": 18500.0,
                "tdsDeducted": 0.0,
                "feedbackStatus": "No feedback",
            },
        ],
    }
    (OUT_DIR / "03_Portal_AIS_AY2026_27.json").write_text(json.dumps(ais_payload, indent=2), encoding="utf-8")

    # 4. Borderless HDFC Bank Statement PDF (with Dr/Cr columns & exact running balances)
    bank_lines = [
        "HDFC BANK LIMITED - ACCOUNT STATEMENT (FY 2025-26)",
        "Account Holder : Prakash Narayan Kulkarni   Account No : 50100294810293   IFSC : HDFC0000240",
        "Branch : Kothrud Pune   Statement Period : 01-Apr-2025 to 31-Mar-2026",
        "Opening Balance : 1,50,000.00",
        "Date        Narration                                   Amount        Balance",
    ]
    bal = 150000.0
    months = [
        ("30 Apr 2025", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("10 May 2025", "UPI/HOUSEHOLD RENT & GROCERIES", 40000.0, "Dr"),
        ("31 May 2025", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("30 Jun 2025", "SB INT PD Q1 SAVINGS INTEREST", 5100.0, "Cr"),
        ("30 Jun 2025", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("15 Jul 2025", "MUTUAL FUND SIP / HOME EXPENSE", 40000.0, "Dr"),
        ("31 Jul 2025", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("31 Aug 2025", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("15 Sep 2025", "UPI/HOUSEHOLD RENT & UTILITIES", 80000.0, "Dr"),
        ("30 Sep 2025", "SB INT PD Q2 SAVINGS INTEREST", 5300.0, "Cr"),
        ("30 Sep 2025", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("15 Oct 2025", "ACH DIVIDEND CR EQUITY SHARES", 18500.0, "Cr"),
        ("31 Oct 2025", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("15 Nov 2025", "UPI/FAMILY EXPENSES & INSURANCE", 80000.0, "Dr"),
        ("30 Nov 2025", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("15 Dec 2025", "INCOMETAX EPAY CHALLAN 280 ADV TAX", 12000.0, "Dr"),
        ("31 Dec 2025", "SB INT PD Q3 SAVINGS INTEREST", 5400.0, "Cr"),
        ("31 Dec 2025", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("15 Jan 2026", "UPI/HOUSEHOLD RENT & MEDICAL", 80000.0, "Dr"),
        ("31 Jan 2026", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("28 Feb 2026", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
        ("15 Mar 2026", "UPI/PPF 80C CONTRIBUTION TRANSFER", 160000.0, "Dr"),
        ("31 Mar 2026", "SB INT PD Q4 SAVINGS INTEREST", 5600.0, "Cr"),
        ("31 Mar 2026", "NEFT SALARY CR SAHYADRI ENG", 114000.0, "Cr"),
    ]
    tot_cr = 0.0
    tot_dr = 0.0
    for dt, nar, amt, flag in months:
        if flag == "Cr":
            bal += amt
            tot_cr += amt
        else:
            bal -= amt
            tot_dr += amt
        bank_lines.append(f"{dt:<11} {nar:<43} {amt:>10,.2f} {flag}  {bal:>12,.2f} Cr")
    bank_lines.append(f"Total Credits : {tot_cr:,.2f}   Total Debits : {tot_dr:,.2f}   Closing Balance : {bal:,.2f}")
    _save_text_pdf("04_HDFC_Bank_Statement_FY2025_26.pdf", [bank_lines])

    # 5. Challan 280 / ITNS 280 Receipt
    _save_text_pdf(
        "05_Challan_ITNS280_AdvanceTax.pdf",
        [
            [
                "CHALLAN NO. ITNS 280 - INCOME TAX e-PAY TAX RECEIPT",
                "Taxpayer Name : Prakash Narayan Kulkarni",
                "PAN : ABCPK7842L",
                "Assessment Year : 2026-27",
                "Major Head : 0021 - Income Tax (Other than Companies)",
                "Minor Head : (100) Advance Tax",
                "BSR Code : 0510002",
                "Challan Serial No : 61842",
                "Date of Deposit : 15/12/2025",
                "Total Amount Paid : Rs. 12,000.00",
            ]
        ],
    )

    # 6. Bank Savings & FD Interest Certificate
    _save_text_pdf(
        "06_HDFC_Interest_Certificate_FY2025_26.pdf",
        [
            [
                "HDFC BANK LTD - CONSOLIDATED INTEREST & TDS CERTIFICATE (FY 2025-26)",
                "Account Holder : Prakash Narayan Kulkarni    PAN : ABCPK7842L",
                "Savings Account No : 50100294810293",
                "Savings Bank Interest Credited (FY 2025-26) : Rs. 21,400.00",
                "Fixed Deposit Gross Interest Accrued/Paid   : Rs. 82,000.00",
                "Tax Deducted at Source (TDS u/s 194A)       : Rs. 8,200.00",
            ]
        ],
    )

    manifest = {
        "customer": {
            "name": "Prakash Narayan Kulkarni",
            "pan": "ABCPK7842L",
            "dob_or_doi": "1984-06-15",
            "email": "prakash.kulkarni@example.in",
            "mobile": "9820411290",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "assessment_year": "2026-27",
            "expected_itr": "ITR-1",
        },
        "expected_financials": {
            "salary_17_1": 1650000.0,
            "perquisites_17_2": 45000.0,
            "gross_salary": 1695000.0,
            "savings_interest": 21400.0,
            "fd_interest": 82000.0,
            "dividend_income": 18500.0,
            "tds_salary_192": 142000.0,
            "tds_non_salary_194a": 8200.0,
            "advance_tax": 12000.0,
            "total_prepaid_tax": 162200.0,
            "bank_opening_balance": 150000.0,
            "bank_total_credits": round(tot_cr, 2),
            "bank_total_debits": round(tot_dr, 2),
            "bank_closing_balance": round(bal, 2),
        },
        "files": [
            {"filename": "01_Form16_PartAB_TRACES_AY2026_27.pdf", "category": "FORM_16"},
            {"filename": "02_Form26AS_TRACES_AY2026_27.pdf", "category": "FORM_26AS"},
            {"filename": "03_Portal_AIS_AY2026_27.json", "category": "AIS"},
            {"filename": "04_HDFC_Bank_Statement_FY2025_26.pdf", "category": "BANK_STATEMENT"},
            {"filename": "05_Challan_ITNS280_AdvanceTax.pdf", "category": "OTHER_PROOF"},
            {"filename": "06_HDFC_Interest_Certificate_FY2025_26.pdf", "category": "OTHER_PROOF"},
        ],
    }
    (OUT_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Generated realistic 6-document CA sample pack in: {OUT_DIR}")


if __name__ == "__main__":
    main()
