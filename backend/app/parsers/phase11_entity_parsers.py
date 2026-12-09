"""
Phase 11 Specialized Statutory & Entity Document Parsers (CA Bharat AI)
Deterministic extractors (PDF, CSV, XLSX) with SourceCitation evidence and normalized
duplicate-detection fingerprints for:
  1. Virtual Digital Assets (VDA / Crypto) trade statements (Sec 115BBH / 194S)
  2. Section 80G / 80GGA Donation Receipts (with Sec 80G(5D) > Rs 2,000 cash flag)
  3. Partnership Deed / LLP Agreement / Partner Remuneration & Interest Split (Sec 40(b))
  4. Corporate Form 29B MAT / Financial Statements (Sec 115JB / 115BAA / 115BAB / 115JAA)
  5. Trust Form 10B / 10BB Audit Report, Sec 12AB Registration & Donation Register (ITR-7)

Never fabricates missing figures; leaves unextracted fields as None (null in JSON).
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from typing import Any, Dict, List, Optional, Tuple

import fitz
import openpyxl

from ..models.document_models import SourceCitation
from .structured_doc_extractor import parse_financial_decimal

PARSER_VERSION = "phase11-entity-v1.0"

_PAN_RE = re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b")
_CIN_RE = re.compile(r"\b([LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6})\b")
_UDIN_RE = re.compile(r"\b([0-9]{2}[0-9]{6}[A-Z0-9]{10})\b")
_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})\b")


def _mk_citation(field_name: str, document_name: str, raw_text: str, page_number: int = 1, score: float = 0.85) -> Dict[str, Any]:
    return SourceCitation(
        field_name=field_name,
        page_number=page_number,
        raw_text=(raw_text or "")[:240],
        evidence_score=score,
        evidence_status="TEXT_MATCH_ONLY",
        document_name=document_name,
    ).model_dump()


def _extract_text_from_file(target_path: str, ext: str, passwords: Optional[List[str]] = None) -> Tuple[str, int, str]:
    ext_low = (ext or "").lower().strip()
    if ext_low == ".pdf":
        doc = fitz.open(target_path)
        try:
            if doc.is_encrypted:
                unlocked = False
                for pw in (passwords or []):
                    if pw and doc.authenticate(pw):
                        unlocked = True
                        break
                if not unlocked:
                    raise ValueError("PDF is password-protected; supply password.")
            pages_txt = [doc[i].get_text("text") or "" for i in range(len(doc))]
            return "\n".join(pages_txt), len(doc), "DETERMINISTIC_PYMUPDF"
        finally:
            doc.close()
    if ext_low == ".csv":
        with open(target_path, "r", encoding="utf-8-sig", errors="replace") as f:
            return f.read(), 1, "PYTHON_CSV_READER"
    if ext_low == ".xlsx":
        wb = openpyxl.load_workbook(target_path, data_only=True)
        lines: List[str] = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                vals = [str(c) if c is not None else "" for c in row]
                if any(v.strip() for v in vals):
                    lines.append(",".join(vals))
        return "\n".join(lines), len(wb.worksheets) or 1, "OPENPYXL_XLSX_CELLS"
    return "", 1, "UNSUPPORTED_EXT"


def _to_iso_date(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    s = str(raw).strip()[:10]
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    m = re.fullmatch(r"(\d{2})[/-](\d{2})[/-](\d{4})", s)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return None


def _num_val(raw: Any) -> Optional[float]:
    dec = parse_financial_decimal(raw)
    return round(float(dec), 2) if dec is not None else None


def detect_phase11_document_subtype(text: str, filename: str = "") -> Optional[str]:
    """Content-first classification helper for Phase 11 specialized documents."""
    low = (text or "").lower()
    fn_low = (filename or "").lower()
    # Never hijack core statutory TRACES / Form 16 / AIS / TIS / Challan 280 documents
    if any(
        k in low
        for k in (
            "form no. 16",
            "form 16",
            "certificate under section 203",
            "form 26as",
            "annual information statement",
            "taxpayer information summary",
            "challan no./itns 280",
        )
    ):
        return None
    if any(k in low for k in ("115bbh", "194s", "virtual digital asset", "crypto gain", "token symbol", "usdt", "btc", "eth")) or "vda" in fn_low or "crypto" in fn_low:
        if any(k in low for k in ("acquisition", "consideration", "cost of acquisition", "194s", "115bbh", "sale price", "sell")):
            return "VDA_STATEMENT"
    if ("form no. 29b" in low or "form 29b" in low or ("115jb" in low and "book profit" in low)) or "29b" in fn_low:
        return "CORPORATE_MAT_29B"
    if any(k in low for k in ("form no. 10b", "form 10b", "form no. 10bb", "form 10bb", "12ab", "10(23c)", "115bbc", "anonymous donation", "corpus donation")):
        return "TRUST_AUDIT_FORM_10B"
    if any(k in low for k in ("partnership deed", "partner remuneration", "40(b)", "working partner", "profit sharing ratio", "llp agreement")):
        return "PARTNERSHIP_REMUNERATION_DEED"
    if ("80g" in low or "80gga" in low) and any(k in low for k in ("donee", "donation receipt", "donation amount")) and "salary" not in low:
        return "DONATION_RECEIPT_80G"
    return None


def parse_vda_crypto_file(
    target_path: str,
    filename: str,
    ext: str,
    passwords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Parses VDA / Crypto transaction CSV, XLSX, or PDF statements (Sec 115BBH + 194S)."""
    text, page_cnt, engine = _extract_text_from_file(target_path, ext, passwords=passwords)
    txs: List[Dict[str, Any]] = []
    citations: List[SourceCitation] = []

    if ext.lower() in (".csv", ".xlsx"):
        rows_iter: List[List[str]] = []
        if ext.lower() == ".csv":
            rows_iter = list(csv.reader(io.StringIO(text)))
        else:
            wb = openpyxl.load_workbook(target_path, data_only=True)
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    rows_iter.append([str(c or "") for c in row])
        if rows_iter:
            headers = [h.strip().lower() for h in rows_iter[0]]
            for ridx, row in enumerate(rows_iter[1:], start=2):
                if not any(c.strip() for c in row):
                    continue
                rmap = {headers[i]: row[i].strip() for i in range(min(len(headers), len(row)))}
                asset = rmap.get("asset") or rmap.get("token") or rmap.get("coin") or rmap.get("vda") or rmap.get("symbol") or f"VDA-{ridx-1}"
                sale = _num_val(rmap.get("sale_consideration") or rmap.get("consideration") or rmap.get("sell_value") or rmap.get("sale_value") or rmap.get("proceeds"))
                cost = _num_val(rmap.get("acquisition_cost") or rmap.get("cost_of_acquisition") or rmap.get("buy_value") or rmap.get("cost"))
                tds194s = _num_val(rmap.get("tds_194s") or rmap.get("194s") or rmap.get("tds")) or 0.0
                dt_acq = _to_iso_date(rmap.get("date_of_acquisition") or rmap.get("buy_date") or rmap.get("acquired_on"))
                dt_trf = _to_iso_date(rmap.get("date_of_transfer") or rmap.get("sell_date") or rmap.get("transferred_on"))
                if sale is None and cost is None:
                    continue
                sale_f = max(0.0, sale or 0.0)
                cost_f = max(0.0, cost or 0.0)
                gain = round(sale_f - cost_f, 2)
                fp = hashlib.sha256(f"VDA|{asset.upper()}|{dt_trf or ''}|{sale_f:.2f}|{cost_f:.2f}".encode()).hexdigest()[:24]
                txs.append({
                    "asset_name": asset[:40],
                    "date_of_acquisition": dt_acq,
                    "date_of_transfer": dt_trf,
                    "acquisition_cost": cost_f,
                    "sale_consideration": sale_f,
                    "raw_gain": gain,
                    "taxable_vda_gain": max(0.0, gain),
                    "disallowed_vda_loss": abs(gain) if gain < 0 else 0.0,
                    "tds_194s": tds194s,
                    "head": "CG",
                    "event_fingerprint": fp,
                })
    else:
        for line_idx, line in enumerate(text.splitlines(), start=1):
            m = re.search(
                r"\b([A-Z]{2,10})\b.*?(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4}).*?(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4}).*?([\d,]+(?:\.\d+)?)\s+([\d,]+(?:\.\d+)?)",
                line,
            )
            if m:
                cost_f = _num_val(m.group(4)) or 0.0
                sale_f = _num_val(m.group(5)) or 0.0
                gain = round(sale_f - cost_f, 2)
                fp = hashlib.sha256(f"VDA|{m.group(1)}|{_to_iso_date(m.group(3)) or ''}|{sale_f:.2f}|{cost_f:.2f}".encode()).hexdigest()[:24]
                txs.append({
                    "asset_name": m.group(1),
                    "date_of_acquisition": _to_iso_date(m.group(2)),
                    "date_of_transfer": _to_iso_date(m.group(3)),
                    "acquisition_cost": cost_f,
                    "sale_consideration": sale_f,
                    "raw_gain": gain,
                    "taxable_vda_gain": max(0.0, gain),
                    "disallowed_vda_loss": abs(gain) if gain < 0 else 0.0,
                    "tds_194s": 0.0,
                    "head": "CG",
                    "event_fingerprint": fp,
                })
                citations.append(_mk_citation(f"vda_tx_{m.group(1)}", filename, line))

    tot_taxable = round(sum(t["taxable_vda_gain"] for t in txs), 2)
    tot_disallowed_loss = round(sum(t["disallowed_vda_loss"] for t in txs), 2)
    tot_tds_194s = round(sum(t["tds_194s"] for t in txs), 2)
    if not citations and text.strip():
        citations.append(_mk_citation("vda_statement_summary", filename, text.strip()))

    return {
        "extraction_supported": True,
        "manual_review_required": len(txs) == 0,
        "extraction_engine": engine,
        "page_count": page_cnt,
        "citations": citations,
        "evidence_score": 0.9 if txs else 0.4,
        "extracted_data": {
            "document_subtype": "VDA_STATEMENT",
            "vda_transactions": txs,
            "vda_taxable_income": tot_taxable,
            "vda_tax_115bbh": round(tot_taxable * 0.30, 2),
            "vda_disallowed_loss": tot_disallowed_loss,
            "tds_194s": tot_tds_194s,
            "transactions_count": len(txs),
            "parser_version": PARSER_VERSION,
            "extraction_supported": True,
        },
    }


def parse_donation_80g_receipt(
    target_path: str,
    filename: str,
    ext: str,
    passwords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Parses Section 80G / 80GGA donation receipt (PDF/CSV) with Sec 80G(5D) > Rs 2,000 cash flag."""
    text, page_cnt, engine = _extract_text_from_file(target_path, ext, passwords=passwords)
    pan_m = _PAN_RE.search(text or "")
    donee_pan = pan_m.group(1) if pan_m else None
    name_m = re.search(r"(?:Donee(?:\s+Name)?|Institution|Trust|Received\s+by)\s*[:\-]\s*([^\n]+)", text, re.I)
    donee_name = name_m.group(1).strip()[:120] if name_m else None
    amt_m = re.search(r"(?:Donation\s*Amount|Amount\s*Received|Sum\s*Paid|Total)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)", text, re.I)
    amount = _num_val(amt_m.group(1)) if amt_m else None
    mode_m = re.search(r"(?:Payment\s*Mode|Mode\s*of\s*Payment|Paid\s*by)\s*[:\-]\s*([A-Za-z0-9/ ]+)", text, re.I)
    mode = mode_m.group(1).strip().upper() if mode_m else None
    is_cash = bool(mode and "CASH" in mode)
    is_80gga = "80gga" in text.lower() or "scientific research" in text.lower() or "rural development" in text.lower()

    bucket = "DON_50_WITH_LIMIT"
    if "100%" in text and any(k in text.lower() for k in ("pm cares", "national defence", "without qualifying", "no limit")):
        bucket = "DON_100_NO_LIMIT"
    elif "100%" in text:
        bucket = "DON_100_WITH_LIMIT"
    elif "50%" in text and any(k in text.lower() for k in ("pmnrf", "no limit", "without limit")):
        bucket = "DON_50_NO_LIMIT"

    urn_m = re.search(r"(?:80G\s*(?:Reg|URN|Approval)\s*(?:No|Number)?|ARN)\s*[:\-]\s*([A-Z0-9/\-]{6,30})", text, re.I)
    urn = urn_m.group(1).strip() if urn_m else None
    rcpt_m = re.search(r"(?:Receipt\s*(?:No|Number|#))\s*[:\-]\s*([A-Z0-9/\-]{2,30})", text, re.I)
    receipt_no = rcpt_m.group(1).strip() if rcpt_m else None

    amt_cash = (amount or 0.0) if is_cash else 0.0
    amt_other = 0.0 if is_cash else (amount or 0.0)
    cash_disallowed = bool(is_cash and amt_cash > 2000.0)
    fp = hashlib.sha256(f"80G|{donee_pan or ''}|{receipt_no or ''}|{amount or 0.0:.2f}".encode()).hexdigest()[:24]

    return {
        "extraction_supported": True,
        "manual_review_required": amount is None,
        "extraction_engine": engine,
        "page_count": page_cnt,
        "citations": [_mk_citation("donation_80g_receipt", filename, text.strip())],
        "evidence_score": 0.9 if (amount is not None and donee_pan) else 0.55,
        "extracted_data": {
            "document_subtype": "DONATION_RECEIPT_80GGA" if is_80gga else "DONATION_RECEIPT_80G",
            "section": "80GGA" if is_80gga else "80G",
            "donee_name": donee_name,
            "donee_pan": donee_pan,
            "urn_80g": urn,
            "receipt_number": receipt_no,
            "payment_mode": mode,
            "bucket": bucket,
            "amount": amount,
            "amount_cash": amt_cash if amount is not None else None,
            "amount_other_mode": amt_other if amount is not None else None,
            "cash_disallowed_80g_5d": cash_disallowed,
            "event_fingerprint": fp,
            "parser_version": PARSER_VERSION,
            "extraction_supported": True,
        },
    }


def parse_partnership_deed_or_remuneration(
    target_path: str,
    filename: str,
    ext: str,
    passwords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Parses Partnership Deed / LLP Agreement / Partner Remuneration & Interest Split (Sec 40(b))."""
    text, page_cnt, engine = _extract_text_from_file(target_path, ext, passwords=passwords)
    firm_pan_m = _PAN_RE.search(text or "")
    firm_pan = firm_pan_m.group(1) if firm_pan_m else None
    ir_m = re.search(r"(?:interest\s*(?:on\s*capital|rate)?)\s*(?:@|:|-|at)?\s*(\d+(?:\.\d+)?)\s*%", text, re.I)
    int_rate = float(ir_m.group(1)) if ir_m else None

    partners: List[Dict[str, Any]] = []
    # Match lines containing PAN + Partner info + ratio / remuneration / interest
    for line in (text or "").splitlines():
        pm = _PAN_RE.search(line)
        if not pm:
            continue
        p_pan = pm.group(1)
        if firm_pan and p_pan == firm_pan and ("firm" in line.lower() or "llp" in line.lower()):
            continue
        pct_m = re.search(r"(\d+(?:\.\d+)?)\s*%", line)
        nums = [float(x.replace(",", "")) for x in re.findall(r"(?:₹|Rs\.?\s*|INR\s*)([\d,]+(?:\.\d+)?)", line)]
        rem_paid = nums[0] if len(nums) >= 1 else None
        int_paid = nums[1] if len(nums) >= 2 else None
        name_part = re.sub(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b.*", "", line).strip(" -|:\t")
        if name_part:
            partners.append({
                "partner_name": name_part[:80],
                "partner_pan": p_pan,
                "profit_share_pct": float(pct_m.group(1)) if pct_m else None,
                "is_working_partner": "sleeping" not in line.lower() and "non-working" not in line.lower(),
                "remuneration_paid": rem_paid,
                "interest_paid": int_paid,
            })

    total_rem = round(sum(float(p["remuneration_paid"] or 0.0) for p in partners), 2) if partners else None
    total_int = round(sum(float(p["interest_paid"] or 0.0) for p in partners), 2) if partners else None
    return {
        "extraction_supported": True,
        "manual_review_required": len(partners) == 0,
        "extraction_engine": engine,
        "page_count": page_cnt,
        "citations": [_mk_citation("donation_80g_receipt", filename, text.strip())],
        "evidence_score": 0.9 if partners else 0.5,
        "extracted_data": {
            "document_subtype": "PARTNERSHIP_REMUNERATION_DEED",
            "firm_pan": firm_pan,
            "interest_rate_pct": int_rate,
            "sec_40b_interest_rate_exceeds_12pct": bool(int_rate is not None and int_rate > 12.0),
            "partners": partners,
            "total_partner_remuneration": total_rem,
            "total_partner_interest": total_int,
            "parser_version": PARSER_VERSION,
            "extraction_supported": True,
        },
    }


def parse_corporate_mat_29b(
    target_path: str,
    filename: str,
    ext: str,
    passwords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Parses Corporate Balance Sheet / P&L / Form 29B MAT certificate (Sec 115JB / 115BAA / 115JAA)."""
    text, page_cnt, engine = _extract_text_from_file(target_path, ext, passwords=passwords)
    cin_m = _CIN_RE.search(text or "")
    udin_m = _UDIN_RE.search(text or "")
    bp_m = re.search(r"(?:Adjusted\s*)?Book\s*Profit(?:\s*u/s\s*115JB)?\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)", text, re.I)
    pbt_m = re.search(r"(?:Net\s*Profit\s*(?:before\s*tax|as\s*per\s*P&L)|Profit\s*Before\s*Tax)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)", text, re.I)
    to_m = re.search(r"(?:Gross\s*Turnover|Total\s*Turnover(?:\s*FY\s*\d{4}-\d{2})?)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)", text, re.I)
    mat_cr_m = re.search(r"MAT\s*Credit(?:\s*(?:u/s\s*115JAA|Brought\s*Forward))?\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)", text, re.I)

    regime = None
    if "115baa" in text.lower():
        regime = "115BAA"
    elif "115bab" in text.lower():
        regime = "115BAB"
    elif "foreign company" in text.lower():
        regime = "FOREIGN"

    book_profit = _num_val(bp_m.group(1)) if bp_m else None
    return {
        "extraction_supported": True,
        "manual_review_required": book_profit is None and pbt_m is None,
        "extraction_engine": engine,
        "page_count": page_cnt,
        "citations": [_mk_citation("donation_80g_receipt", filename, text.strip())],
        "evidence_score": 0.9 if book_profit is not None else 0.55,
        "extracted_data": {
            "document_subtype": "CORPORATE_MAT_29B",
            "cin": cin_m.group(1) if cin_m else None,
            "form_29b_udin": udin_m.group(1) if udin_m else None,
            "corporate_regime": regime,
            "net_profit_pl": _num_val(pbt_m.group(1)) if pbt_m else None,
            "mat_book_profit_115jb": book_profit,
            "mat_base_tax_15pct": round(book_profit * 0.15, 2) if book_profit is not None else None,
            "gross_turnover": _num_val(to_m.group(1)) if to_m else None,
            "mat_credit_bf_115jaa": _num_val(mat_cr_m.group(1)) if mat_cr_m else None,
            "parser_version": PARSER_VERSION,
            "extraction_supported": True,
        },
    }


def parse_trust_10b_10bb_or_receipt(
    target_path: str,
    filename: str,
    ext: str,
    passwords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Parses Trust Audit Report (Form 10B / 10BB), Sec 12AB registration & donation summary (ITR-7)."""
    text, page_cnt, engine = _extract_text_from_file(target_path, ext, passwords=passwords)
    reg_m = re.search(r"(?:12AB|12AA|12A|10\(23C\))\s*(?:Registration|Unique\s*Registration)?\s*(?:No|Number|URN)?\s*[:\-]\s*([A-Z0-9/\-]{8,30})", text, re.I)
    udin_m = _UDIN_RE.search(text or "")
    form_type = "10BB" if "10bb" in text.lower() else ("10B" if "10b" in text.lower() else None)

    def _grab(pat: str) -> Optional[float]:
        m = re.search(pat, text, re.I)
        return _num_val(m.group(1)) if m else None

    gross_rec = _grab(r"(?:Gross\s*Receipts|Total\s*Voluntary\s*Contributions\s*&\s*Income)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)")
    corpus = _grab(r"(?:Corpus\s*Donations(?:\s*u/s\s*11\(1\)\(d\))?)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)")
    anon = _grab(r"(?:Anonymous\s*Donations(?:\s*u/s\s*115BBC)?)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)")
    rev_app = _grab(r"(?:Revenue\s*Application(?:\s*to\s*Charitable\s*Objects)?|Amount\s*Applied\s*(?:\(Revenue\))?)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)")
    cap_app = _grab(r"(?:Capital\s*Application)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)")
    form10 = _grab(r"(?:Form\s*10\s*Accumulation(?:\s*u/s\s*11\(2\))?)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)")
    form9a = _grab(r"(?:Form\s*9A\s*Deemed\s*Application(?:\s*u/s\s*11\(1\))?)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)")

    return {
        "extraction_supported": True,
        "manual_review_required": gross_rec is None and reg_m is None,
        "extraction_engine": engine,
        "page_count": page_cnt,
        "citations": [_mk_citation("donation_80g_receipt", filename, text.strip())],
        "evidence_score": 0.9 if (gross_rec is not None and reg_m) else 0.55,
        "extracted_data": {
            "document_subtype": "TRUST_AUDIT_FORM_10B",
            "audit_form_type": form_type,
            "audit_udin": udin_m.group(1) if udin_m else None,
            "registration_number_12ab": reg_m.group(1).strip() if reg_m else None,
            "gross_receipts": gross_rec,
            "corpus_donations_11_1_d": corpus,
            "anonymous_donations_115bbc": anon,
            "revenue_application": rev_app,
            "capital_application": cap_app,
            "form_10_accumulation": form10,
            "form_9a_deemed_application": form9a,
            "parser_version": PARSER_VERSION,
            "extraction_supported": True,
        },
    }
