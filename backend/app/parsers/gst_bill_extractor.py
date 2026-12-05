"""
Shopkeeper & MSME GST Bill / Invoice Extraction, Classification & Retrieval Helper
Supports real Indian GST Tax Invoices (B2B/B2C), Vendor Purchase Bills, Expense Bills,
and GSTR-1 / GSTR-2B / GSTR-3B summaries across PDF, CSV, XLSX, and OCR text.

Extracts:
- Supplier & Buyer GSTIN (15-char), Invoice No, Date, HSN/SAC codes
- Taxable Value, CGST, SGST, IGST, Total GST, Grand Total
- Bill Classification: GST_SALES_INVOICE, GST_PURCHASE_BILL, GST_EXPENSE_BILL, GSTR_3B_SUMMARY, GSTR_1_OUTWARD, GSTR_2B_ITC
- Expense Category (Inventory, Rent, Utilities, Freight, Packaging, Telecom, Repairs, Professional)
- Payment Mode (DIGITAL / UPI / BANK vs CASH) -> Sec 44AD 6% vs 8% & Sec 40A(3) > Rs 10,000 alert
- Input Tax Credit (ITC) eligibility (ELIGIBLE_ITC, BLOCKED_SEC_17_5, NON_GST)
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple


_GSTIN_RE = re.compile(r"\b(\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b")
_AMT_PAT = r"(?:(?:Rs\.?|INR|₹)\s*|[:\-=]\s*(?:Rs\.?|INR|₹)?\s*)([0-9][0-9,]*(?:\.[0-9]{1,2})?)(?!\s*%)"

_EXPENSE_RULES: List[Tuple[str, Tuple[str, ...]]] = [
    ("Shop Rent", ("rent", "lease", "landlord", "tenancy", "premises")),
    ("Electricity & Utilities", ("electricity", "bescom", "msedcl", "tata power", "torrent power", "water bill", "utility", "power bill")),
    ("Transport & Freight", ("freight", "transport", "logistics", "courier", "delivery", "ebill", "eway", "cartage")),
    ("Packaging & Consumables", ("packaging", "carton", "corrugated", "carry bag", "polybag", "printing", "stationery", "label")),
    ("Telecom & Internet", ("broadband", "internet", "fiber", "airtel", "jio", "vodafone", "bsnl", "mobile recharge")),
    ("Repairs & Maintenance", ("repair", "maintenance", "amc", "servicing", "electrical work")),
    ("Professional Services", ("audit fee", "consultancy", "chartered accountant", "legal fee", "software subscription", "pos fee")),
    ("Capital Goods / Equipment", ("billing machine", "pos terminal", "laptop", "computer", "freezer", "rack", "cctv", "machinery")),
    ("Inventory / Stock Purchase", ("wholesale", "stock", "merchandise", "fmcg", "grocery", "goods", "inventory", "distributor", "traders", "rice", "oil", "sugar", "dal", "soap")),
]

_BLOCKED_17_5_KEYWORDS = ("catering", "restaurant", "food & beverage", "club membership", "personal motor", "health club", "beauty treatment")


def _clean_amt(raw: Optional[str]) -> Optional[float]:
    if not raw:
        return None
    cleaned = re.sub(r"[^\d.]", "", str(raw))
    if not cleaned:
        return None
    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


def _first_amt(text: str, patterns: List[str]) -> Optional[float]:
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            v = _clean_amt(m.group(1))
            if v is not None:
                return v
    return None


def _first_txt(text: str, patterns: List[str]) -> Optional[str]:
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE | re.MULTILINE)
        if m:
            val = re.sub(r"\s+", " ", (m.group(1) or "")).strip(" :-\t\r\n")
            if val:
                return val
    return None


def classify_expense_category(full_text: str, bill_classification: str) -> str:
    if bill_classification == "GST_SALES_INVOICE":
        return "Outward Sales"
    if bill_classification in ("GSTR_1_OUTWARD", "GSTR_3B_SUMMARY", "GSTR_2B_ITC"):
        return "GST Compliance Return"
    low = (full_text or "").lower()
    for cat_name, keywords in _EXPENSE_RULES:
        if any(kw in low for kw in keywords):
            return cat_name
    return "Inventory / Stock Purchase" if bill_classification == "GST_PURCHASE_BILL" else "General Operating Expense"


def detect_payment_mode(full_text: str) -> str:
    low = (full_text or "").lower()
    cash_hits = any(k in low for k in ("paid by cash", "payment mode: cash", "payment: cash", "mode: cash", "cash memo", "cash paid", "counter cash"))
    digital_hits = any(k in low for k in ("upi", "neft", "rtgs", "imps", "gpay", "google pay", "phonepe", "paytm", "bhim", "credit card", "debit card", "bank transfer", "cheque", "netbanking"))
    if digital_hits and not cash_hits:
        return "DIGITAL"
    if cash_hits and not digital_hits:
        return "CASH"
    if digital_hits and cash_hits:
        return "MIXED"
    return "DIGITAL" if "ifsc" in low or "a/c" in low else "UNSPECIFIED"


def detect_document_classification(
    full_text: str,
    filename: str = "",
    requested_category: str = "OTHER_PROOF",
) -> str:
    """
    Accurately classifies any real-world Indian document or shopkeeper GST bill from its content.
    """
    low = (full_text or "").lower()
    fn = (filename or "").lower()
    req = (requested_category or "").upper()

    if any(k in low for k in ("monthly pay slip", "pay slip", "payslip", "gpf subscription", "term deposit advice", "annual interest certificate")) or "payslip" in fn:
        return "SALARY_OR_PAYROLL_PROOF" if "pay" in low or "gpf" in low else "INVESTMENT_PROOF"
    if "form no. 16b" in low or "form 16b" in low or "194-ia" in low or "194ia" in low:
        return "FORM_16B"
    if "form no. 16a" in low or "form 16a" in low:
        return "FORM_16A"
    if "form no. 16" in low or ("form 16" in low and ("17(1)" in low or "part a" in low or "part b" in low)):
        return "FORM_16"
    if "form 26as" in low or "203aa" in low or ("traces" in low and "tax deducted" in low):
        return "FORM_26AS"
    if "annual information statement" in low or "taxpayer information summary" in low or "[sft-" in low or "sft-017" in low:
        return "AIS_TIS"
    if "gstr-3b" in low or "gstr 3b" in low or "3.1 details of outward supplies" in low:
        return "GSTR_3B_SUMMARY"
    if "gstr-1" in low or "gstr 1" in low or "outward taxable supplies" in low:
        return "GSTR_1_OUTWARD"
    if "gstr-2b" in low or "gstr 2b" in low or "auto-drafted itc" in low:
        return "GSTR_2B_ITC"

    is_gst_doc = bool(_GSTIN_RE.search(full_text.upper())) or any(
        k in low for k in ("tax invoice", "gst invoice", "cgst", "sgst", "igst", "hsn/sac", "hsn code", "sac code")
    )
    if is_gst_doc:
        # Expense bills checked before purchase bills (freight/rent bills also list Buyer/Recipient GSTIN)
        if any(k in low for k in ("rent", "electricity", "freight", "transport", "courier", "internet", "broadband", "repair", "audit fee", "packaging", "expense bill")) or any(k in fn for k in ("expense", "freight", "rent")):
            return "GST_EXPENSE_BILL"
        # Outward sales check before purchase (sales invoices also contain "Billed To:")
        if any(k in low for k in ("outward sales", "sales invoice", "sold to", "pos summary", "b2b outward", "b2c sales")) or ("sales" in fn and "purchase" not in fn):
            return "GST_SALES_INVOICE"
        if any(k in low for k in ("purchase bill", "purchase invoice", "supplier invoice", "original for recipient", "bill of supply", "wholesale", "distributor")) or any(k in fn for k in ("purchase", "vendor", "bill")):
            return "GST_PURCHASE_BILL"
        if req == "BUSINESS_RECORD":
            return "GST_PURCHASE_BILL" if any(k in low for k in ("from:", "vendor", "traders")) else "GST_SALES_INVOICE"
        return "GST_PURCHASE_BILL"

    if any(k in low for k in ("capital gain", "stcg", "ltcg", "zerodha", "groww", "broker", "isin", "sale consideration")):
        return "CAPITAL_GAINS_STATEMENT"
    if any(k in low for k in ("statement of account", "bank statement", "ifsc", "closing balance", "opening balance", "passbook", "savings interest")):
        return "BANK_STATEMENT"
    if req in ("GST_RETURN", "BUSINESS_RECORD", "BANK_STATEMENT", "CAPITAL_GAINS_STATEMENT", "PROPERTY_DOCUMENT", "INVESTMENT_PROOF"):
        return req
    return req or "SUPPORTING_DOCUMENT"


class GstBillClassifierExtractor:
    """Deterministic Python extractor & classifier for Shopkeeper/Business GST Bills & GSTR Statements."""

    @classmethod
    def extract(cls, full_text: str, filename: str = "", client_gstin: Optional[str] = None) -> Dict[str, Any]:
        text = full_text or ""
        upper_text = text.upper()
        doc_cls = detect_document_classification(text, filename=filename, requested_category="GST_RETURN")

        gstins_found: List[str] = []
        for g in _GSTIN_RE.findall(upper_text):
            if g not in gstins_found:
                gstins_found.append(g)

        supplier_gstin = _first_txt(
            text,
            [
                r"(?:Supplier|Seller|Vendor|From)\s*(?:GSTIN|GST\s*No)\s*[:\-]?\s*(\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])",
            ],
        )
        buyer_gstin = _first_txt(
            text,
            [
                r"(?:Buyer|Recipient|Customer|Billed\s*To|Bill\s*To)\s*(?:GSTIN|GST\s*No)\s*[:\-]?\s*(\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])",
            ],
        )
        if not supplier_gstin and gstins_found:
            if client_gstin and client_gstin in gstins_found and doc_cls in ("GST_PURCHASE_BILL", "GST_EXPENSE_BILL"):
                others = [g for g in gstins_found if g != client_gstin]
                supplier_gstin = others[0] if others else gstins_found[0]
                buyer_gstin = buyer_gstin or client_gstin
            else:
                supplier_gstin = gstins_found[0]
                if len(gstins_found) > 1 and not buyer_gstin:
                    buyer_gstin = gstins_found[1]

        invoice_number = _first_txt(
            text,
            [
                r"(?:Invoice\s*(?:No|Number|#)|Bill\s*(?:No|Number|#)|Tax\s*Invoice\s*No)\s*[:\-]?\s*([A-Z0-9][A-Z0-9/\-_]{2,32})",
            ],
        )
        invoice_date = _first_txt(
            text,
            [
                r"(?:Invoice\s*Date|Bill\s*Date|Date\s*of\s*Issue|Date)\s*[:\-]?\s*(\d{1,2}[-/][A-Za-z0-9]{2,3}[-/]\d{2,4}|\d{4}-\d{2}-\d{2})",
            ],
        )
        supplier_name = _first_txt(
            text,
            [
                r"(?:Supplier\s*Name|Vendor\s*Name|Seller\s*Name|Legal\s*Name|Trade\s*Name|Issuing\s*Firm)\s*[:\-]\s*([^\n\r]{3,80})",
                r"M/s\.?\s+([A-Z][A-Za-z0-9\s&.,\-]{3,65})",
            ],
        )
        buyer_name = _first_txt(
            text,
            [
                r"(?:Buyer\s*Name|Customer\s*Name|Billed\s*To|Recipient\s*Name)\s*[:\-]\s*([^\n\r]{3,80})",
            ],
        )

        # HSN / SAC codes (4, 6, or 8 digits near HSN/SAC label or table)
        hsn_codes: List[str] = []
        for hm in re.findall(r"(?:HSN|SAC)(?:\s*/\s*(?:HSN|SAC))?(?:\s*Code)?\s*[:\-]?\s*(\d{4,8})", text, re.IGNORECASE):
            if hm not in hsn_codes:
                hsn_codes.append(hm)
        if not hsn_codes:
            for hm in re.findall(r"\b(\d{4}|\d{6}|\d{8})\b", text):
                # Avoid years 2020-2030 or generic 4-digit invoice sequences unless reasonable HSN prefix
                if not re.match(r"^(?:19\d\d|20[0-4]\d|0000)$", hm) and hm not in hsn_codes:
                    if len(hm) in (4, 6, 8):
                        hsn_codes.append(hm)
                if len(hsn_codes) >= 5:
                    break

        taxable_val = _first_amt(
            text,
            [
                rf"(?:Total\s*Taxable\s*(?:Value|Amount|Turnover)|Taxable\s*(?:Value|Amount)|Sub[\s\-]*Total(?:\s*Before\s*Tax)?|Outward\s*Taxable\s*Supplies)\s*{_AMT_PAT}",
            ],
        )
        cgst_amt = _first_amt(
            text,
            [
                rf"(?:Total\s*)?CGST(?:\s*@\s*\d+(?:\.\d+)?%?)?(?:\s*(?:Amount|Tax|Paid))?\s*{_AMT_PAT}",
            ],
        ) or 0.0
        sgst_amt = _first_amt(
            text,
            [
                rf"(?:Total\s*)?(?:SGST|UTGST)(?:\s*@\s*\d+(?:\.\d+)?%?)?(?:\s*(?:Amount|Tax|Paid))?\s*{_AMT_PAT}",
            ],
        ) or 0.0
        igst_amt = _first_amt(
            text,
            [
                rf"(?:Total\s*)?IGST(?:\s*@\s*\d+(?:\.\d+)?%?)?(?:\s*(?:Amount|Tax|Paid))?\s*{_AMT_PAT}",
            ],
        ) or 0.0
        itc_claimed = _first_amt(
            text,
            [
                rf"(?:Total\s*ITC\s*(?:Claimed|Available|Eligible)|Input\s*Tax\s*Credit(?:\s*Claimed)?|Eligible\s*ITC)\s*{_AMT_PAT}",
            ],
        )
        grand_total = _first_amt(
            text,
            [
                rf"(?:Grand\s*Total|Total\s*Invoice\s*(?:Value|Amount)|Net\s*Payable|Invoice\s*Total|Total\s*Amount(?:\s*Incl\.?\s*GST)?)\s*{_AMT_PAT}",
            ],
        )

        total_gst = round(cgst_amt + sgst_amt + igst_amt, 2)
        if taxable_val is None and grand_total is not None:
            taxable_val = round(max(0.0, grand_total - total_gst), 2)
        if grand_total is None and taxable_val is not None:
            grand_total = round(taxable_val + total_gst, 2)

        payment_mode = detect_payment_mode(text)
        expense_category = classify_expense_category(text, doc_cls)
        low_text = text.lower()

        if doc_cls in ("GST_PURCHASE_BILL", "GST_EXPENSE_BILL"):
            if any(b in low_text for b in _BLOCKED_17_5_KEYWORDS):
                itc_eligibility = "BLOCKED_SEC_17_5"
                itc_eligible_amount = 0.0
            elif "reverse charge" in low_text and "yes" in low_text:
                itc_eligibility = "RCM_APPLICABLE"
                itc_eligible_amount = total_gst
            elif total_gst > 0 and supplier_gstin:
                itc_eligibility = "ELIGIBLE_ITC"
                itc_eligible_amount = itc_claimed if itc_claimed is not None else total_gst
            else:
                itc_eligibility = "NON_GST"
                itc_eligible_amount = 0.0
        elif doc_cls == "GSTR_3B_SUMMARY":
            itc_eligibility = "RETURN_SUMMARY"
            itc_eligible_amount = itc_claimed if itc_claimed is not None else total_gst
        else:
            itc_eligibility = "OUTWARD_SUPPLY"
            itc_eligible_amount = 0.0

        sec_40a3_cash_violation = bool(
            doc_cls in ("GST_PURCHASE_BILL", "GST_EXPENSE_BILL")
            and payment_mode == "CASH"
            and (grand_total or 0.0) > 10000.0
        )

        sec_44ad_rate_pct = 6 if payment_mode == "DIGITAL" else (8 if payment_mode == "CASH" else None)

        return {
            "bill_classification": doc_cls,
            "expense_category": expense_category,
            "invoice_number": invoice_number,
            "invoice_date": invoice_date,
            "supplier_name": supplier_name,
            "supplier_gstin": supplier_gstin,
            "buyer_name": buyer_name,
            "buyer_gstin": buyer_gstin,
            "gstin": supplier_gstin or buyer_gstin,
            "gstins_detected": gstins_found,
            "hsn_sac_codes": hsn_codes,
            "taxable_value": taxable_val or 0.0,
            "cgst_amount": cgst_amt,
            "sgst_amount": sgst_amt,
            "igst_amount": igst_amt,
            "total_gst": total_gst,
            "grand_total": grand_total or 0.0,
            "itc_eligibility": itc_eligibility,
            "itc_eligible_amount": round(itc_eligible_amount, 2),
            "payment_mode": payment_mode,
            "sec_44ad_rate_pct": sec_44ad_rate_pct,
            "sec_40a3_cash_violation": sec_40a3_cash_violation,
        }
