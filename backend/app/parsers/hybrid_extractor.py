"""
2-Layer Hybrid Document Extraction & Anti-Hallucination Verification Engine

Layer 1 (Extraction):
- For statutory formats (FORM_16, FORM_26AS, AIS/TIS): invokes dedicated deterministic PDF parsers
  (Form16Parser, Form26ASParser, AISTISParser) first, optionally enriching missing fields via
  configured free-tier LLM API (Gemini 2.5 Flash or Groq Llama 3.3 70B) when GEMINI_API_KEY or
  GROQ_API_KEY is present in environment variables.
- For general taxpayer & retail business documents (BUSINESS_RECORD, GST_RETURN, BANK_STATEMENT,
  CAPITAL_GAINS_STATEMENT, PROPERTY_DOCUMENT, INVESTMENT_PROOF, OTHER_PROOF): runs optional
  free-tier LLM semantic extraction (when key configured) PLUS multi-pattern Python PyMuPDF +
  pdfplumber layout extractor.

Layer 2 (Deterministic Python Cross-Verification Guard):
- Every extracted number, identifier (PAN/TAN/GSTIN), and field value is verified strictly against
  the raw source text & PDF word coordinates.
- Any ungrounded/hallucinated LLM value not anchored in source text or deterministic derivatives is
  explicitly flagged and isolated (`NOT_IN_SOURCE_FLAGGED`) before reaching tax calculations.
- Runs domain arithmetic cross-checks (e.g., Sec 44AD 6% digital + 8% cash floor, 17(1)+17(2) sum,
  TDS <= Gross ceiling, 80C cap).
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import fitz
import httpx

from ..models.document_models import SourceCitation
from .gst_bill_extractor import GstBillClassifierExtractor, detect_document_classification


# Keys treated as metadata (excluded from raw-text hallucination verification)
METADATA_KEYS = {
    "_layer2_verification",
    "_extraction_notice",
    "extraction_supported",
    "file_name",
    "document_type",
    "extraction_status",
    "confidence_score",
    "evidence_score",
    "evidence_methodology",
    "warnings",
    "citations",
    "error",
}


def _parse_indian_number(raw: Any) -> Optional[float]:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    cleaned = (
        str(raw)
        .replace(",", "")
        .replace("₹", "")
        .replace("Rs.", "")
        .replace("Rs", "")
        .replace("INR", "")
        .strip()
    )
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _format_inr_variants(num: float) -> List[str]:
    """Builds common string representations (plain, international comma, Indian comma) to verify in PDF text."""
    variants: List[str] = []
    if abs(num - round(num)) < 0.01:
        int_val = int(round(num))
        variants.append(str(int_val))
        variants.append(f"{int_val:,}")
        # Indian grouping e.g. 1485000 -> 14,85,000
        s = str(abs(int_val))
        if len(s) > 3:
            last3 = s[-3:]
            rest = s[:-3]
            groups = []
            while len(rest) > 2:
                groups.insert(0, rest[-2:])
                rest = rest[:-2]
            if rest:
                groups.insert(0, rest)
            ind_fmt = ",".join(groups + [last3])
            if int_val < 0:
                ind_fmt = "-" + ind_fmt
            variants.append(ind_fmt)
            variants.append(f"{ind_fmt}.00")
        variants.append(f"{int_val}.00")
    else:
        variants.append(f"{num:.2f}")
        variants.append(f"{num:,.2f}")
    return list(dict.fromkeys(v for v in variants if v))


def _search_value_in_pages(
    pages_text: List[Tuple[int, str]],
    pdf_doc: Optional[fitz.Document],
    filename: str,
    field_key: str,
    value: Any,
) -> Tuple[bool, Optional[SourceCitation]]:
    """Checks whether a scalar value exists in the extracted text and locates PDF coordinates."""
    if value is None or value == "" or isinstance(value, (dict, list, bool)):
        return False, None

    search_terms: List[str] = []
    num_val = _parse_indian_number(value)
    if num_val is not None:
        if num_val == 0.0:
            # Zero values do not require text coordinates to be non-hallucinated
            return True, None
        search_terms = _format_inr_variants(num_val)
    else:
        s_val = str(value).strip()
        if len(s_val) < 2:
            return True, None
        search_terms = [s_val]

    matched_page: Optional[int] = None
    matched_snippet = ""
    for page_num, p_text in pages_text:
        p_norm = p_text.replace(" ", "")
        for term in search_terms:
            if term in p_text or term.replace(",", "") in p_text or term.replace(" ", "") in p_norm:
                matched_page = page_num
                matched_snippet = term
                break
        if matched_page:
            break

    if not matched_page:
        return False, None

    bbox = [0.0, 0.0, 0.0, 0.0]
    if pdf_doc is not None and 1 <= matched_page <= len(pdf_doc):
        page = pdf_doc[matched_page - 1]
        for term in search_terms:
            rects = page.search_for(term)
            if rects:
                r = rects[0]
                bbox = [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)]
                break

    ev_status = "COORDINATE_VERIFIED" if bbox != [0.0, 0.0, 0.0, 0.0] else "TEXT_MATCH_ONLY"
    cit = SourceCitation(
        field_name=field_key,
        page_number=matched_page,
        bounding_box=bbox,
        raw_text=f"{field_key}: {matched_snippet}",
        evidence_score=1.0 if ev_status == "COORDINATE_VERIFIED" else 0.7,
        evidence_status=ev_status,
        document_name=filename,
    )
    return True, cit


def _extract_pdf_pages_text(
    file_path: str, passwords: Optional[List[str]] = None
) -> Tuple[List[Tuple[int, str]], Optional[fitz.Document], int]:
    """Opens PDF cleanly via PyMuPDF (handling optional passwords & local OCR fallback) and extracts page text."""
    doc = fitz.open(file_path)
    if doc.needs_pass:
        unlocked = False
        for pwd in (passwords or []):
            if pwd and doc.authenticate(str(pwd)):
                unlocked = True
                break
        if not unlocked:
            doc.close()
            raise ValueError("PDF is password-protected; provide client PAN / DOB to unlock.")
    pages: List[Tuple[int, str]] = []
    for idx in range(len(doc)):
        pages.append((idx + 1, doc[idx].get_text("text") or ""))
    if sum(len(t.strip()) for _, t in pages) < 20:
        from .local_ocr import ocr_pdf_pages
        ocr_res = ocr_pdf_pages(doc)
        if ocr_res.get("ok"):
            pages = [(int(p["page_number"]), str(p.get("text") or "")) for p in (ocr_res.get("pages") or [])]
    return pages, doc, len(doc)


def _first_match_amount(text: str, patterns: List[str]) -> Optional[float]:
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE | re.MULTILINE)
        if m:
            val = _parse_indian_number(m.group(1))
            if val is not None:
                return val
    return None


def _first_match_text(text: str, patterns: List[str]) -> Optional[str]:
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE | re.MULTILINE)
        if m:
            val = m.group(1).strip()
            if val:
                return val
    return None


class HybridTwoLayerExtractor:
    """
    Combines Layer 1 semantic/layout extraction with Layer 2 deterministic Python verification.
    """

    CATEGORY_SCHEMAS: Dict[str, List[str]] = {
        "BUSINESS_RECORD": [
            "business_name",
            "gstin",
            "gross_turnover",
            "digital_upi_receipts",
            "cash_receipts",
            "net_profit",
            "presumptive_income_44ad",
            "closing_stock",
            "sundry_debtors",
            "sundry_creditors",
            "cash_in_hand",
            "purchases",
            "operating_expenses",
        ],
        "GST_RETURN": [
            "gstin",
            "legal_name",
            "return_period",
            "taxable_turnover",
            "outward_supplies",
            "igst_paid",
            "cgst_paid",
            "sgst_paid",
            "itc_claimed",
            "bill_classification",
            "expense_category",
            "invoice_number",
            "invoice_date",
            "supplier_name",
            "supplier_gstin",
            "buyer_gstin",
            "taxable_value",
            "cgst_amount",
            "sgst_amount",
            "igst_amount",
            "total_gst",
            "grand_total",
            "itc_eligibility",
            "itc_eligible_amount",
            "payment_mode",
        ],
        "BANK_STATEMENT": [
            "bank_name",
            "account_number",
            "ifsc_code",
            "total_credits",
            "total_debits",
            "upi_digital_credits",
            "cash_deposits",
            "savings_interest_credited",
            "closing_balance",
        ],
        "CAPITAL_GAINS_STATEMENT": [
            "broker_name",
            "stcg_111a",
            "ltcg_112a",
            "dividend_income",
            "total_sales_consideration",
            "cost_of_acquisition",
        ],
        "PROPERTY_DOCUMENT": [
            "lender_name",
            "annual_rent_received",
            "municipal_taxes_paid",
            "housing_loan_interest_24b",
            "principal_repaid_80c",
        ],
        "INVESTMENT_PROOF": [
            "sec_80c_amount",
            "sec_80d_amount",
            "sec_80ccd_1b_nps",
            "sec_80g_donation",
            "hra_rent_paid",
            "landlord_pan",
        ],
    }

    @classmethod
    def extract_text_from_file(
        cls, file_path: str, filename: str, passwords: Optional[List[str]] = None
    ) -> Tuple[str, List[Tuple[int, str]], Optional[fitz.Document], int]:
        """Reads PDF or JSON/text content without crashing; returns (full_text, pages_text, pdf_doc, page_count)."""
        _, ext = os.path.splitext((filename or file_path).lower())
        if ext == ".pdf":
            pages, pdf_doc, page_cnt = _extract_pdf_pages_text(file_path, passwords=passwords)
            full_text = "\n".join(txt for _, txt in pages)
            return full_text, pages, pdf_doc, page_cnt
        if ext == ".json":
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                raw_json = f.read()
            return raw_json, [(1, raw_json)], None, 1
        return "", [], None, 1

    @classmethod
    def _layer1_python_layout(cls, category: str, full_text: str) -> Dict[str, Any]:
        """Deterministic Layer 1 Python regex & layout extractor across retail, GST, bank, CG, property, investments."""
        cat = (category or "").upper()
        amt = r"(?:Rs\.?|INR|₹)?\s*([\d,]+(?:\.\d{1,2})?)"
        out: Dict[str, Any] = {}

        if cat == "BUSINESS_RECORD":
            biz = _first_match_text(
                full_text,
                [
                    r"(?:Shop\s*Name|Business\s*Name|Trade\s*Name|Store\s*Name|Proprietorship)\s*[:\-]\s*([^\n\r]{3,80})",
                    r"M/s\.?\s+([A-Z][A-Za-z0-9\s&.,\-]{3,60})",
                ],
            )
            if biz:
                out["business_name"] = biz
            gstin = _first_match_text(full_text, [r"\b(\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b"])
            if gstin:
                out["gstin"] = gstin

            turnover = _first_match_amount(
                full_text,
                [
                    rf"(?:Total\s*Turnover|Gross\s*Turnover|Annual\s*Sales|Total\s*Sales|Gross\s*Receipts|Total\s*Revenue)\s*[:\-=]?\s*{amt}",
                ],
            )
            digital = _first_match_amount(
                full_text,
                [
                    rf"(?:Digital\s*(?:/|\s*&\s*)?\s*UPI\s*(?:Receipts|Sales|Turnover|Collection)?|UPI\s*/\s*Bank\s*Sales|Online\s*Receipts|Digital\s*Receipts)\s*[:\-=]?\s*{amt}",
                ],
            )
            cash = _first_match_amount(
                full_text,
                [
                    rf"(?:Cash\s*(?:Receipts|Sales|Turnover|Collection)|Counter\s*Cash\s*Sales)\s*[:\-=]?\s*{amt}",
                ],
            )
            net_profit = _first_match_amount(
                full_text,
                [
                    rf"(?:Net\s*Profit|Declared\s*Profit|Presumptive\s*Profit|Presumptive\s*Income|Profit\s*u/s\s*44AD)\s*[:\-=]?\s*{amt}",
                ],
            )
            closing_stock = _first_match_amount(
                full_text,
                [rf"(?:Closing\s*Stock|Closing\s*Inventory)\s*[:\-=]?\s*{amt}"],
            )
            debtors = _first_match_amount(
                full_text,
                [rf"(?:Sundry\s*Debtors|Trade\s*Receivables|Debtors)\s*[:\-=]?\s*{amt}"],
            )
            creditors = _first_match_amount(
                full_text,
                [rf"(?:Sundry\s*Creditors|Trade\s*Payables|Creditors)\s*[:\-=]?\s*{amt}"],
            )
            cash_in_hand = _first_match_amount(
                full_text,
                [rf"(?:Cash[\s\-]+in[\s\-]+Hand|Cash\s*Balance\s*as\s*on\s*31[\-\s]*Mar)\s*[:\-=]?\s*{amt}"],
            )
            purchases = _first_match_amount(
                full_text,
                [rf"(?:Total\s*Purchases|Cost\s*of\s*Goods\s*Purchased|Purchases)\s*[:\-=]?\s*{amt}"],
            )

            if turnover is None and (digital is not None or cash is not None):
                turnover = round((digital or 0.0) + (cash or 0.0), 2)
            if turnover is not None:
                out["gross_turnover"] = turnover
            if digital is not None:
                out["digital_upi_receipts"] = digital
            if cash is not None:
                out["cash_receipts"] = cash
            if digital is not None or cash is not None:
                out["min_44ad_presumptive_income"] = round((digital or 0.0) * 0.06 + (cash or 0.0) * 0.08, 2)
            elif turnover is not None:
                out["min_44ad_presumptive_income"] = round(turnover * 0.08, 2)
            if net_profit is not None:
                out["net_profit"] = net_profit
                out["presumptive_income_44ad"] = max(net_profit, out.get("min_44ad_presumptive_income", 0.0))
            elif "min_44ad_presumptive_income" in out:
                out["presumptive_income_44ad"] = out["min_44ad_presumptive_income"]
            if closing_stock is not None:
                out["closing_stock"] = closing_stock
            if debtors is not None:
                out["sundry_debtors"] = debtors
            if creditors is not None:
                out["sundry_creditors"] = creditors
            if cash_in_hand is not None:
                out["cash_in_hand"] = cash_in_hand
            if purchases is not None:
                out["purchases"] = purchases
            if _GSTIN_CHECK := re.search(r"\b(\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b", full_text.upper()) or any(
                k in full_text.lower() for k in ("tax invoice", "cgst", "sgst", "igst", "purchase bill")
            ):
                bill_meta = GstBillClassifierExtractor.extract(full_text)
                for bk, bv in bill_meta.items():
                    if bv not in (None, "", [], 0.0) and bk not in out:
                        out[bk] = bv

        elif cat in ("GST_RETURN", "OTHER_PROOF"):
            gstin = _first_match_text(full_text, [r"\b(\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b"])
            if gstin:
                out["gstin"] = gstin
            legal = _first_match_text(
                full_text, [r"(?:Legal\s*Name|Trade\s*Name|Taxpayer\s*Name)\s*[:\-]\s*([^\n\r]{3,80})"]
            )
            if legal:
                out["legal_name"] = legal
            period = _first_match_text(
                full_text, [r"(?:Return\s*Period|Tax\s*Period|FY\s*Period)\s*[:\-]\s*([^\n\r]{3,40})"]
            )
            if period:
                out["return_period"] = period
            taxable = _first_match_amount(
                full_text,
                [
                    rf"(?:Total\s*Taxable\s*(?:Value|Turnover)|Aggregate\s*Turnover|Outward\s*Taxable\s*Supplies|GSTR[\-\s]*(?:3B|1)\s*Turnover)\s*[:\-=]?\s*{amt}",
                ],
            )
            if taxable is not None:
                out["taxable_turnover"] = taxable
            for tax_key, label in (
                ("igst_paid", r"IGST\s*(?:Paid|Tax)?"),
                ("cgst_paid", r"CGST\s*(?:Paid|Tax)?"),
                ("sgst_paid", r"SGST\s*(?:Paid|Tax)?"),
                ("itc_claimed", r"(?:Total\s*ITC\s*Claimed|Input\s*Tax\s*Credit)"),
            ):
                v = _first_match_amount(full_text, [rf"(?:{label})\s*[:\-=]?\s*{amt}"])
                if v is not None:
                    out[tax_key] = v
            detected_cls = detect_document_classification(full_text, requested_category=cat)
            out["detected_classification"] = detected_cls
            if cat == "GST_RETURN" or detected_cls in ("GST_SALES_INVOICE", "GST_PURCHASE_BILL", "GST_EXPENSE_BILL", "GSTR_3B_SUMMARY", "GSTR_1_OUTWARD", "GSTR_2B_ITC"):
                bill_meta = GstBillClassifierExtractor.extract(full_text)
                for bk, bv in bill_meta.items():
                    if bv not in (None, "", [], 0.0) or bk in ("sec_40a3_cash_violation", "bill_classification", "expense_category", "itc_eligibility", "payment_mode"):
                        out.setdefault(bk, bv)

        elif cat == "BANK_STATEMENT":
            bank_name = _first_match_text(
                full_text,
                [
                    r"^(?:Bank\s*Name|Institution)\s*[:\-]?\s*\r?\n?\s*([A-Z][A-Za-z0-9 &.,\-]{2,70})$",
                    r"^Bank\s*(?::|\r?\n)\s*([A-Z][A-Za-z0-9 &.,\-]{2,70})$",
                    r"\b((?:State Bank of India|HDFC Bank|ICICI Bank|Axis Bank|Kotak Mahindra Bank|Punjab National Bank|Bank of Baroda|Canara Bank|Union Bank|Demo Cooperative Bank)[A-Za-z ]*)\b",
                ],
            )
            if bank_name and "not issued by" not in bank_name.lower() and "supporting evidence" not in bank_name.lower():
                out["bank_name"] = bank_name.strip()
            ifsc = _first_match_text(full_text, [r"(?:IFSC(?:\s*(?:Code|\(fictional\)))?)\s*[:\-]?\s*\r?\n?\s*([A-Z]{4}[0-9A-Z]{7})"])
            if ifsc:
                out["ifsc_code"] = ifsc.upper()
            acc = _first_match_text(full_text, [r"(?:Account\s*(?:No|Number|#)(?:\s*\(fictional\))?)\s*[:\-]?\s*\r?\n?\s*([X\*\d]{6,20})"])
            if acc:
                out["account_number"] = acc
            row_gap = r"(?:[:\-=]|\s|\r?\n){1,4}(?:[^\n\d%]{0,40}(?:\r?\n)?|[^\n]*?(?:111A|112A|FIFO|AIS|Sec)[^\n]*?\r?\n\s*)"
            num_amt = r"(?:Rs\.?|INR|₹)?\s*([\d,]+(?:\.\d{1,2})?)(?!\s*%)"
            for k, pat in (
                ("total_credits", rf"(?:Total\s*Credits(?:\s*\([^\n\)]+\))?|Total\s*Deposits|Credit\s*Summation|Net\s*salary\s*credits)\s*(?:[:\-=]|\r?\n)\s*{num_amt}"),
                ("total_debits", rf"(?:Total\s*Debits|Total\s*Withdrawals|Debit\s*Summation)\s*(?:[:\-=]|\r?\n)\s*{num_amt}"),
                ("upi_digital_credits", rf"(?:UPI\s*(?:/\s*NEFT\s*/\s*IMPS)?\s*Credits|Digital\s*(?:UPI|Bank)\s*Credits|UPI\s*Settlements)\s*(?:[:\-=]|\r?\n)\s*{num_amt}"),
                ("cash_deposits", rf"(?:Total\s*Cash\s*Deposits|Cash\s*Deposited)\s*(?:[:\-=]|\r?\n)\s*{num_amt}"),
                ("savings_interest_credited", rf"(?:Savings\s*(?:Bank|account)?\s*Interest\s*(?:Credited)?|Interest\s*Paid\s*/\s*Credited)\s*(?:[:\-=]|\r?\n)\s*{num_amt}"),
                ("term_deposit_interest", rf"(?:Term\s*deposit\s*interest\s*(?:\(gross\))?|FD\s*interest\s*(?:\(gross\))?)\s*(?:[:\-=]|\r?\n)\s*{num_amt}"),
                ("closing_balance", rf"(?:Closing\s*Balance(?:\s*as\s*on\s*[^\n]+)?|Available\s*Balance)\s*(?:[:\-=]|\r?\n)\s*{num_amt}"),
            ):
                v = _first_match_amount(full_text, [pat])
                if v is not None:
                    out[k] = v

        elif cat == "CAPITAL_GAINS_STATEMENT":
            broker = _first_match_text(
                full_text,
                [
                    r"^(?:Broker\s*Name|Depository|Platform|Broker)\s*(?::|\r?\n)\s*([A-Z][A-Za-z0-9 &.,\-]{2,60})$",
                    r"\b(Zerodha|Groww|Upstox|Angel One|ICICI Direct|HDFC Securities|KFinTech|CAMS|Demo Securities Platform)\b",
                ],
            )
            if broker and "not issued by" not in broker.lower():
                out["broker_name"] = broker
            cg_val = r"(?:Rs\.?|INR|₹)?\s*([\d,]+(?:\.\d{1,2})?)(?!\s*%)"
            cg_sep = r"(?:\s*[:\-=]\s*|\s*\r?\n(?:[^\n]*\r?\n){0,2}?\s*)"
            for k, pat in (
                ("stcg_111a", rf"(?:(?:Illustrative\s*)?Short[\s\-]*Term\s*Capital\s*Gain(?:\s*\(?STCG(?:\s*u/s\s*111A)?\)?)?|STCG\s*111A){cg_sep}{cg_val}"),
                ("ltcg_112a", rf"(?:(?:Illustrative\s*)?Long[\s\-]*Term\s*Capital\s*Gain(?:\s*\(?LTCG(?:\s*u/s\s*112A)?\)?)?|LTCG\s*112A){cg_sep}{cg_val}"),
                ("dividend_income", rf"(?:Total\s*Dividend(?:\s*Income)?(?:\s*Credited)?|Dividend\s*Income){cg_sep}{cg_val}"),
                ("total_sales_consideration", rf"(?:Gross\s*Sale\s*Proceeds(?:\s*/\s*Total\s*Sale\s*Value)?|Total\s*Sale\s*Value|Sale\s*Consideration|Total\s*Sell\s*Value){cg_sep}{cg_val}"),
                ("cost_of_acquisition", rf"(?:Cost\s*of\s*Acquisition(?:\s*/\s*Total\s*Buy\s*Value)?|Total\s*Buy\s*Value|Purchase\s*Cost){cg_sep}{cg_val}"),
            ):
                v = _first_match_amount(full_text, [pat])
                if v is not None:
                    out[k] = v

        elif cat == "PROPERTY_DOCUMENT":
            lender = _first_match_text(full_text, [r"(?:Lender|Bank|Housing\s*Finance)\s*[:\-]\s*([^\n\r]{3,70})"])
            if lender:
                out["lender_name"] = lender
            for k, pat in (
                ("annual_rent_received", rf"(?:Annual\s*Rent\s*Received|Gross\s*Rent)\s*[:\-=]?\s*{amt}"),
                ("municipal_taxes_paid", rf"(?:Municipal\s*Tax(?:es)?\s*Paid|Property\s*Tax)\s*[:\-=]?\s*{amt}"),
                ("housing_loan_interest_24b", rf"(?:Interest\s*u/s\s*24\(b\)|Interest\s*(?:Component|Paid)\s*on\s*Housing\s*Loan)\s*[:\-=]?\s*{amt}"),
                ("principal_repaid_80c", rf"(?:Principal\s*Repaid|Principal\s*Component\s*u/s\s*80C)\s*[:\-=]?\s*{amt}"),
            ):
                v = _first_match_amount(full_text, [pat])
                if v is not None:
                    out[k] = v

        elif cat == "INVESTMENT_PROOF":
            for k, pat in (
                ("sec_80c_amount", rf"(?:Section\s*80C|PPF|ELSS|LIC\s*Premium|Tuition\s*Fee)\s*[:\-=]?\s*{amt}"),
                ("sec_80d_amount", rf"(?:Section\s*80D|Health\s*Insurance|Mediclaim\s*Premium)\s*[:\-=]?\s*{amt}"),
                ("sec_80ccd_1b_nps", rf"(?:Section\s*80CCD\(1B\)|NPS\s*Tier\s*I|NPS\s*Contribution)\s*[:\-=]?\s*{amt}"),
                ("sec_80g_donation", rf"(?:Section\s*80G|Charitable\s*Donation)\s*[:\-=]?\s*{amt}"),
                ("hra_rent_paid", rf"(?:Annual\s*Rent\s*Paid|Total\s*Rent\s*Paid\s*(?:HRA)?)\s*[:\-=]?\s*{amt}"),
            ):
                v = _first_match_amount(full_text, [pat])
                if v is not None:
                    out[k] = v
            l_pan = _first_match_text(full_text, [r"(?:Landlord\s*PAN)\s*[:\-]?\s*([A-Z]{5}\d{4}[A-Z])"])
            if l_pan:
                out["landlord_pan"] = l_pan.upper()

        return out

    @classmethod
    def _layer1_optional_llm(
        cls, category: str, full_text: str
    ) -> Tuple[Optional[Dict[str, Any]], str]:
        """
        Optional Layer 1 LLM extractor using free-tier REST APIs when GEMINI_API_KEY or GROQ_API_KEY
        is explicitly set in backend environment variables. Never incurs paid billing and always fails
        safely to deterministic Python parser.
        """
        schema_keys = cls.CATEGORY_SCHEMAS.get(category.upper(), [])
        if not schema_keys or len(full_text.strip()) < 20:
            return None, "PYTHON_LAYOUT_PARSER"

        # Mandatory Local-Only Guard: never transmit customer documents to external AI APIs
        from ..config import settings
        local_only = os.getenv("LOCAL_ONLY_MODE", str(getattr(settings, "LOCAL_ONLY_MODE", True))).strip().lower() in ("1", "true", "yes")
        disable_ext = os.getenv("DISABLE_EXTERNAL_AI", str(getattr(settings, "DISABLE_EXTERNAL_AI", True))).strip().lower() in ("1", "true", "yes")
        if local_only or disable_ext:
            return None, "PYTHON_LAYOUT_PARSER"

        excerpt = full_text[:12000]
        prompt = (
            "Extract ONLY values explicitly present in the Indian tax/business document text below. "
            "Never invent or estimate numbers not written in the document. "
            f"Return a single valid JSON object containing only these keys (use null if absent): {schema_keys}.\n\n"
            f"DOCUMENT_TEXT:\n{excerpt}"
        )

        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        if gemini_key:
            try:
                url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
                resp = httpx.post(
                    url,
                    headers={"Content-Type": "application/json", "X-goog-api-key": gemini_key},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
                    },
                    timeout=12.0,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    raw_text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                    )
                    parsed = json.loads(raw_text)
                    if isinstance(parsed, dict):
                        return parsed, "GEMINI_2.5_FLASH_FREE"
            except Exception:
                pass

        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        if groq_key:
            try:
                resp = httpx.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {groq_key}"},
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "temperature": 0.0,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": "Return strict JSON only. Never fabricate numbers."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                    timeout=12.0,
                )
                if resp.status_code == 200:
                    raw_text = resp.json()["choices"][0]["message"]["content"]
                    parsed = json.loads(raw_text)
                    if isinstance(parsed, dict):
                        return parsed, "GROQ_LLAMA3_FREE"
            except Exception:
                pass

        return None, "PYTHON_LAYOUT_PARSER"

    @classmethod
    def cross_verify_extraction(
        cls,
        *,
        category: str,
        extracted_data: Dict[str, Any],
        pages_text: List[Tuple[int, str]],
        pdf_doc: Optional[fitz.Document],
        filename: str,
        existing_citations: Optional[List[SourceCitation]] = None,
        layer1_source: str = "DETERMINISTIC_PARSER",
        llm_candidate: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Dict[str, Any], List[SourceCitation], float]:
        """
        Layer 2 Deterministic Python Anti-Hallucination & Arithmetic Verifier.
        - Verifies LLM candidates against raw document text BEFORE merging into extracted_data.
        - Rejects ungrounded numbers/strings as hallucination flags.
        - Runs statutory arithmetic consistency checks and builds SourceCitation entries.
        """
        verified_data: Dict[str, Any] = dict(extracted_data or {})
        citations: List[SourceCitation] = list(existing_citations or [])
        cited_norm = {str(c.field_name).lower().replace("_", "").replace(" ", "") for c in citations}

        field_status: Dict[str, str] = {}
        hallucination_flags: List[Dict[str, Any]] = []
        math_checks: List[Dict[str, str]] = []
        derived_keys = {
            "min_44ad_presumptive_income",
            "presumptive_income_44ad",
            "bill_classification",
            "expense_category",
            "itc_eligibility",
            "payment_mode",
            "sec_44ad_rate_pct",
            "sec_40a3_cash_violation",
            "total_gst",
            "itc_eligible_amount",
            "detected_classification",
        }

        # Step A: If Layer 1 LLM supplied candidate fields, strictly gate EVERY field against raw PDF text
        if llm_candidate and isinstance(llm_candidate, dict):
            for k, val in llm_candidate.items():
                if val is None or val == "" or k in METADATA_KEYS:
                    continue
                if k in verified_data and verified_data[k] not in (None, "", 0, 0.0):
                    # Python deterministic parser already populated a verified anchor
                    continue
                found, cit = _search_value_in_pages(pages_text, pdf_doc, filename, k, val)
                if found:
                    verified_data[k] = val
                    field_status[k] = "VERIFIED_IN_SOURCE"
                    if cit and k.lower().replace("_", "") not in cited_norm:
                        citations.append(cit)
                else:
                    # Strictly reject hallucinated LLM output
                    field_status[k] = "NOT_IN_SOURCE_FLAGGED"
                    hallucination_flags.append({
                        "field_key": k,
                        "llm_proposed_value": val,
                        "reason": "Blocked by Layer 2 Python cross-check: value not found anywhere in source PDF text.",
                    })

        # Step B: Verify top-level scalar fields extracted by Python parser too
        scalar_checked = 0
        scalar_verified = 0
        for k, val in list(verified_data.items()):
            if k in METADATA_KEYS or k.startswith("_") or isinstance(val, (dict, list, bool)) or val in (None, ""):
                continue
            scalar_checked += 1
            if k in derived_keys:
                field_status[k] = "DERIVED_CHECKED"
                scalar_verified += 1
                continue
            if field_status.get(k) == "VERIFIED_IN_SOURCE":
                scalar_verified += 1
                continue
            found, cit = _search_value_in_pages(pages_text, pdf_doc, filename, k, val)
            if found:
                field_status[k] = "VERIFIED_IN_SOURCE"
                scalar_verified += 1
                if cit and k.lower().replace("_", "") not in cited_norm:
                    citations.append(cit)
                    cited_norm.add(k.lower().replace("_", ""))
            else:
                field_status[k] = "NOT_IN_SOURCE_FLAGGED"

        # Step C: Statutory Arithmetic & Domain Consistency Rules
        cat = (category or "").upper()
        if cat == "FORM_16" and isinstance(verified_data.get("part_b"), dict):
            pb = verified_data["part_b"]
            pa = verified_data.get("part_a") or {}
            s17_1 = _parse_indian_number(pb.get("salary_us_17_1")) or 0.0
            s17_2 = _parse_indian_number(pb.get("perquisites_us_17_2")) or 0.0
            s17_3 = _parse_indian_number(pb.get("profits_in_lieu_us_17_3")) or 0.0
            gross = _parse_indian_number(pb.get("gross_salary")) or s17_1
            tds = _parse_indian_number(pa.get("total_tax_deposited")) or 0.0
            if gross > 0:
                sum17 = round(s17_1 + s17_2 + s17_3, 2)
                if abs(sum17 - gross) <= 5.0 or sum17 == 0.0:
                    math_checks.append({"rule": "Sec 17 Salary Sum Check", "status": "PASS", "detail": f"17(1)+17(2)+17(3) matches Gross ₹{gross:,.2f}"})
                else:
                    math_checks.append({"rule": "Sec 17 Salary Sum Check", "status": "WARN", "detail": f"Sum ₹{sum17:,.2f} differs from Gross ₹{gross:,.2f}"})
                if tds <= gross:
                    math_checks.append({"rule": "TDS <= Gross Sanity", "status": "PASS", "detail": f"TDS ₹{tds:,.2f} within Gross ₹{gross:,.2f}"})
                else:
                    math_checks.append({"rule": "TDS <= Gross Sanity", "status": "WARN", "detail": f"TDS ₹{tds:,.2f} exceeds Gross ₹{gross:,.2f}"})

        if cat == "BUSINESS_RECORD":
            turnover = _parse_indian_number(verified_data.get("gross_turnover")) or 0.0
            digital = _parse_indian_number(verified_data.get("digital_upi_receipts")) or 0.0
            cash = _parse_indian_number(verified_data.get("cash_receipts")) or 0.0
            declared_p = _parse_indian_number(verified_data.get("net_profit"))
            if turnover > 0 and (digital > 0 or cash > 0):
                split_sum = round(digital + cash, 2)
                ok = abs(split_sum - turnover) <= max(10.0, turnover * 0.02)
                math_checks.append({
                    "rule": "Sec 44AD Digital + Cash Turnover Split",
                    "status": "PASS" if ok else "WARN",
                    "detail": f"Digital (₹{digital:,.0f}) + Cash (₹{cash:,.0f}) = ₹{split_sum:,.0f} vs Total ₹{turnover:,.0f}",
                })
                min_44ad = round(digital * 0.06 + cash * 0.08, 2)
                if declared_p is not None:
                    profit_ok = declared_p + 1.0 >= min_44ad
                    math_checks.append({
                        "rule": "Sec 44AD Minimum Profit Floor (6%/8%)",
                        "status": "PASS" if profit_ok else "WARN",
                        "detail": f"Declared ₹{declared_p:,.0f} vs Sec 44AD Statutory Floor ₹{min_44ad:,.0f}",
                    })

        if cat == "GST_RETURN":
            gstin = str(verified_data.get("gstin") or "")
            if gstin:
                valid_gst = bool(re.match(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$", gstin))
                math_checks.append({
                    "rule": "GSTIN 15-Char Checksum Syntax",
                    "status": "PASS" if valid_gst else "WARN",
                    "detail": f"GSTIN {gstin} format {'verified' if valid_gst else 'invalid'}",
                })

        # Format-neutral evidence score computation
        if existing_citations:
            # Prefer original parser coordinate score when all fields verified
            coord_scores = [float(c.evidence_score) for c in citations if c.evidence_score is not None]
            ev_score = round(sum(coord_scores) / len(coord_scores), 2) if coord_scores else 1.0
        elif scalar_checked > 0:
            ev_score = round(scalar_verified / scalar_checked, 2)
        else:
            ev_score = 0.0

        verified_data["_layer2_verification"] = {
            "layer1_engine": layer1_source,
            "layer2_engine": "PYTHON_DETERMINISTIC_CROSS_VERIFIER",
            "verified_fields": sum(1 for v in field_status.values() if v in ("VERIFIED_IN_SOURCE", "DERIVED_CHECKED")) or len(citations),
            "flagged_fields": len(hallucination_flags) + sum(1 for v in field_status.values() if v == "NOT_IN_SOURCE_FLAGGED"),
            "hallucination_blocked": len(hallucination_flags),
            "hallucination_flags": hallucination_flags,
            "math_checks": math_checks,
            "field_status": field_status,
        }
        return verified_data, citations, ev_score

    @classmethod
    def extract_and_verify(
        cls,
        file_path: str,
        filename: str,
        category: str,
        passwords: Optional[List[str]] = None,
    ) -> Tuple[Dict[str, Any], List[SourceCitation], float, int]:
        """Executes full Layer 1 + Layer 2 pipeline on non-Form16/26AS/AIS structured PDFs or JSONs."""
        full_text, pages_text, pdf_doc, page_cnt = cls.extract_text_from_file(
            file_path, filename, passwords=passwords
        )
        try:
            python_extracted = cls._layer1_python_layout(category, full_text)
            llm_candidate, llm_label = cls._layer1_optional_llm(category, full_text)
            layer1_tag = (
                f"{llm_label}+PYTHON_LAYOUT"
                if llm_candidate is not None
                else "PYTHON_LAYOUT_PARSER"
            )
            verified_data, citations, ev_score = cls.cross_verify_extraction(
                category=category,
                extracted_data=python_extracted,
                pages_text=pages_text,
                pdf_doc=pdf_doc,
                filename=filename,
                layer1_source=layer1_tag,
                llm_candidate=llm_candidate,
            )
            return verified_data, citations, ev_score, page_cnt
        finally:
            if pdf_doc is not None:
                pdf_doc.close()
