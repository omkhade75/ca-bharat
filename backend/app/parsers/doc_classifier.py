"""
Content-First Financial Document Classifier for CA Bharat AI (Phase 02)
Identifies statutory, banking, payroll, GPF, financial, GST, business, and supporting documents
primarily from internal document headings, structural tokens, and table headers — never relying
exclusively on filenames or customer names.
Supports explicit manual classification override when automatic classification is uncertain.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple


_GSTIN_RE = re.compile(r"\b(\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b")

# Phase 02 canonical document classes -> existing storage/checklist DocumentCategoryEnum mapping
CANONICAL_TYPE_TO_CATEGORY: Dict[str, str] = {
    "FORM_16_PART_A": "FORM_16",
    "FORM_16_PART_B": "FORM_16",
    "COMBINED_FORM_16": "FORM_16",
    "FORM_16A": "OTHER_PROOF",  # Non-salary TDS certificate; NEVER classified as salary TDS
    "FORM_16B": "PROPERTY_DOCUMENT",
    "FORM_16C": "PROPERTY_DOCUMENT",
    "FORM_16D": "OTHER_PROOF",
    "CHALLAN_280": "OTHER_PROOF",
    "FORM_26AS": "FORM_26AS",
    "AIS": "AIS",
    "TIS": "TIS",
    "BANK_STATEMENT": "BANK_STATEMENT",
    "BANK_INTEREST_CERTIFICATE": "OTHER_PROOF",
    "FIXED_DEPOSIT_ADVICE": "OTHER_PROOF",
    "SALARY_SLIP": "OTHER_PROOF",
    "GPF_STATEMENT": "INVESTMENT_PROOF",
    "FINANCIAL_STATEMENT": "BUSINESS_RECORD",
    "GST_INVOICE": "GST_RETURN",
    "GSTR_1_OUTWARD": "GST_RETURN",
    "GSTR_3B_SUMMARY": "GST_RETURN",
    "GSTR_2B_ITC": "GST_RETURN",
    "GST_SALES_INVOICE": "GST_RETURN",
    "GST_PURCHASE_BILL": "GST_RETURN",
    "GST_EXPENSE_BILL": "GST_RETURN",
    "BUSINESS_PROFESSIONAL_INVOICE": "BUSINESS_RECORD",
    "CAPITAL_GAINS_STATEMENT": "CAPITAL_GAINS_STATEMENT",
    "SUPPORTING_CERTIFICATE": "OTHER_PROOF",
    "AGRICULTURAL_LAND_RECORD": "PROPERTY_DOCUMENT",
    "AGRICULTURAL_SALE_RECEIPT": "BUSINESS_RECORD",
    "FARM_DECLARATION": "OTHER_PROOF",
    "FARM_EXPENSE_BILL": "BUSINESS_RECORD",
    "WAGE_VOUCHER": "BUSINESS_RECORD",
    "RENT_AGREEMENT": "PROPERTY_DOCUMENT",
    "RENT_RECEIPT": "PROPERTY_DOCUMENT",
    "MUNICIPAL_TAX_RECEIPT": "PROPERTY_DOCUMENT",
    "LOAN_CONFIRMATION": "OTHER_PROOF",
    "FAMILY_TRANSFER_CONFIRMATION": "OTHER_PROOF",
    "VENDOR_TDS_REMITTANCE": "OTHER_PROOF",
    "GST_PAYMENT_RECEIPT": "GST_RETURN",
    "OPENING_CAPITAL_RECORD": "BUSINESS_RECORD",
    "ENGAGEMENT_LETTER": "OTHER_PROOF",
}

ALL_SUPPORTED_DOC_TYPES: Tuple[str, ...] = (
    "FORM_16_PART_A",
    "FORM_16_PART_B",
    "COMBINED_FORM_16",
    "FORM_16A",
    "FORM_16B",
    "FORM_26AS",
    "AIS",
    "TIS",
    "BANK_STATEMENT",
    "BANK_INTEREST_CERTIFICATE",
    "FIXED_DEPOSIT_ADVICE",
    "SALARY_SLIP",
    "GPF_STATEMENT",
    "FINANCIAL_STATEMENT",
    "GST_INVOICE",
    "BUSINESS_PROFESSIONAL_INVOICE",
    "SUPPORTING_CERTIFICATE",
    "AGRICULTURAL_LAND_RECORD",
    "AGRICULTURAL_SALE_RECEIPT",
    "FARM_DECLARATION",
    "FARM_EXPENSE_BILL",
    "WAGE_VOUCHER",
    "RENT_AGREEMENT",
    "RENT_RECEIPT",
    "MUNICIPAL_TAX_RECEIPT",
    "LOAN_CONFIRMATION",
    "FAMILY_TRANSFER_CONFIRMATION",
    "VENDOR_TDS_REMITTANCE",
    "GST_PAYMENT_RECEIPT",
    "OPENING_CAPITAL_RECORD",
    "ENGAGEMENT_LETTER",
)


def _extract_structural_zones(full_text: str, headers: Optional[List[str]] = None) -> Tuple[str, str]:
    """
    Separates document title/heading zone (top non-watermark lines) from full body text so body
    notes referencing 'Form 26AS' or 'TRACES' never override the document's true title/structure.
    """
    lines = [ln.strip() for ln in (full_text or "").splitlines() if ln.strip()]
    clean_top: List[str] = []
    for ln in lines[:30]:
        low = ln.lower()
        if (
            low.startswith("synthetic test specimen")
            or low == "test specimen"
            or low.startswith("ca bharat ai |")
            or re.fullmatch(r"page\s+\d+", low)
        ):
            continue
        clean_top.append(ln)
        if len(clean_top) >= 12:
            break
    heading_zone = "\n".join(clean_top + list(headers or []))
    return heading_zone, (full_text or "") + "\n" + " ".join(headers or [])


def classify_document_content(
    full_text: str,
    *,
    headers: Optional[List[str]] = None,
    filename: str = "",
    requested_category: Optional[str] = None,
    manual_document_type: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Deterministically classifies an uploaded document using its actual content and structure.
    Filename is NOT used as the sole basis; when content lacks recognizable structure,
    marks `uncertain=True` and allows explicit manual classification.
    """
    if manual_document_type and manual_document_type.strip():
        override = manual_document_type.strip().upper()
        return {
            "document_type": override,
            "category": CANONICAL_TYPE_TO_CATEGORY.get(override, (requested_category or "OTHER_PROOF").upper()),
            "subtype": override,
            "confidence": 1.0,
            "signals": [f"Manual classification override: {override}"],
            "classification_source": "MANUAL_OVERRIDE",
            "uncertain": False,
            "alternative_candidates": [],
        }

    heading_text, body_text = _extract_structural_zones(full_text, headers)
    h_low = heading_text.lower()
    b_low = body_text.lower()
    signals: List[str] = []

    if len(b_low.strip()) < 15:
        return {
            "document_type": "UNCLASSIFIED",
            "category": (requested_category or "OTHER_PROOF").upper(),
            "subtype": "UNREADABLE_OR_EMPTY",
            "confidence": 0.0,
            "signals": ["Insufficient extractable text for automatic classification"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": True,
            "alternative_candidates": list(ALL_SUPPORTED_DOC_TYPES),
        }

    # 1. Payroll Tax Credit Reconciliation Note / Supporting Explanatory Note (check BEFORE Form 26AS!)
    if (
        "reconciliation note" in h_low
        or "payroll tax credit reconciliation" in h_low
        or "tax credit reconciliation note" in h_low
        or ("initial statement" in b_low and "corrected statement" in b_low and "difference to resolve" in b_low)
        or "client intake" in h_low
        or "document checklist" in h_low
    ):
        signals.append("Heading/table matches supporting reconciliation note or intake checklist")
        return {
            "document_type": "SUPPORTING_CERTIFICATE",
            "category": "OTHER_PROOF",
            "subtype": "PAYROLL_TDS_RECONCILIATION_NOTE" if "reconciliation" in h_low else "SUPPORTING_DOCUMENT",
            "confidence": 0.94,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 2. Form 16A (Non-salary TDS u/s 203, Rule 31(1)(b)) — strictly BEFORE salary Form 16
    if (
        re.search(r"\bform\s*(?:no\.?\s*)?16a\b", h_low)
        or (re.search(r"\bform\s*(?:no\.?\s*)?16a\b", b_low) and ("non-salary" in b_low or "rule 31(1)(b)" in b_low or "194a" in b_low or "194j" in b_low or "194c" in b_low))
    ):
        signals.append("Matched Form 16A / Rule 31(1)(b) / non-salary TDS certificate markers")
        return {
            "document_type": "FORM_16A",
            "category": "OTHER_PROOF",  # Explicitly non-salary
            "subtype": "FORM_16A",
            "confidence": 0.98,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 3. Form 16B (Property 194-IA), Form 16C (Rent 194-IB), Form 16D (Contractor/Prof 194M)
    if re.search(r"\bform\s*(?:no\.?\s*)?16b\b", h_low) or (
        re.search(r"\bform\s*(?:no\.?\s*)?16b\b", b_low) and ("194-ia" in b_low or "194ia" in b_low)
    ):
        signals.append("Matched Form 16B / Sec 194-IA property TDS markers")
        return {
            "document_type": "FORM_16B",
            "category": "PROPERTY_DOCUMENT",
            "subtype": "FORM_16B",
            "confidence": 0.97,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    if re.search(r"\bform\s*(?:no\.?\s*)?16c\b", h_low) or (
        re.search(r"\bform\s*(?:no\.?\s*)?16c\b", b_low) and ("194-ib" in b_low or "194ib" in b_low)
    ):
        signals.append("Matched Form 16C / Sec 194-IB rent TDS markers")
        return {
            "document_type": "FORM_16C",
            "category": "PROPERTY_DOCUMENT",
            "subtype": "FORM_16C",
            "confidence": 0.96,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    if re.search(r"\bform\s*(?:no\.?\s*)?16d\b", h_low) or (
        re.search(r"\bform\s*(?:no\.?\s*)?16d\b", b_low) and ("194m" in b_low or "194-m" in b_low)
    ):
        signals.append("Matched Form 16D / Sec 194M TDS markers")
        return {
            "document_type": "FORM_16D",
            "category": "OTHER_PROOF",
            "subtype": "FORM_16D",
            "confidence": 0.96,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 3b. Standalone Tax Payment Challan 280 / e-Pay Tax (ITNS 280) — never hijack Form 26AS Part D
    is_26as_marker = (
        "form 26as" in b_low
        or "annual tax statement" in b_low
        or "203aa" in b_low
    )
    if not is_26as_marker and (
        "itns 280" in h_low
        or "challan no. 280" in h_low
        or "challan no 280" in h_low
        or ("e-pay tax" in b_low and "bsr code" in b_low and ("challan" in b_low or "0021" in b_low))
        or ("bsr code" in b_low and "challan serial" in b_low and ("minor head" in b_low or "self assessment" in b_low or "advance tax" in b_low))
    ):
        signals.append("Matched Challan 280 / ITNS 280 e-Pay Tax receipt markers")
        return {
            "document_type": "CHALLAN_280",
            "category": "OTHER_PROOF",
            "subtype": "CHALLAN_280",
            "confidence": 0.96,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 4. Form 16 Part A / Part B / Combined Form 16 (check AIS/TIS/26AS markers don't hijack here)
    has_f16_hdr = bool(re.search(r"\bform\s*(?:no\.?\s*)?16\b(?!\s*[ab]\b)", h_low)) or bool(
        re.search(r"\bform\s*(?:no\.?\s*)?16\b(?!\s*[ab]\b)", b_low)
    )
    is_other_statutory_stmt = (
        "annual information statement" in h_low
        or "taxpayer information summary" in h_low
        or "form 26as" in h_low
        or "annual tax statement" in h_low
    )
    has_part_a_struct = bool(
        re.search(r"\bpart\s*[-\s]?a\b", b_low)
        and (
            "rule 31(1)(a)" in b_low
            or "summary of amount paid" in b_low
            or "quarterly tds" in b_low
            or "book identification number" in b_low
            or "tan of deductor" in b_low
            or "tax deposited / remitted" in b_low
            or "total tax deducted" in b_low
        )
    )
    has_part_b_struct = bool(
        not is_other_statutory_stmt
        and (
            re.search(r"\bpart\s*[-\s]?b\b", b_low)
            or "part a & b" in b_low
            or "part a and b" in b_low
            or "annexure-i" in b_low
            or "annexure i" in b_low
            or "income chargeable under salaries" in b_low
            or ("basic salary" in b_low and "gross salary" in b_low)
            or (
                has_f16_hdr
                and (
                    "17(1)" in b_low
                    or "section 17" in b_low
                    or "sec 17" in b_low
                    or "16(ia)" in b_low
                    or "standard deduction" in b_low
                    or "chapter vi-a" in b_low
                )
            )
        )
    )
    if not is_other_statutory_stmt and (has_f16_hdr or (has_part_a_struct and "192" in b_low) or (has_part_b_struct and "salary" in b_low)):
        if has_part_a_struct and has_part_b_struct:
            doc_t = "COMBINED_FORM_16"
            sub_t = "FORM_16_COMBINED"
            signals.append("Detected both Form 16 Part A quarterly/TAN table and Part B Annexure-I salary computation")
        elif has_part_b_struct:
            doc_t = "FORM_16_PART_B"
            sub_t = "FORM_16_PART_B"
            signals.append("Detected Form 16 Part B (Section 17(1), Sec 16, Chapter VI-A, tax computation)")
        else:
            doc_t = "FORM_16_PART_A"
            sub_t = "FORM_16_PART_A"
            signals.append("Detected Form 16 Part A (Rule 31(1)(a), quarterly TDS, BIN/CIN)")
        return {
            "document_type": doc_t,
            "category": "FORM_16",
            "subtype": sub_t,
            "confidence": 0.97,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 5. Form 26AS (must appear in heading zone or structural section table, not just passing mention)
    is_26as_hdr = (
        "form 26as" in h_low
        or "annual tax statement" in h_low
        or "part i - details of tax deducted at source" in b_low
        or ("booking status" in b_low and "booking date" in b_low and "tan" in b_low)
        or ("traces" in b_low and "203aa" in b_low)
    )
    if is_26as_hdr:
        sub_t = "CORRECTED_FORM_26AS" if ("corrected statement" in b_low or "corrected form 26as" in b_low) else "FORM_26AS"
        signals.append("Detected Form 26AS Annual Tax Statement structure (Part I / Booking status / Sec 203AA)")
        return {
            "document_type": "FORM_26AS",
            "category": "FORM_26AS",
            "subtype": sub_t,
            "confidence": 0.97,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 6. TIS vs AIS (check TIS explicitly first so TIS is kept separate from AIS!)
    if "taxpayer information summary" in h_low or (
        "taxpayer information summary" in b_low and ("value processed by system" in b_low or "source-wise summary" in b_low)
    ):
        signals.append("Detected Taxpayer Information Summary (TIS) header & processed/source-wise summary")
        return {
            "document_type": "TIS",
            "category": "TIS",
            "subtype": "TIS",
            "confidence": 0.97,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    if "annual information statement" in h_low or (
        "annual information statement" in b_low and ("part b1" in b_low or "part b2" in b_low or "sft" in b_low or "feedback" in b_low)
    ) or "[sft-" in b_low:
        signals.append("Detected Annual Information Statement (AIS) header & Part B1/B2 SFT/TDS tables")
        return {
            "document_type": "AIS",
            "category": "AIS",
            "subtype": "AIS",
            "confidence": 0.97,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 7. Monthly Pay Slip (check BEFORE bank statement because payslips show bank account no.)
    if (
        "monthly pay slip" in h_low
        or "pay slip" in h_low
        or "payslip" in h_low
        or ("earnings" in b_low and "deductions" in b_low and ("basic pay" in b_low or "gross earnings" in b_low or "net pay" in b_low))
    ):
        signals.append("Detected Salary Pay Slip structure (Earnings, Deductions, Net Pay)")
        return {
            "document_type": "SALARY_SLIP",
            "category": "OTHER_PROOF",
            "subtype": "SALARY_SLIP",
            "confidence": 0.96,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 8. GPF Contribution Statement
    if "gpf subscription" in h_low or "gpf contribution" in h_low or ("gpf reference" in b_low and "employee subscription" in b_low):
        signals.append("Detected GPF Subscription / Contribution Statement")
        return {
            "document_type": "GPF_STATEMENT",
            "category": "INVESTMENT_PROOF",
            "subtype": "GPF_STATEMENT",
            "confidence": 0.96,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 9. Bank Interest Certificate (check BEFORE FD advice so consolidated certificates never misclassify)
    if (
        "annual interest certificate" in h_low
        or "interest certificate" in h_low
        or "interest & tds certificate" in h_low
        or "consolidated interest" in h_low
        or ("interest on term deposit" in b_low and "interest on savings account" in b_low)
        or ("savings bank interest" in b_low and "fixed deposit" in b_low and "tds" in b_low)
        or ("total gross interest" in b_low and "net interest credited" in b_low)
    ):
        signals.append("Detected Bank Interest Certificate structure (Term deposit & Savings interest)")
        return {
            "document_type": "BANK_INTEREST_CERTIFICATE",
            "category": "OTHER_PROOF",
            "subtype": "BANK_INTEREST_CERTIFICATE",
            "confidence": 0.96,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 10. Fixed Deposit Advice / Term Deposit Advice
    if (
        "term deposit advice" in h_low
        or "fixed deposit advice" in h_low
        or ("fixed deposit" in h_low and "interest certificate" not in h_low)
        or "fd advice" in h_low
        or ("deposit reference" in b_low and "maturity date" in b_low and "principal amount" in b_low)
    ):
        signals.append("Detected Fixed / Term Deposit Advice structure (Principal, Maturity Date, Interest Rate)")
        return {
            "document_type": "FIXED_DEPOSIT_ADVICE",
            "category": "OTHER_PROOF",
            "subtype": "FIXED_DEPOSIT_ADVICE",
            "confidence": 0.96,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 11. Bank Account Statement
    if (
        "account statement" in h_low
        or "bank statement" in h_low
        or ("opening balance" in b_low and ("transaction narration" in b_low or ("debit" in b_low and "credit" in b_low and "balance" in b_low)))
        or ("bank receipts summary" in b_low or "annual bank credit summary" in b_low or "total bank credits" in b_low)
        or ("ifsc" in b_low and "account number" in b_low and ("debit" in b_low or "credit" in b_low))
    ):
        sub_t = "BANK_RECEIPTS_SUMMARY" if "summary" in h_low and "transaction narration" not in b_low else "BANK_STATEMENT"
        signals.append("Detected Bank Account Statement structure (Account/IFSC, Debit/Credit/Balance ledger)")
        return {
            "document_type": "BANK_STATEMENT",
            "category": "BANK_STATEMENT",
            "subtype": sub_t,
            "confidence": 0.95,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 11B. Agricultural, Rental Agreement, Vouchers, Loan, Family Gift, TDS Remittance & Capital Workings
    if "land and cultivation record" in b_low or ("survey / gat reference" in b_low and "crop season" in b_low):
        return {
            "document_type": "AGRICULTURAL_LAND_RECORD",
            "category": "PROPERTY_DOCUMENT",
            "subtype": "AGRICULTURAL_LAND_RECORD",
            "confidence": 0.94,
            "signals": ["Detected agricultural land & cultivation record markers"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "agricultural produce sale" in b_low and ("weighment" in b_low or "gross value inr" in b_low):
        return {
            "document_type": "AGRICULTURAL_SALE_RECEIPT",
            "category": "BUSINESS_RECORD",
            "subtype": "AGRICULTURAL_SALE_RECEIPT",
            "confidence": 0.94,
            "signals": ["Detected agricultural produce sale & weighment receipt"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "agricultural income declaration" in b_low or "crop gross sales declared" in b_low:
        return {
            "document_type": "FARM_DECLARATION",
            "category": "OTHER_PROOF",
            "subtype": "FARM_DECLARATION",
            "confidence": 0.92,
            "signals": ["Detected agricultural income declaration"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "wage payment voucher" in b_low:
        return {
            "document_type": "WAGE_VOUCHER",
            "category": "BUSINESS_RECORD",
            "subtype": "WAGE_VOUCHER",
            "confidence": 0.92,
            "signals": ["Detected wage payment voucher"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "leave and licence agreement" in b_low or ("tenancy" in b_low and "licensor" in b_low and "annual consideration" in b_low):
        return {
            "document_type": "RENT_AGREEMENT",
            "category": "PROPERTY_DOCUMENT",
            "subtype": "RENT_AGREEMENT",
            "confidence": 0.90,
            "signals": ["Detected residential leave & licence / rental agreement"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "residential rent receipt" in b_low:
        return {
            "document_type": "RENT_RECEIPT",
            "category": "PROPERTY_DOCUMENT",
            "subtype": "RENT_RECEIPT",
            "confidence": 0.92,
            "signals": ["Detected residential rent receipt"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "municipal property tax" in b_low or "municipal tax payment" in b_low:
        return {
            "document_type": "MUNICIPAL_TAX_RECEIPT",
            "category": "PROPERTY_DOCUMENT",
            "subtype": "MUNICIPAL_TAX_RECEIPT",
            "confidence": 0.94,
            "signals": ["Detected municipal property tax payment receipt"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "crop loan disbursement" in b_low or "loan disbursement confirmation" in b_low:
        return {
            "document_type": "LOAN_CONFIRMATION",
            "category": "OTHER_PROOF",
            "subtype": "LOAN_CONFIRMATION",
            "confidence": 0.93,
            "signals": ["Detected loan disbursement confirmation"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "parent-to-child transfer confirmation" in b_low or "family support confirmation" in b_low:
        return {
            "document_type": "FAMILY_TRANSFER_CONFIRMATION",
            "category": "OTHER_PROOF",
            "subtype": "FAMILY_TRANSFER_CONFIRMATION",
            "confidence": 0.93,
            "signals": ["Detected family/parental transfer confirmation"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "vendor withholding remittance working" in b_low:
        return {
            "document_type": "VENDOR_TDS_REMITTANCE",
            "category": "OTHER_PROOF",
            "subtype": "VENDOR_TDS_REMITTANCE",
            "confidence": 0.90,
            "signals": ["Detected vendor withholding TDS remittance working"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "gst payment working receipt" in b_low:
        return {
            "document_type": "GST_PAYMENT_RECEIPT",
            "category": "GST_RETURN",
            "subtype": "GST_PAYMENT_RECEIPT",
            "confidence": 0.90,
            "signals": ["Detected GST payment working receipt"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "opening capital and bank reconciliation" in b_low:
        return {
            "document_type": "OPENING_CAPITAL_RECORD",
            "category": "BUSINESS_RECORD",
            "subtype": "OPENING_CAPITAL_RECORD",
            "confidence": 0.90,
            "signals": ["Detected opening capital & bank reconciliation"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "professional engagement letter" in b_low:
        return {
            "document_type": "ENGAGEMENT_LETTER",
            "category": "OTHER_PROOF",
            "subtype": "ENGAGEMENT_LETTER",
            "confidence": 0.88,
            "signals": ["Detected professional engagement letter"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 12. GSTR & GST Tax Invoices
    if "gstr-3b" in b_low or "gstr 3b" in b_low or "3.1 details of outward supplies" in b_low:
        return {
            "document_type": "GST_INVOICE",
            "category": "GST_RETURN",
            "subtype": "GSTR_3B_SUMMARY",
            "confidence": 0.95,
            "signals": ["Detected GSTR-3B return summary"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "gstr-1" in b_low or "gstr 1" in b_low or "outward taxable supplies" in b_low:
        return {
            "document_type": "GST_INVOICE",
            "category": "GST_RETURN",
            "subtype": "GSTR_1_OUTWARD",
            "confidence": 0.95,
            "signals": ["Detected GSTR-1 outward return"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }
    if "gstr-2b" in b_low or "gstr 2b" in b_low or "auto-drafted itc" in b_low:
        return {
            "document_type": "GST_INVOICE",
            "category": "GST_RETURN",
            "subtype": "GSTR_2B_ITC",
            "confidence": 0.95,
            "signals": ["Detected GSTR-2B ITC statement"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # Direction detection for Tax / Commercial Invoices using internal Taxpayer vs Supplier vs Recipient headers
    m_tp = re.search(r"Taxpayer\s*:\s*([^\n|]+)", body_text, re.IGNORECASE)
    m_sup = re.search(r"(?:^|\n)Supplier\s*(?:\n|:)\s*([^\n]+)", body_text, re.IGNORECASE)
    m_rec = re.search(r"(?:^|\n)Recipient\s*(?:\n|:)\s*([^\n]+)", body_text, re.IGNORECASE)
    tp_tokens = {w.lower() for w in re.findall(r"[a-zA-Z]{3,}", m_tp.group(1)) if w.lower() not in ("pvt", "ltd", "demo", "example", "the", "and")} if m_tp else set()
    sup_tokens = {w.lower() for w in re.findall(r"[a-zA-Z]{3,}", m_sup.group(1))} if m_sup else set()
    rec_tokens = {w.lower() for w in re.findall(r"[a-zA-Z]{3,}", m_rec.group(1))} if m_rec else set()
    taxpayer_is_supplier = bool(tp_tokens and sup_tokens and (tp_tokens & sup_tokens))
    taxpayer_is_recipient = bool(tp_tokens and rec_tokens and (tp_tokens & rec_tokens)) and not taxpayer_is_supplier

    has_gstin = bool(_GSTIN_RE.search(body_text.upper()))
    has_gst_tax = any(k in b_low for k in ("tax invoice", "gst invoice", "cgst", "sgst", "igst", "hsn/sac", "hsn code", "sac code"))
    if has_gstin or has_gst_tax:
        if taxpayer_is_recipient:
            if any(k in b_low for k in ("seed", "fertilizer", "cultivation", "farm input", "pesticide", "irrigation", "harvest")):
                return {
                    "document_type": "FARM_EXPENSE_BILL",
                    "category": "BUSINESS_RECORD",
                    "subtype": "FARM_EXPENSE_BILL",
                    "confidence": 0.92,
                    "signals": ["Detected inward farm cultivation expense bill (Recipient=Taxpayer)"],
                    "classification_source": "AUTO_CONTENT",
                    "uncertain": False,
                    "alternative_candidates": [],
                }
            sub_t = "GST_PURCHASE_BILL"
        elif taxpayer_is_supplier:
            sub_t = "GST_SALES_INVOICE"
        elif any(k in b_low for k in ("rent", "electricity", "freight", "transport", "courier", "internet", "broadband", "repair", "audit fee", "packaging", "expense bill")):
            sub_t = "GST_EXPENSE_BILL"
        elif any(k in b_low for k in ("outward sales", "sales invoice", "sold to", "pos summary", "b2b outward", "b2c sales")):
            sub_t = "GST_SALES_INVOICE"
        elif any(k in b_low for k in ("purchase bill", "purchase invoice", "supplier invoice", "original for recipient", "bill of supply", "wholesale", "distributor")):
            sub_t = "GST_PURCHASE_BILL"
        else:
            sub_t = "GST_INVOICE"
        signals.append(f"Detected GST invoice/tax components ({sub_t})")
        return {
            "document_type": "GST_INVOICE",
            "category": "GST_RETURN",
            "subtype": sub_t,
            "confidence": 0.90,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 13. Financial Statements (Balance Sheet / Profit & Loss / Trial Balance / Expense Ledger)
    if (
        "balance sheet" in b_low
        or "profit and loss" in b_low
        or "profit & loss" in b_low
        or "trial balance" in b_low
        or ("liabilities/equity" in b_low and "assets" in b_low)
        or ("sales turnover" in b_low and "total expenses" in b_low)
        or ("revenue excluding gst" in b_low and "profit before tax" in b_low)
    ):
        sub_t = "BALANCE_SHEET" if "balance sheet" in b_low else ("PROFIT_LOSS" if "profit" in b_low else "FINANCIAL_STATEMENT")
        signals.append("Detected Financial Statement (P&L / Balance Sheet / Trial Balance)")
        return {
            "document_type": "FINANCIAL_STATEMENT",
            "category": "BUSINESS_RECORD",
            "subtype": sub_t,
            "confidence": 0.92,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 14. Business / Professional Invoices & Registers
    if (
        "invoice" in b_low
        or "bill to" in b_low
        or "freelance" in b_low
        or "consulting" in b_low
        or "sales register" in b_low
        or "expense ledger" in b_low
        or ("expense category" in b_low and "amount" in b_low)
    ):
        signals.append("Detected Business or Professional Invoice / Register structure")
        return {
            "document_type": "BUSINESS_PROFESSIONAL_INVOICE",
            "category": "BUSINESS_RECORD",
            "subtype": "INVOICE_REGISTER" if "register" in b_low else "BUSINESS_PROFESSIONAL_INVOICE",
            "confidence": 0.85,
            "signals": signals,
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # 15. Capital Gains Statements / Supporting Certificates (Rent, Municipal Tax, 80C/80D/PPF/ELSS, Insurance)
    if any(k in b_low for k in ("capital gains", "stcg", "ltcg", "broker statement", "contract note", "isin")):
        return {
            "document_type": "CAPITAL_GAINS_STATEMENT",
            "category": "CAPITAL_GAINS_STATEMENT",
            "subtype": "CAPITAL_GAINS_STATEMENT",
            "confidence": 0.88,
            "signals": ["Detected capital gains / securities statement markers"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    if any(
        k in b_low
        for k in (
            "rental statement",
            "municipal tax",
            "loan disbursement",
            "family support",
            "80c",
            "80d",
            "elss",
            "mediclaim",
            "insurance premium",
            "ppf",
            "certificate",
            "receipt",
            "declaration",
        )
    ):
        cat = "INVESTMENT_PROOF" if any(k in b_low for k in ("80c", "80d", "elss", "mediclaim", "ppf", "insurance")) else "OTHER_PROOF"
        return {
            "document_type": "SUPPORTING_CERTIFICATE",
            "category": cat,
            "subtype": "SUPPORTING_CERTIFICATE",
            "confidence": 0.78,
            "signals": ["Detected supporting tax certificate / receipt / deduction proof markers"],
            "classification_source": "AUTO_CONTENT",
            "uncertain": False,
            "alternative_candidates": [],
        }

    # Uncertain fallback -> preserve requested category or flag manual classification recommended
    return {
        "document_type": "UNCLASSIFIED",
        "category": (requested_category or "OTHER_PROOF").upper(),
        "subtype": "SUPPORTING_DOCUMENT",
        "confidence": 0.35,
        "signals": ["Document content did not strongly match a standard tax or banking template"],
        "classification_source": "AUTO_CONTENT",
        "uncertain": True,
        "alternative_candidates": list(ALL_SUPPORTED_DOC_TYPES),
    }
