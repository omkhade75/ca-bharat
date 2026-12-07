"""
Form 26AS (TRACES) Parser — Deterministic Engine (Phase 02)
Supports real TRACES table layouts, tabular PDFs, transaction-wise schedules, and inline layouts:
- Part I / Part A: Salary TDS (Sec 192) & Non-Salary TDS (194A/194C/194H/194I/194J/194IA/195)
- Deductor-wise summary rows + per-transaction rows (date, booking status, booking date)
- Initial vs Corrected statement version metadata & statement generation date
- Local offline OCR fallback for scanned Form 26AS documents
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple

from .base_parser import BaseDocParser
from .evidence_builder import PARSER_VERSION, make_field_evidence
from .pdf_utils import extract_clean_cell_number, open_pdf_with_text_and_ocr, parse_inr_optional
from ..models.document_models import (
    ExtractionResult,
    Form26ASAdvanceTaxItem,
    Form26ASData,
    Form26ASTDSItem,
    SourceCitation,
)


_TAN_RE = re.compile(r"\b([A-Z]{4}[0-9]{5}[A-Z])\b")
_SEC_RE = re.compile(r"\b(192|193|194[A-Z]{0,2}|195|196[A-Z]?|206C)\b", re.IGNORECASE)
_NUM_CELL_RE = re.compile(r"^(?:Rs\.?|INR|₹)?\s*[0-9][0-9,]*(?:\.[0-9]{1,2})?$", re.IGNORECASE)
_DATE_RE = re.compile(r"\b(\d{2}[-/][A-Za-z0-9]{2,3}[-/]\d{2,4}|\d{4}-\d{2}-\d{2})\b")


def _clean_text_noise(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def _strip_watermark_lines(cell: Optional[str]) -> str:
    """Strip single-letter diagonal DEMO ONLY watermark glyphs split into cell lines."""
    lines = [ln.strip() for ln in str(cell or "").splitlines() if ln.strip()]
    kept = [ln for ln in lines if not re.fullmatch(r"[A-Za-z]", ln)]
    return " ".join(kept) if kept else _clean_text_noise(str(cell or ""))


class Form26ASParser(BaseDocParser):
    """Deterministic parser for Income Tax Department / TRACES Form 26AS PDFs."""

    def parse(
        self,
        pdf_path: str,
        file_name: str = "Form_26AS.pdf",
        passwords: Optional[List[str]] = None,
    ) -> ExtractionResult:
        ctx = open_pdf_with_text_and_ocr(pdf_path, passwords=passwords)
        doc = ctx["doc"]
        try:
            all_text = ctx["all_text"]
            tables_by_page = ctx["tables_by_page"]
            extraction_method = ctx["extraction_method"]

            citations: List[SourceCitation] = []
            field_evidence: List[Dict[str, Any]] = []
            field_scores: List[float] = []

            def _format_indian_number(val: float) -> str:
                whole, _, dec = f"{val:.2f}".partition(".")
                if len(whole) <= 3:
                    return f"{whole}.{dec}"
                last3 = whole[-3:]
                rest = whole[:-3]
                groups = []
                while len(rest) > 2:
                    groups.append(rest[-2:])
                    rest = rest[:-2]
                if rest:
                    groups.append(rest)
                return f"{','.join(reversed(groups))},{last3}.{dec}"

            def find_coord_citation(
                target_text: str,
                field_name: str,
                matched_pattern: bool = True,
                field_key: Optional[str] = None,
                norm_val: Any = None,
                table_row: Optional[int] = None,
            ) -> float:
                if not target_text or len(doc) == 0:
                    return 0.0
                candidates = [target_text]
                if re.fullmatch(r"[0-9][0-9,]*\.[0-9]{2}", target_text.strip()):
                    try:
                        num_val = float(target_text.replace(",", ""))
                        ind = _format_indian_number(num_val)
                        us = f"{num_val:,.2f}"
                        plain = f"{num_val:.2f}"
                        for c in (ind, us, plain, ind.rstrip("0").rstrip("."), f"{int(round(num_val)):,}"):
                            if c not in candidates:
                                candidates.append(c)
                    except ValueError:
                        pass
                for p_idx in range(len(doc)):
                    rects = []
                    matched_cand = target_text
                    if not ctx["used_ocr"]:
                        for cand in candidates:
                            rects = doc[p_idx].search_for(cand)
                            if rects:
                                matched_cand = cand
                                break
                    if rects:
                        r = rects[0]
                        bbox = [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)]
                        citations.append(
                            SourceCitation(
                                field_name=field_name,
                                page_number=p_idx + 1,
                                bounding_box=bbox,
                                raw_text=matched_cand,
                                evidence_score=1.0 if matched_pattern else 0.5,
                                evidence_status="COORDINATE_VERIFIED" if matched_pattern else "NOT_LOCATED",
                                document_name=file_name,
                            )
                        )
                        field_evidence.append(
                            make_field_evidence(
                                field_key=field_key or field_name,
                                raw_label=field_name,
                                raw_source_text=matched_cand,
                                normalized_value=norm_val if norm_val is not None else matched_cand,
                                filename=file_name,
                                page_number=p_idx + 1,
                                bounding_box=bbox,
                                table_row=table_row,
                                extraction_method=extraction_method,
                                parser_version=PARSER_VERSION,
                                processing_status="COORDINATE_VERIFIED",
                            )
                        )
                        return 1.0 if matched_pattern else 0.5
                citations.append(
                    SourceCitation(
                        field_name=field_name,
                        page_number=1,
                        bounding_box=[0.0, 0.0, 0.0, 0.0],
                        raw_text=target_text,
                        evidence_score=0.6 if matched_pattern else 0.0,
                        evidence_status="TEXT_MATCH_ONLY" if matched_pattern else "NOT_LOCATED",
                        document_name=file_name,
                    )
                )
                field_evidence.append(
                    make_field_evidence(
                        field_key=field_key or field_name,
                        raw_label=field_name,
                        raw_source_text=target_text,
                        normalized_value=norm_val if norm_val is not None else target_text,
                        filename=file_name,
                        page_number=1,
                        table_row=table_row,
                        extraction_method=extraction_method,
                        parser_version=PARSER_VERSION,
                        processing_status="EXTRACTED" if matched_pattern else "MISSING_IN_SOURCE",
                    )
                )
                return 0.6 if matched_pattern else 0.0

            # 1. PAN, Name, FY, AY, Statement Date & Statement Version
            pan_match = re.search(r"(?:Assessee\s*)?PAN[^\nA-Z0-9]{0,20}([A-Z]{5}[0-9]{4}[A-Z])", all_text, re.IGNORECASE)
            if not pan_match:
                pan_match = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", all_text.upper())
            pan = pan_match.group(1).upper() if pan_match else "UNKNOWN"
            field_scores.append(1.0 if pan_match else 0.0)

            name: Optional[str] = None
            fy: Optional[str] = None
            ay: Optional[str] = None
            statement_as_on: Optional[str] = None

            for _, rows in tables_by_page:
                for row in rows:
                    for c_idx, cell in enumerate(row):
                        c_low = (cell or "").strip().lower()
                        adj = (row[c_idx + 1] or "").strip() if c_idx + 1 < len(row) else ""
                        if not name and re.fullmatch(r"(?:assessee\s*name|name\s*of\s*assessee|name)", c_low) and adj:
                            name = _clean_text_noise(adj)
                        if not fy and re.fullmatch(r"financial\s*year|fy", c_low) and adj:
                            m_fy = re.search(r"([0-9]{4}\s*-\s*[0-9]{2,4})", adj)
                            if m_fy:
                                fy = m_fy.group(1).replace(" ", "")
                        if not ay and re.fullmatch(r"assessment\s*year|ay", c_low) and adj:
                            m_ay = re.search(r"([0-9]{4}\s*-\s*[0-9]{2,4})", adj)
                            if m_ay:
                                ay = m_ay.group(1).replace(" ", "")
                        if not statement_as_on and ("statement as on" in c_low or "statement date" in c_low or "generated on" in c_low) and adj:
                            statement_as_on = _clean_text_noise(adj)

            if not name:
                name_match = re.search(
                    r"(?:Name\s*of\s*Assessee|^Name)\s*[:\-\n]\s*([A-Za-z0-9\s\.\,\-&]+?)(?:\r?\n|Financial|PAN|$)",
                    all_text,
                    re.IGNORECASE | re.MULTILINE,
                )
                if name_match:
                    name = _clean_text_noise(name_match.group(1))
            if name:
                find_coord_citation(name, "Taxpayer Name", True, field_key="taxpayer_name", norm_val=name)

            if not fy:
                fy_match = re.search(r"Financial\s*Year\s*[:\-\n]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
                fy = fy_match.group(1).replace(" ", "") if fy_match else "2025-26"
            if not ay:
                ay_match = re.search(r"Assessment\s*Year\s*[:\-\n]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
                ay = ay_match.group(1).replace(" ", "") if ay_match else "2026-27"
            if not statement_as_on:
                st_m = re.search(r"(?:Statement\s*as\s*on|Generated\s*on|Last\s*updated\s*on)\s*[:\-\n]\s*(\d{2}[-/]\d{2}[-/]\d{4})", all_text, re.IGNORECASE)
                if st_m:
                    statement_as_on = st_m.group(1)

            low_all = all_text.lower()
            is_corrected = (
                "corrected statement" in low_all
                or "corrected form 26as" in low_all
                or ("revised statement" in low_all and "26as" in low_all)
            )
            statement_version = "CORRECTED" if is_corrected else ("INITIAL" if "initial statement" in low_all else "STANDARD")

            tds_salary_items: List[Form26ASTDSItem] = []
            tds_non_salary_items: List[Form26ASTDSItem] = []
            tcs_items: List[Dict[str, Any]] = []
            advance_tax_items: List[Form26ASAdvanceTaxItem] = []
            transactions: List[Dict[str, Any]] = []
            seen_tds_keys = set()

            def _add_tds_row(
                ded_name: str,
                ded_tan: str,
                section: str,
                gross_v: float,
                ded_v: float,
                dep_v: float,
                status: str = "MATCHED",
                row_num: Optional[int] = None,
            ):
                sec_up = section.upper()
                tan_up = ded_tan.upper()
                key = (tan_up, sec_up, round(gross_v, 2), round(dep_v, 2))
                if key in seen_tds_keys:
                    return
                seen_tds_keys.add(key)
                if sec_up.startswith("206"):
                    tcs_items.append(
                        {
                            "collector_name": ded_name,
                            "collector_tan": tan_up,
                            "section": sec_up,
                            "amount_debited": gross_v,
                            "tcs_deposited": dep_v,
                        }
                    )
                    return
                item = Form26ASTDSItem(
                    deductor_name=ded_name,
                    deductor_tan=tan_up,
                    section=sec_up,
                    total_amount_credited=gross_v,
                    total_tax_deducted=ded_v,
                    total_tax_deposited=dep_v,
                    booking_status=status or "MATCHED",
                )
                if sec_up == "192":
                    tds_salary_items.append(item)
                    if tan_up != "UNKNOWNTAN":
                        field_scores.append(find_coord_citation(tan_up, "Salary Deductor TAN", True, field_key="form26as.salary.deductor_tan", norm_val=tan_up, table_row=row_num))
                    field_scores.append(find_coord_citation(f"{dep_v:,.2f}", "Salary TDS Deposited (Sec 192)", True, field_key="form26as.salary.total_tax_deposited", norm_val=dep_v, table_row=row_num))
                else:
                    tds_non_salary_items.append(item)
                    if tan_up != "UNKNOWNTAN":
                        field_scores.append(find_coord_citation(tan_up, f"Non-Salary Deductor TAN ({sec_up})", True, field_key=f"form26as.{sec_up}.deductor_tan", norm_val=tan_up, table_row=row_num))
                    field_scores.append(find_coord_citation(f"{dep_v:,.2f}", f"Non-Salary TDS ({sec_up})", True, field_key=f"form26as.{sec_up}.total_tax_deposited", norm_val=dep_v, table_row=row_num))

            # 2. Inline pipe-delimited TRACES patterns (legacy compatibility)
            for m in re.finditer(
                r"Deductor\s*:\s*([^|\n]+?)\s*\|\s*TAN\s*:\s*([A-Z]{4}[0-9]{5}[A-Z])[\s\S]{0,220}?Total\s*Amount\s*Credited\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)\s*\|\s*Total\s*Tax\s*Deducted\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)\s*\|\s*Total\s*Tax\s*Deposited\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            ):
                ded_name, ded_tan, amt_s, tds_s, dep_s = m.groups()
                _add_tds_row(
                    ded_name.strip(),
                    ded_tan.upper(),
                    "192",
                    parse_inr_optional(amt_s) or 0.0,
                    parse_inr_optional(tds_s) or 0.0,
                    parse_inr_optional(dep_s) or 0.0,
                )

            for m in re.finditer(
                r"Deductor\s*:\s*([^|\n]+?)\s*\|\s*(?:TAN\s*:\s*([A-Z]{4}[0-9]{5}[A-Z])\s*\|\s*)?Section\s*:\s*(194[A-Z]{0,2}|195|193|206C)\s*\|\s*Amount\s*Credited\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)\s*\|\s*Tax\s*Deposited\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            ):
                ded_name, ded_tan, sec_code, amt_s, dep_s = m.groups()
                dep_val = parse_inr_optional(dep_s) or 0.0
                _add_tds_row(
                    ded_name.strip(),
                    (ded_tan or "UNKNOWNTAN").upper(),
                    sec_code.upper(),
                    parse_inr_optional(amt_s) or 0.0,
                    dep_val,
                    dep_val,
                )

            # 3. Structured pdfplumber tables: Deductor summary rows AND per-transaction rows
            current_deductor: Optional[Dict[str, str]] = None
            for p_idx, rows in tables_by_page:
                for r_idx, row in enumerate(rows):
                    row_joined = " ".join(row)
                    tan_m = _TAN_RE.search(row_joined.upper())
                    sec_m = _SEC_RE.search(row_joined)
                    if tan_m:
                        tan_val = tan_m.group(1).upper()
                        nums: List[float] = []
                        for c_idx, c in enumerate(row):
                            if c_idx == 0 and re.fullmatch(r"\d{1,3}", (c or "").strip()):
                                continue
                            cn = extract_clean_cell_number(c)
                            if cn and cn.strip() != (sec_m.group(1) if sec_m else ""):
                                nv = parse_inr_optional(cn)
                                if nv is not None:
                                    nums.append(nv)

                        ded_name = next(
                            (
                                _clean_text_noise(c)
                                for c in row
                                if c
                                and not _TAN_RE.fullmatch(c.strip().upper())
                                and not _SEC_RE.fullmatch(c.strip())
                                and not extract_clean_cell_number(c)
                                and not re.fullmatch(r"\d+", c.strip())
                                and c.strip().upper() not in ("MATCHED", "UNMATCHED", "F", "P", "O")
                            ),
                            "Deductor",
                        )
                        ded_name = re.sub(r"^DeTductor\s*name\s*", "", ded_name, flags=re.IGNORECASE).strip()

                        if sec_m and len(nums) >= 2:
                            sec_val = sec_m.group(1).upper()
                            gross_v, ded_v = nums[0], nums[1]
                            dep_v = nums[2] if len(nums) >= 3 else ded_v
                            status_val = "UNMATCHED" if ("UNMATCHED" in row_joined.upper() or dep_v + 0.01 < ded_v) else "MATCHED"
                            _add_tds_row(ded_name, tan_val, sec_val, gross_v, ded_v, dep_v, status_val, row_num=r_idx + 1)
                            current_deductor = {"deductor_name": ded_name, "deductor_tan": tan_val, "section": sec_val}
                            continue
                        elif len(nums) >= 2:
                            inferred_sec = None
                            provisional_seen = False
                            for look_row in rows[r_idx + 1:]:
                                look_join = " ".join(look_row)
                                if _TAN_RE.search(look_join.upper()):
                                    break
                                if not inferred_sec and look_row:
                                    l_sec = _SEC_RE.fullmatch((look_row[0] or "").strip()) or _SEC_RE.search(look_join)
                                    if l_sec:
                                        inferred_sec = l_sec.group(1).upper()
                                if any((cell or "").strip().upper() == "P" for cell in look_row):
                                    provisional_seen = True
                            gross_v, ded_v = nums[0], nums[1]
                            dep_v = nums[2] if len(nums) >= 3 else ded_v
                            sec_val = inferred_sec or "192"
                            status_val = "UNMATCHED" if (provisional_seen or "UNMATCHED" in row_joined.upper() or dep_v + 0.01 < ded_v) else "MATCHED"
                            _add_tds_row(ded_name, tan_val, sec_val, gross_v, ded_v, dep_v, status_val, row_num=r_idx + 1)
                            current_deductor = {"deductor_name": ded_name, "deductor_tan": tan_val, "section": sec_val}
                            continue

                    # Transaction detail rows inside a deductor block: [Section, Transaction date, Booking status, Booking date, Paid, Deducted, Deposited]
                    if not tan_m and row and _SEC_RE.fullmatch((row[0] or "").strip()):
                        tx_sec = (row[0] or "").strip().upper()
                        tx_dates: List[str] = []
                        for c in row:
                            dm = _DATE_RE.search((c or "").strip())
                            if dm:
                                tx_dates.append(dm.group(1))
                        tx_status = next((c.strip().upper() for c in row if (c or "").strip().upper() in ("F", "P", "O", "R")), None)
                        tx_nums: List[float] = []
                        for c in row[1:]:
                            cn = extract_clean_cell_number(c)
                            if cn:
                                nv = parse_inr_optional(cn)
                                if nv is not None:
                                    tx_nums.append(nv)
                        if len(tx_nums) >= 2:
                            transactions.append(
                                {
                                    "deductor_name": current_deductor["deductor_name"] if current_deductor else None,
                                    "deductor_tan": current_deductor["deductor_tan"] if current_deductor else None,
                                    "section": tx_sec,
                                    "transaction_date": tx_dates[0] if tx_dates else None,
                                    "booking_status": tx_status,
                                    "booking_date": tx_dates[1] if len(tx_dates) >= 2 else None,
                                    "amount_paid_credited": tx_nums[0],
                                    "tax_deducted": tx_nums[1],
                                    "tds_deposited": tx_nums[2] if len(tx_nums) >= 3 else tx_nums[1],
                                    "page_number": p_idx + 1,
                                    "table_row": r_idx + 1,
                                }
                            )
                        continue

                    # V3 Part I transaction row: [YYYY-MM-DD, Deductor, Section, Paid/credited, TDS, Deposited]
                    if not tan_m and row and len(row) >= 6 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", (row[0] or "").strip()):
                        tx_date = (row[0] or "").strip()
                        ded_clean = _strip_watermark_lines(row[1]) or "Deductor"
                        sec_cell_m = _SEC_RE.search(_strip_watermark_lines(row[2]))
                        if sec_cell_m:
                            tx_sec = sec_cell_m.group(1).upper()
                            tx_nums: List[float] = []
                            for c in row[3:]:
                                cn = extract_clean_cell_number(_strip_watermark_lines(c))
                                if cn:
                                    nv = parse_inr_optional(cn)
                                    if nv is not None:
                                        tx_nums.append(nv)
                            if len(tx_nums) >= 2:
                                paid_v = tx_nums[0]
                                tds_v = tx_nums[1]
                                dep_v = tx_nums[2] if len(tx_nums) >= 3 else tds_v
                                transactions.append(
                                    {
                                        "deductor_name": ded_clean,
                                        "deductor_tan": "UNKNOWNTAN",
                                        "section": tx_sec,
                                        "transaction_date": tx_date,
                                        "booking_status": "F" if dep_v + 0.01 >= tds_v else "P",
                                        "booking_date": tx_date,
                                        "amount_paid_credited": paid_v,
                                        "tax_deducted": tds_v,
                                        "tds_deposited": dep_v,
                                        "page_number": p_idx + 1,
                                        "table_row": r_idx + 1,
                                    }
                                )
                            continue

                    if not tan_m and sec_m and any(k in row_joined.lower() for k in ("match", "unmatched")) and len(rows[r_idx]) >= 3:
                        sec_val = sec_m.group(1).upper()
                        nums = []
                        for c_idx, c in enumerate(row):
                            if c_idx == 0 and re.fullmatch(r"\d{1,3}", (c or "").strip()):
                                continue
                            cn = extract_clean_cell_number(c)
                            if cn and cn.strip() != sec_val:
                                nv = parse_inr_optional(cn)
                                if nv is not None:
                                    nums.append(nv)
                        if len(nums) >= 2:
                            status_val = "UNMATCHED" if "UNMATCHED" in row_joined.upper() else "MATCHED"
                            _add_tds_row("Deductor", "UNKNOWNTAN", sec_val, nums[0], nums[1], nums[2] if len(nums) >= 3 else nums[1], status_val, row_num=r_idx + 1)
                            continue

                    # Advance Tax / Self-Assessment Tax table rows
                    bsr_m = re.search(r"\b(\d{7})\b", row_joined)
                    date_m = re.search(r"\b(\d{2}[-/][A-Za-z0-9]{2,3}[-/]\d{2,4})\b", row_joined)
                    if bsr_m and date_m and any(k in row_joined.lower() for k in ("advance", "self-assessment", "self assessment", "0021", "challan")):
                        nums = [parse_inr_optional(c) or 0.0 for c in row if _NUM_CELL_RE.match(c.strip()) and not re.fullmatch(r"\d{7}", c.strip())]
                        tax_amt = nums[-1] if nums else 0.0
                        if tax_amt > 0:
                            minor = "300" if "self" in row_joined.lower() else "100"
                            challan = next((c for c in row if re.match(r"^[A-Z0-9]{4,12}$", c.strip()) and c.strip() != bsr_m.group(1)), "00001")
                            advance_tax_items.append(
                                Form26ASAdvanceTaxItem(
                                    major_head="0021",
                                    minor_head=minor,
                                    bsr_code=bsr_m.group(1),
                                    challan_serial_no=challan,
                                    deposit_date=date_m.group(1),
                                    tax_paid=tax_amt,
                                )
                            )

            # 3b. Aggregate V3 Part I transaction rows into Part A / Part B deductor totals if summary rows absent
            if transactions and not tds_salary_items and not tds_non_salary_items:
                agg_map: Dict[tuple, Dict[str, Any]] = {}
                for tx in transactions:
                    d_name = tx.get("deductor_name") or "Deductor"
                    d_tan = tx.get("deductor_tan") or "UNKNOWNTAN"
                    sec_v = str(tx.get("section") or "194J").upper()
                    ak = (d_name, d_tan, sec_v)
                    slot = agg_map.setdefault(ak, {"paid": 0.0, "ded": 0.0, "dep": 0.0})
                    slot["paid"] = round(slot["paid"] + float(tx.get("amount_paid_credited") or 0.0), 2)
                    slot["ded"] = round(slot["ded"] + float(tx.get("tax_deducted") or 0.0), 2)
                    slot["dep"] = round(slot["dep"] + float(tx.get("tds_deposited") or 0.0), 2)
                for (d_name, d_tan, sec_v), tot in agg_map.items():
                    _add_tds_row(
                        d_name,
                        d_tan,
                        sec_v,
                        tot["paid"],
                        tot["ded"],
                        tot["dep"],
                        "UNMATCHED" if tot["dep"] + 0.01 < tot["ded"] else "MATCHED",
                    )

            # 3c. Borderless / pipe-delimited plain-text TRACES line fallback
            if not tds_salary_items and not tds_non_salary_items:
                current_part_sec: Optional[str] = None
                for line in all_text.splitlines():
                    low_ln = line.lower()
                    if "part a" in low_ln and ("salary" in low_ln or "192" in low_ln):
                        current_part_sec = "192"
                        continue
                    if "part b" in low_ln and "non-salary" in low_ln:
                        current_part_sec = None
                        continue
                    if "part d" in low_ln or "part c" in low_ln:
                        current_part_sec = None
                        continue

                    tan_m = _TAN_RE.search(line.upper())
                    sec_m = _SEC_RE.search(line)
                    if tan_m and (sec_m or current_part_sec):
                        tan_val = tan_m.group(1).upper()
                        sec_val = sec_m.group(1).upper() if sec_m else current_part_sec
                        # Extract numbers STRICTLY after TAN (or stripping TAN/section) so digits inside
                        # TANs like 'MUMH19283B' are NEVER mistaken for currency amounts.
                        after_tan = line[tan_m.end():]
                        after_tan_clean = re.sub(rf"\b{re.escape(sec_val)}\b", " ", after_tan, flags=re.IGNORECASE)
                        nums = [
                            parse_inr_optional(n) or 0.0
                            for n in re.findall(r"(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", after_tan_clean)
                        ]
                        if len(nums) >= 2:
                            raw_left = line[:tan_m.start()]
                            raw_left = re.sub(r"^\s*\d{1,3}\s*\|\s*", "", raw_left)
                            if sec_m:
                                raw_left = re.sub(rf"\b{re.escape(sec_m.group(1))}\b", "", raw_left, flags=re.IGNORECASE)
                            ded_name = _clean_text_noise(raw_left.replace("|", " ").strip(" :-")) or "Deductor"
                            _add_tds_row(
                                ded_name,
                                tan_val,
                                sec_val,
                                nums[0],
                                nums[1],
                                nums[2] if len(nums) >= 3 else nums[1],
                                "UNMATCHED" if "UNMATCHED" in line.upper() else "MATCHED",
                            )

                    # Part D plain-text / pipe-delimited Advance/Self-Assessment Challan lines
                    if not advance_tax_items:
                        bsr_m = re.search(r"\b(\d{7})\b", line)
                        dt_m = _DATE_RE.search(line)
                        if bsr_m and dt_m and not tan_m:
                            after_dt = line[dt_m.end():]
                            ch_m = re.search(r"\b(\d{4,6})\b", after_dt)
                            amt_nums = [
                                parse_inr_optional(n) or 0.0
                                for n in re.findall(r"(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{2}))", line)
                            ]
                            if amt_nums and amt_nums[-1] > 0:
                                minor = "300" if ("self" in low_ln or "| 300 |" in line) else "100"
                                advance_tax_items.append(
                                    Form26ASAdvanceTaxItem(
                                        major_head="0021",
                                        minor_head=minor,
                                        bsr_code=bsr_m.group(1),
                                        challan_serial_no=ch_m.group(1) if ch_m else "00001",
                                        deposit_date=dt_m.group(1),
                                        tax_paid=amt_nums[-1],
                                    )
                                )

            # 4. Inline Part IV Advance Tax pattern
            for m in re.finditer(
                r"Major\s*Head\s*:\s*([0-9]+)\s*\|\s*Minor\s*Head\s*:\s*([0-9]+)\s*\|\s*BSR\s*Code\s*:\s*([0-9]+)\s*\|\s*Challan\s*No\s*:\s*([0-9]+)\s*\|\s*Date\s*:\s*([^\|\n]+?)\s*\|\s*Amount\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            ):
                maj, min_h, bsr, challan, dt_s, amt_s = m.groups()
                advance_tax_items.append(
                    Form26ASAdvanceTaxItem(
                        major_head=maj.strip(),
                        minor_head=min_h.strip(),
                        bsr_code=bsr.strip(),
                        challan_serial_no=challan.strip(),
                        deposit_date=dt_s.strip(),
                        tax_paid=parse_inr_optional(amt_s) or 0.0,
                    )
                )

            total_tds = round(sum(i.total_tax_deposited for i in tds_salary_items + tds_non_salary_items), 2)
            total_tds_deducted = round(sum(i.total_tax_deducted for i in tds_salary_items + tds_non_salary_items), 2)
            total_adv = round(sum(i.tax_paid for i in advance_tax_items), 2)

            data = Form26ASData(
                pan=pan,
                taxpayer_name=name or "Unknown Taxpayer",
                financial_year=fy,
                assessment_year=ay,
                tds_salary_part_a=tds_salary_items,
                tds_non_salary_part_b=tds_non_salary_items,
                tcs_part_c=tcs_items,
                advance_tax_challans_part_d=advance_tax_items,
                total_tds_credit_claimed=total_tds,
                total_advance_tax_paid=total_adv,
            )

            if pan != "UNKNOWN":
                field_scores.append(find_coord_citation(pan, "Assessee PAN", True, field_key="pan", norm_val=pan))

            computed_evidence_score = round(sum(field_scores) / len(field_scores), 4) if field_scores else 0.0
            payload = data.model_dump()
            payload.update(
                {
                    "document_subtype": "CORRECTED_FORM_26AS" if is_corrected else "FORM_26AS",
                    "statement_version": statement_version,
                    "is_corrected_statement": is_corrected,
                    "statement_as_on": statement_as_on,
                    "total_tax_deducted": total_tds_deducted,
                    "total_tax_deposited": total_tds,
                    "transactions": transactions,
                    "version_handling_note": "Retain initial and corrected statements as separate versions; never sum initial and corrected Form 26AS totals.",
                    "extraction_method": extraction_method,
                    "parser_version": PARSER_VERSION,
                    "field_evidence": field_evidence,
                }
            )

            return ExtractionResult(
                document_id="26as-" + pan,
                document_type="FORM_26AS",
                file_name=file_name,
                client_pan=pan,
                assessment_year=ay,
                extracted_data=payload,
                citations=citations,
                evidence_score=computed_evidence_score,
                evidence_methodology="COORDINATE_LOCALIZATION_RATIO",
                processed_at=datetime.now(timezone.utc).isoformat(),
            )
        finally:
            doc.close()
