"""
Real-World Indian Taxpayer Document Parsers (Phase 09 / Daily CA Production Upgrade)
Deterministic parsers for genuine portal & market formats used daily by Indian CAs:
1. Income Tax Portal AIS / TIS JSON (`incometax.gov.in` downloadable JSON)
2. Standalone Challan 280 / e-Pay Tax Receipt (`ITNS 280`) PDFs
3. Broker Capital Gains Statements (Zerodha / Groww / CAMS / KFintech CSV, XLSX, PDF)
"""

from __future__ import annotations

import csv
from datetime import datetime
import json
import re
from typing import Any, Dict, List, Optional, Tuple

import fitz
import openpyxl

from .evidence_builder import PARSER_VERSION, make_field_evidence
from .pdf_utils import open_pdf_with_text_and_ocr, parse_inr_optional


_PAN_RE = re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b")
_TAN_RE = re.compile(r"\b([A-Z]{4}[0-9]{5}[A-Z])\b")
_BSR_RE = re.compile(r"\bBSR\s*(?:Code)?\s*[:\-]?\s*(\d{7})\b", re.IGNORECASE)
_CHALLAN_NO_RE = re.compile(r"\bChallan\s*(?:Serial\s*)?(?:No\.?|Number)\s*[:\-]?\s*(\d{4,6})\b", re.IGNORECASE)


def _norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s or "").strip().lower()).strip("_")


def _safe_num(val: Any) -> Optional[float]:
    return parse_inr_optional(val)


def _find_pdf_bbox(doc: Any, search_str: Optional[str]) -> Tuple[List[float], int, str]:
    if not doc or not search_str:
        return [0.0, 0.0, 0.0, 0.0], 1, "TEXT_MATCH_ONLY"
    needle = str(search_str).strip()
    for p_idx in range(len(doc)):
        try:
            rects = doc[p_idx].search_for(needle)
            if rects:
                r = rects[0]
                return [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)], p_idx + 1, "COORDINATE_VERIFIED"
        except Exception:
            continue
    return [0.0, 0.0, 0.0, 0.0], 1, "TEXT_MATCH_ONLY"


def parse_portal_ais_json(file_path: str, filename: str = "AIS.json") -> Dict[str, Any]:
    """
    Parses authentic Income Tax Portal AIS / TIS JSON exports (`incometax.gov.in`).
    Handles both flat portal sections and nested `ais`/`partB` JSON trees without external APIs.
    """
    with open(file_path, "r", encoding="utf-8-sig") as fh:
        payload = json.load(fh)
    if not isinstance(payload, dict):
        raise ValueError("Portal AIS JSON must be a JSON object.")

    root = payload.get("ais") or payload.get("data") or payload
    meta = root.get("taxpayerInfo") or root.get("header") or root.get("assessee") or root
    pan_raw = str(meta.get("pan") or meta.get("PAN") or meta.get("assesseePan") or "").upper().strip()
    pan_m = _PAN_RE.search(pan_raw)
    pan = pan_m.group(1) if pan_m else None
    ay = str(meta.get("assessmentYear") or meta.get("ay") or root.get("assessmentYear") or "").strip() or None
    fy = str(meta.get("financialYear") or meta.get("fy") or root.get("financialYear") or "").strip() or None

    items: List[Dict[str, Any]] = []
    citations: List[Dict[str, Any]] = []
    field_evidence: List[Dict[str, Any]] = []

    def _classify_code(raw_code: str, desc: str) -> str:
        c = (raw_code or "").upper().strip()
        d = (desc or "").lower()
        if c.startswith("TDS-192") or "salary" in d or "192" in c:
            return "TDS-192"
        if c.startswith("TDS-194A") or "194a" in d:
            return "TDS-194A"
        if c.startswith("TDS-194J") or "194j" in d:
            return "TDS-194J"
        if c.startswith("TDS-194C") or "194c" in d:
            return "TDS-194C"
        if c.startswith("TDS-194H") or "194h" in d:
            return "TDS-194H"
        if c.startswith("TDS-194I") or "194i" in d:
            return "TDS-194I"
        if "INT-SAV" in c or "savings" in d:
            return "INT-SAV"
        if "INT-TD" in c or "INT-FD" in c or "term deposit" in d or "fixed deposit" in d:
            return "INT-TD"
        if "DIV" in c or "dividend" in d:
            return "DIV-001"
        if "SFT-017" in c or "SFT-018" in c or "securities" in d or "mutual fund" in d or "capital gain" in d:
            return "SFT-017"
        return c or "AIS-OTH"

    def _collect_list(rows: Any, section_tag: str) -> None:
        if not isinstance(rows, list):
            return
        for idx, row in enumerate(rows, start=1):
            if not isinstance(row, dict):
                continue
            code = str(row.get("infoCode") or row.get("info_code") or row.get("code") or row.get("section") or "")
            desc = str(row.get("infoDescription") or row.get("description") or row.get("category") or row.get("natureOfIncome") or section_tag)
            info_code = _classify_code(code, desc)
            src_name = str(
                row.get("informationSource")
                or row.get("deductorName")
                or row.get("reportingEntity")
                or row.get("sourceName")
                or section_tag
            ).strip()
            tan_m = _TAN_RE.search(str(row.get("tan") or row.get("deductorTan") or src_name).upper())
            reported = _safe_num(row.get("reportedValue") or row.get("reported_amount") or row.get("grossAmount") or row.get("amount"))
            processed = _safe_num(row.get("processedValue") or row.get("processed_amount") or reported)
            derived = _safe_num(row.get("derivedValue") or row.get("derived_amount") or processed)
            tds_amt = _safe_num(row.get("tdsDeducted") or row.get("taxDeducted") or row.get("tds") or row.get("taxDeposited"))
            fb = str(row.get("feedbackStatus") or row.get("feedback") or "No feedback").strip()

            items.append(
                {
                    "info_code": info_code,
                    "category": desc,
                    "source_name": src_name,
                    "tan": tan_m.group(1) if tan_m else None,
                    "gross_amount": float(reported or 0.0),
                    "taxable_amount": float(processed if processed is not None else (reported or 0.0)),
                    "reported_amount": reported,
                    "processed_amount": processed,
                    "derived_amount": derived,
                    "tax_deducted": tds_amt,
                    "feedback_status": fb,
                    "section": section_tag,
                }
            )
            citations.append(
                {
                    "field_name": f"AIS {info_code} ({src_name[:40]})",
                    "page_number": 1,
                    "bounding_box": [0.0, 0.0, 0.0, 0.0],
                    "raw_text": f"{info_code} | {src_name} | Gross={reported} | TDS={tds_amt}",
                    "evidence_score": 0.95,
                    "evidence_status": "TEXT_MATCH_ONLY",
                    "document_name": filename,
                }
            )
            field_evidence.append(
                make_field_evidence(
                    field_key=f"ais.items[{idx - 1}]",
                    raw_label=f"AIS {info_code} {src_name}",
                    raw_source_text=f"{info_code} | {src_name} | Gross={reported} | TDS={tds_amt}",
                    normalized_value=reported if reported is not None else tds_amt,
                    filename=filename,
                    page_number=1,
                    extraction_method="PORTAL_AIS_JSON_PARSER",
                    processing_status="EXTRACTED",
                )
            )

    part_b = root.get("partB") if isinstance(root.get("partB"), dict) else {}
    for sec_key in (
        "tdsTcsDetails",
        "tdsTcsDtls",
        "partB1",
        "sftDetails",
        "sftDtls",
        "partB2",
        "interestDetails",
        "dividendDetails",
        "otherInfoDetails",
        "aisSummary",
        "tisSummary",
        "items",
    ):
        _collect_list(root.get(sec_key), sec_key)
        _collect_list(part_b.get(sec_key), sec_key)

    salary_amt = round(sum(float(i["gross_amount"] or 0.0) for i in items if i["info_code"] == "TDS-192"), 2)
    savings_amt = round(sum(float(i["gross_amount"] or 0.0) for i in items if i["info_code"] == "INT-SAV"), 2)
    fd_amt = round(sum(float(i["gross_amount"] or 0.0) for i in items if i["info_code"] in ("INT-TD", "TDS-194A")), 2)
    div_amt = round(sum(float(i["gross_amount"] or 0.0) for i in items if i["info_code"] == "DIV-001"), 2)
    tot_tds = round(sum(float(i["tax_deducted"] or 0.0) for i in items), 2)
    tot_gross = round(sum(float(i["gross_amount"] or 0.0) for i in items), 2)

    if pan:
        citations.append(
            {
                "field_name": "Taxpayer PAN",
                "page_number": 1,
                "bounding_box": [0.0, 0.0, 0.0, 0.0],
                "raw_text": pan,
                "evidence_score": 1.0,
                "evidence_status": "TEXT_MATCH_ONLY",
                "document_name": filename,
            }
        )

    return {
        "extraction_supported": True,
        "extraction_engine": "DETERMINISTIC_JSON",
        "page_count": 1,
        "citations": citations,
        "evidence_score": 0.95 if items else 0.7,
        "extracted_data": {
            "document_subtype": "PORTAL_AIS_JSON",
            "pan": pan,
            "assessment_year": ay,
            "financial_year": fy,
            "items": items,
            "salary_from_ais": salary_amt,
            "savings_interest": savings_amt,
            "fd_interest": fd_amt,
            "dividend_income": div_amt,
            "total_reported_income": tot_gross,
            "total_tds_claimed": tot_tds,
            "parser_version": PARSER_VERSION,
            "extraction_method": "PORTAL_AIS_JSON_PARSER",
            "field_evidence": field_evidence,
            "extraction_supported": True,
        },
    }


def parse_challan_280_pdf(pdf_path: str, filename: str = "Challan_280.pdf", passwords: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Deterministically parses standalone Income Tax Challan ITNS 280 / e-Pay Tax portal PDF receipts.
    Extracts BSR Code, Challan Serial No, Tender Date, Minor Head (100/300/400), PAN, AY, and Total Tax Paid.
    """
    ctx = open_pdf_with_text_and_ocr(pdf_path, passwords=passwords)
    doc = ctx["doc"]
    try:
        all_text = ctx["all_text"]
        used_ocr = bool(ctx["used_ocr"])
        citations: List[Dict[str, Any]] = []
        field_evidence: List[Dict[str, Any]] = []

        pan_m = _PAN_RE.search(all_text.upper())
        pan = pan_m.group(1) if pan_m else None

        bsr_m = _BSR_RE.search(all_text)
        bsr_code = bsr_m.group(1) if bsr_m else None

        ch_m = _CHALLAN_NO_RE.search(all_text)
        challan_no = ch_m.group(1) if ch_m else None

        dt_m = re.search(
            r"(?:Date\s*of\s*Deposit|Tender\s*Date|Payment\s*Date)\s*[:\-]?\s*(\d{2}[/-][A-Za-z0-9]{2,3}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})",
            all_text,
            re.IGNORECASE,
        )
        deposit_date = dt_m.group(1) if dt_m else None

        ay_m = re.search(r"(?:Assessment\s*Year|A\.?Y\.?)\s*[:\-]?\s*(20\d{2}\s*[-/]\s*\d{2,4})", all_text, re.IGNORECASE)
        ay_val = re.sub(r"\s+", "", ay_m.group(1)) if ay_m else None

        minor_m = re.search(
            r"(?:Type\s*of\s*Payment|Minor\s*Head)\s*[:\-]?\s*(?:\(?\s*(100|300|400)\s*\)?[^\n]*|(Advance\s*Tax|Self\s*Assessment\s*Tax|Regular\s*Assessment))",
            all_text,
            re.IGNORECASE,
        )
        minor_head_code: Optional[str] = None
        minor_head_label: Optional[str] = None
        if minor_m:
            raw_m = (minor_m.group(1) or minor_m.group(2) or "").strip().lower()
            if raw_m == "100" or "advance" in raw_m:
                minor_head_code, minor_head_label = "100", "Advance Tax"
            elif raw_m == "300" or "self" in raw_m:
                minor_head_code, minor_head_label = "300", "Self Assessment Tax"
            elif raw_m == "400" or "regular" in raw_m:
                minor_head_code, minor_head_label = "400", "Tax on Regular Assessment"
        elif "self assessment tax" in all_text.lower() or "self-assessment" in all_text.lower():
            minor_head_code, minor_head_label = "300", "Self Assessment Tax"
        elif "advance tax" in all_text.lower():
            minor_head_code, minor_head_label = "100", "Advance Tax"

        amt_m = re.search(
            r"(?:Total\s*(?:Amount|Tax|Paid)|Amount\s*(?:Paid|in\s*Rs\.?)|Total\s*\(A\+B\+C\+D\+E\))\s*[:\-]?\s*(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
            all_text,
            re.IGNORECASE,
        )
        raw_amt = amt_m.group(1) if amt_m else None
        tax_paid = _safe_num(raw_amt)

        def _rec(fk: str, lbl: str, raw_val: Optional[str], norm_val: Any) -> None:
            if not raw_val:
                return
            bbox, pno, st = ([0.0, 0.0, 0.0, 0.0], 1, "OCR_EXTRACTED") if used_ocr else _find_pdf_bbox(doc, raw_val)
            citations.append(
                {
                    "field_name": lbl,
                    "page_number": pno,
                    "bounding_box": bbox,
                    "raw_text": str(raw_val),
                    "evidence_score": 1.0 if st == "COORDINATE_VERIFIED" else 0.75,
                    "evidence_status": st,
                    "document_name": filename,
                }
            )
            field_evidence.append(
                make_field_evidence(
                    field_key=fk,
                    raw_label=lbl,
                    raw_source_text=str(raw_val),
                    normalized_value=norm_val,
                    filename=filename,
                    page_number=pno,
                    bounding_box=bbox,
                    extraction_method=ctx["extraction_method"],
                    processing_status=st if st != "TEXT_MATCH_ONLY" else "EXTRACTED",
                )
            )

        _rec("challan.pan", "PAN", pan, pan)
        _rec("challan.bsr_code", "BSR Code", bsr_code, bsr_code)
        _rec("challan.challan_serial_no", "Challan Serial No", challan_no, challan_no)
        _rec("challan.deposit_date", "Deposit Date", deposit_date, deposit_date)
        _rec("challan.tax_paid", "Total Tax Paid", raw_amt, tax_paid)

        adv_tax_amt = float(tax_paid or 0.0) if minor_head_code == "100" else 0.0
        sa_tax_amt = float(tax_paid or 0.0) if minor_head_code == "300" else 0.0

        return {
            "extraction_supported": bool(tax_paid or bsr_code or challan_no),
            "manual_review_required": not bool(tax_paid and bsr_code and challan_no),
            "extraction_engine": "DETERMINISTIC_OCR" if used_ocr else "DETERMINISTIC_PDF",
            "page_count": len(doc) or 1,
            "citations": citations,
            "evidence_score": 0.95 if (tax_paid and bsr_code and challan_no) else 0.7,
            "extracted_data": {
                "document_subtype": "CHALLAN_280",
                "pan": pan,
                "assessment_year": ay_val,
                "bsr_code": bsr_code,
                "challan_serial_no": challan_no,
                "deposit_date": deposit_date,
                "minor_head": minor_head_code,
                "minor_head_label": minor_head_label,
                "tax_paid": tax_paid,
                "advance_tax": adv_tax_amt,
                "self_assessment_tax": sa_tax_amt,
                "field_evidence": field_evidence,
                "extraction_method": ctx["extraction_method"],
                "parser_version": PARSER_VERSION,
                "extraction_supported": True,
            },
        }
    finally:
        doc.close()


def parse_broker_capital_gains_file(
    file_path: str,
    filename: str,
    ext: str,
    passwords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Parses Zerodha / Groww / CAMS / KFintech Broker Capital Gains CSV, XLSX, or PDF statements.
    Extracts STCG (111A vs Slab) and LTCG (112A vs 112) plus July 23, 2024 rate cutoff awareness.
    """
    rows: List[List[str]] = []
    full_text = ""
    ext_low = ext.lower()

    if ext_low == ".csv":
        with open(file_path, "r", encoding="utf-8-sig", errors="replace") as fh:
            for r in csv.reader(fh):
                cleaned = [str(c or "").strip() for c in r]
                if any(cleaned):
                    rows.append(cleaned)
        full_text = "\n".join(" | ".join(r) for r in rows)
    elif ext_low == ".xlsx":
        wb = openpyxl.load_workbook(file_path, data_only=True)
        try:
            for ws in wb.worksheets:
                for r in ws.iter_rows(values_only=True):
                    cleaned = [str(c if c is not None else "").strip() for c in r]
                    if any(cleaned):
                        rows.append(cleaned)
        finally:
            wb.close()
        full_text = "\n".join(" | ".join(r) for r in rows)
    else:
        ctx = open_pdf_with_text_and_ocr(file_path, passwords=passwords)
        try:
            full_text = ctx["all_text"]
            for _, trows in ctx["tables_by_page"]:
                rows.extend([[str(c or "").strip() for c in r] for r in trows])
        finally:
            ctx["doc"].close()

    stcg_111a = 0.0
    stcg_slab = 0.0
    ltcg_112a = 0.0
    ltcg_112 = 0.0
    sale_consideration = 0.0
    cost_of_acquisition = 0.0
    trades: List[Dict[str, Any]] = []
    pre_cutoff_ltcg = 0.0
    post_cutoff_ltcg = 0.0
    citations: List[Dict[str, Any]] = []

    def _parse_dt(val: str) -> Optional[datetime]:
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y", "%d %b %Y"):
            try:
                return datetime.strptime(str(val).strip()[:11], fmt)
            except ValueError:
                continue
        return None

    col_map: Optional[Dict[str, int]] = None
    for idx, r in enumerate(rows, start=1):
        low = [c.lower() for c in r]
        joined_low = " ".join(low)
        if ("symbol" in joined_low or "scheme" in joined_low or "security" in joined_low or "isin" in joined_low) and (
            "profit" in joined_low or "gain" in joined_low or "stcg" in joined_low or "ltcg" in joined_low or "sell" in joined_low
        ):
            col_map = {}
            for ci, h in enumerate(low):
                if any(k in h for k in ("symbol", "scheme", "security", "scrip")) and "symbol" not in col_map:
                    col_map["symbol"] = ci
                elif "isin" in h and "isin" not in col_map:
                    col_map["isin"] = ci
                elif any(k in h for k in ("entry date", "buy date", "purchase date")) and "buy_date" not in col_map:
                    col_map["buy_date"] = ci
                elif any(k in h for k in ("exit date", "sell date", "sale date")) and "sell_date" not in col_map:
                    col_map["sell_date"] = ci
                elif any(k in h for k in ("qty", "quantity", "units", "shares")) and "units" not in col_map:
                    col_map["units"] = ci
                elif any(k in h for k in ("fmv", "31 jan", "jan 2018", "fair market")) and "fmv" not in col_map:
                    col_map["fmv"] = ci
                elif any(k in h for k in ("expense", "brokerage", "transfer cost")) and "expenses" not in col_map:
                    col_map["expenses"] = ci
                elif ("buy value" in h or "purchase value" in h or "cost" in h) and "buy_val" not in col_map:
                    col_map["buy_val"] = ci
                elif ("sell value" in h or "sale value" in h or "consideration" in h) and "sell_val" not in col_map:
                    col_map["sell_val"] = ci
                elif "short term" in h or "stcg" in h:
                    col_map["stcg"] = ci
                elif "long term" in h or "ltcg" in h:
                    col_map["ltcg"] = ci
                elif ("profit" in h or "realized p&l" in h or "gain/loss" in h or "net gain" in h) and "profit" not in col_map:
                    col_map["profit"] = ci
                elif "holding" in h or "term" in h or "asset" in h or "category" in h:
                    col_map["term"] = ci
            continue

        # Summary key-value line check (e.g. Zerodha Tax P&L summary header)
        if len(r) >= 2 and not col_map:
            lbl = low[0]
            amt = _safe_num(r[-1])
            if amt is not None:
                if "111a" in lbl or ("short term" in lbl and "equity" in lbl):
                    stcg_111a += amt
                elif "short term" in lbl or "stcg" in lbl:
                    stcg_slab += amt
                elif "112a" in lbl or ("long term" in lbl and "equity" in lbl):
                    ltcg_112a += amt
                elif "long term" in lbl or "ltcg" in lbl:
                    ltcg_112 += amt
            continue

        if col_map:
            sym = r[col_map["symbol"]] if "symbol" in col_map and col_map["symbol"] < len(r) else ""
            if not sym or sym.lower().startswith(("total", "summary", "sub total", "grand total")):
                continue
            isin = r[col_map["isin"]] if "isin" in col_map and col_map["isin"] < len(r) else None
            units_v = _safe_num(r[col_map["units"]]) if "units" in col_map and col_map["units"] < len(r) else None
            fmv_v = _safe_num(r[col_map["fmv"]]) if "fmv" in col_map and col_map["fmv"] < len(r) else None
            exp_v = _safe_num(r[col_map["expenses"]]) if "expenses" in col_map and col_map["expenses"] < len(r) else None
            b_val = _safe_num(r[col_map["buy_val"]]) if "buy_val" in col_map and col_map["buy_val"] < len(r) else None
            s_val = _safe_num(r[col_map["sell_val"]]) if "sell_val" in col_map and col_map["sell_val"] < len(r) else None
            st_col = _safe_num(r[col_map["stcg"]]) if "stcg" in col_map and col_map["stcg"] < len(r) else None
            lt_col = _safe_num(r[col_map["ltcg"]]) if "ltcg" in col_map and col_map["ltcg"] < len(r) else None
            prof = _safe_num(r[col_map["profit"]]) if "profit" in col_map and col_map["profit"] < len(r) else None
            b_dt_s = r[col_map["buy_date"]] if "buy_date" in col_map and col_map["buy_date"] < len(r) else None
            s_dt_s = r[col_map["sell_date"]] if "sell_date" in col_map and col_map["sell_date"] < len(r) else None
            term_s = (r[col_map["term"]] if "term" in col_map and col_map["term"] < len(r) else "").lower()

            b_dt = _parse_dt(b_dt_s or "")
            s_dt = _parse_dt(s_dt_s or "")
            # Apply Sec 55(2)(ac) Jan 31, 2018 grandfathering when FMV is given and buy_date <= 2018-01-31
            eff_cost_v = float(b_val or 0.0)
            if fmv_v and b_dt and b_dt <= datetime(2018, 1, 31) and s_val is not None:
                eff_cost_v = max(eff_cost_v, min(float(fmv_v), float(s_val)))

            if prof is None and s_val is not None and b_val is not None:
                prof = round(float(s_val) - eff_cost_v - float(exp_v or 0.0), 2)
            sale_consideration += float(s_val or 0.0)
            cost_of_acquisition += eff_cost_v

            days_held = (s_dt - b_dt).days if (b_dt and s_dt) else None
            is_equity_listed = bool(isin and isin.upper().startswith("IN")) or "equity" in term_s or "111a" in term_s or "112a" in term_s
            cutoff_dt = datetime(2024, 7, 23)

            row_is_112a = False
            if st_col is not None or lt_col is not None:
                if st_col:
                    if is_equity_listed or "non" not in term_s:
                        stcg_111a += st_col
                    else:
                        stcg_slab += st_col
                if lt_col:
                    if is_equity_listed:
                        ltcg_112a += lt_col
                        row_is_112a = True
                    else:
                        ltcg_112 += lt_col
                    if s_dt:
                        if s_dt < cutoff_dt:
                            pre_cutoff_ltcg += lt_col
                        else:
                            post_cutoff_ltcg += lt_col
            elif prof is not None:
                is_lt = ("long" in term_s or "ltcg" in term_s or (days_held is not None and days_held > 365))
                if is_lt:
                    if is_equity_listed or "112a" in term_s:
                        ltcg_112a += prof
                        row_is_112a = True
                    else:
                        ltcg_112 += prof
                    if s_dt:
                        if s_dt < cutoff_dt:
                            pre_cutoff_ltcg += prof
                        else:
                            post_cutoff_ltcg += prof
                else:
                    if is_equity_listed or "111a" in term_s:
                        stcg_111a += prof
                    else:
                        stcg_slab += prof

            trades.append(
                {
                    "row_number": idx,
                    "symbol": sym,
                    "isin": isin or "INE000000000",
                    "buy_date": b_dt.strftime("%Y-%m-%d") if b_dt else (b_dt_s or ""),
                    "sell_date": s_dt.strftime("%Y-%m-%d") if s_dt else (s_dt_s or ""),
                    "units": float(units_v or 1.0),
                    "buy_value": b_val,
                    "sell_value": s_val,
                    "fmv_31jan2018": fmv_v,
                    "grandfathered_cost": round(eff_cost_v, 2),
                    "transfer_expenses": float(exp_v or 0.0),
                    "is_112a": row_is_112a,
                    "profit": prof if prof is not None else ((st_col or 0.0) + (lt_col or 0.0)),
                    "holding_days": days_held,
                }
            )

    # Regex fallback for broker PDFs without aligned tables
    if stcg_111a == 0 and stcg_slab == 0 and ltcg_112a == 0 and ltcg_112 == 0 and full_text:
        for pat, target in (
            (r"Short[\-\s]*Term\s*(?:Capital\s*)?Gain[^\n]*?(?:111A)?\s*[:\-]?\s*(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", "stcg_111a"),
            (r"Long[\-\s]*Term\s*(?:Capital\s*)?Gain[^\n]*?(?:112A)?\s*[:\-]?\s*(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", "ltcg_112a"),
        ):
            m = re.search(pat, full_text, re.IGNORECASE)
            if m:
                v = _safe_num(m.group(1))
                if v is not None:
                    if target == "stcg_111a":
                        stcg_111a = v
                    else:
                        ltcg_112a = v

    stcg_111a = round(stcg_111a, 2)
    stcg_slab = round(stcg_slab, 2)
    ltcg_112a = round(ltcg_112a, 2)
    ltcg_112 = round(ltcg_112, 2)
    total_cg = round(stcg_111a + stcg_slab + ltcg_112a + ltcg_112, 2)

    if total_cg != 0 or trades:
        citations.append(
            {
                "field_name": "Capital Gains Summary",
                "page_number": 1,
                "bounding_box": [0.0, 0.0, 0.0, 0.0],
                "raw_text": f"STCG_111A={stcg_111a}, STCG_Slab={stcg_slab}, LTCG_112A={ltcg_112a}, LTCG_112={ltcg_112}",
                "evidence_score": 0.9 if trades else 0.75,
                "evidence_status": "TEXT_MATCH_ONLY",
                "document_name": filename,
            }
        )

    engine = (
        "DETERMINISTIC_CSV" if ext_low == ".csv"
        else ("DETERMINISTIC_XLSX" if ext_low == ".xlsx" else "DETERMINISTIC_PDF")
    )
    schedule_112a_rows = [
        {
            "symbol": t["symbol"],
            "isin": t["isin"],
            "buy_date": t["buy_date"],
            "sell_date": t["sell_date"],
            "units": t["units"],
            "sale_value": round(float(t.get("sell_value") or max(0.0, float(t.get("profit") or 0.0))), 2),
            "cost_without_indexation": round(float(t.get("buy_value") or 0.0), 2),
            "fmv_31jan2018": round(float(t.get("fmv_31jan2018") or 0.0), 2),
            "transfer_expenses": round(float(t.get("transfer_expenses") or 0.0), 2),
            "gain": round(float(t.get("profit") or 0.0), 2),
        }
        for t in trades
        if t.get("is_112a")
    ]
    return {
        "extraction_supported": True,
        "manual_review_required": not bool(trades or total_cg),
        "extraction_engine": engine,
        "page_count": 1,
        "citations": citations,
        "evidence_score": 0.9 if trades else 0.75,
        "extracted_data": {
            "document_subtype": "CAPITAL_GAINS_STATEMENT",
            "stcg_111a": stcg_111a,
            "stcg_slab": stcg_slab,
            "ltcg_112a": ltcg_112a,
            "ltcg_112": ltcg_112,
            "total_capital_gains": total_cg,
            "ltcg_112a_sale_consideration": round(sale_consideration, 2),
            "ltcg_112a_cost": round(cost_of_acquisition, 2),
            "pre_july_23_2024_ltcg": round(pre_cutoff_ltcg, 2),
            "post_july_23_2024_ltcg": round(post_cutoff_ltcg, 2),
            "trades_count": len(trades),
            "trades": trades[:500],
            "schedule_112a_rows": schedule_112a_rows[:500],
            "parser_version": PARSER_VERSION,
            "extraction_supported": True,
        },
    }
