"""
Form 16 (Part A, Part B, Combined) and Form 16A / 16B Parser — Deterministic Engine (Phase 02)
Supports real TRACES / CBDT Notification 28/2023 tables, multi-page numbered Part B sections,
Form 24G / BIN book-adjustment records, CIN challan tables, inline pipe/colon layouts,
PyMuPDF coordinate citations, structured field_evidence, and local offline OCR fallback.
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple

from .base_parser import BaseDocParser
from .doc_classifier import classify_document_content
from .evidence_builder import PARSER_VERSION, make_field_evidence
from .pdf_utils import extract_clean_cell_number, open_pdf_with_text_and_ocr, parse_inr_optional
from ..models.document_models import (
    ChapterVIAItem,
    ExtractionResult,
    Form16PartA,
    Form16PartB,
    SourceCitation,
    TDSQuarterRecord,
)


def _strip_test_boilerplate(lines: List[str]) -> List[str]:
    clean: List[str] = []
    for ln in lines:
        s = (ln or "").strip()
        if not s:
            continue
        low = s.lower()
        if (
            low.startswith("synthetic test specimen")
            or low == "test specimen"
            or low.startswith("ca bharat ai |")
            or re.fullmatch(r"page\s+\d+", low)
        ):
            continue
        clean.append(s)
    return clean


class Form16Parser(BaseDocParser):
    """Deterministic parser for Form 16 (Part A, Part B, Combined), Form 16A, and Form 16B PDFs."""

    def parse(
        self,
        pdf_path: str,
        file_name: str = "Form_16.pdf",
        passwords: Optional[List[str]] = None,
    ) -> ExtractionResult:
        ctx = open_pdf_with_text_and_ocr(pdf_path, passwords=passwords)
        doc = ctx["doc"]
        try:
            all_text = ctx["all_text"]
            page_texts: List[str] = ctx["page_texts"]
            tables_by_page: List[Tuple[int, List[List[str]]]] = ctx["tables_by_page"]
            extraction_method: str = ctx["extraction_method"]
            ocr_lines_by_page: Dict[int, List[Dict[str, Any]]] = ctx.get("ocr_lines_by_page") or {}

            cls_info = classify_document_content(all_text, filename=file_name)
            doc_type = cls_info["document_type"]
            is_form_16a = doc_type == "FORM_16A"
            is_form_16b = doc_type == "FORM_16B"
            is_form_16c = doc_type == "FORM_16C"
            is_form_16d = doc_type == "FORM_16D"
            has_part_a = doc_type in ("FORM_16_PART_A", "COMBINED_FORM_16")
            has_part_b = doc_type in ("FORM_16_PART_B", "COMBINED_FORM_16")
            if not (is_form_16a or is_form_16b or is_form_16c or is_form_16d or has_part_a or has_part_b):
                # Fallback structural classification if caller invoked Form16Parser directly
                is_form_16b = bool(re.search(r"\bFORM\s*(?:NO\.?\s*)?16B\b|\b194[\-\s]?IA\b", all_text, re.IGNORECASE))
                is_form_16c = not is_form_16b and bool(re.search(r"\bFORM\s*(?:NO\.?\s*)?16C\b|\b194[\-\s]?IB\b", all_text, re.IGNORECASE))
                is_form_16d = not is_form_16b and not is_form_16c and bool(re.search(r"\bFORM\s*(?:NO\.?\s*)?16D\b|\b194M\b", all_text, re.IGNORECASE))
                is_form_16a = not (is_form_16b or is_form_16c or is_form_16d) and bool(re.search(r"\bFORM\s*(?:NO\.?\s*)?16A\b", all_text, re.IGNORECASE))
                if not (is_form_16a or is_form_16b or is_form_16c or is_form_16d):
                    has_part_a = bool(re.search(r"PART\s*[-\s]?A\b|TAN\s*of\s*deductor|Quarterly\s*TDS", all_text, re.IGNORECASE))
                    has_part_b = bool(re.search(r"PART\s*[-\s]?B\b|17\(1\)|Income\s*chargeable\s*under\s*Salaries", all_text, re.IGNORECASE))
                    if not has_part_a and not has_part_b:
                        has_part_a = True
                        has_part_b = True

            citations: List[SourceCitation] = []
            field_evidence: List[Dict[str, Any]] = []
            field_scores: List[float] = []

            def add_citation_and_evidence(
                *,
                field_key: str,
                raw_label: str,
                raw_val_str: Optional[str],
                norm_val: Any,
                preferred_page: Optional[int] = None,
                full_match: str = "",
                table_row: Optional[int] = None,
                track_score: bool = False,
            ) -> float:
                ev_score = 0.0
                ev_status = "MISSING_IN_SOURCE"
                bbox = [0.0, 0.0, 0.0, 0.0]
                page_num = (preferred_page + 1) if preferred_page is not None else 1

                if raw_val_str is not None and str(raw_val_str).strip() != "":
                    ev_score = 0.7 if ctx["used_ocr"] else 0.6
                    ev_status = "OCR_EXTRACTED" if ctx["used_ocr"] else "TEXT_MATCH_ONLY"
                    pages_to_search = [preferred_page] if preferred_page is not None else list(range(len(doc)))
                    val_search = str(raw_val_str).strip()

                    for p_idx in pages_to_search:
                        if p_idx is None or p_idx < 0 or p_idx >= len(doc):
                            continue
                        # 1) Check vector coordinates via PyMuPDF
                        if not ctx["used_ocr"]:
                            page = doc[p_idx]
                            try:
                                line_rects = page.search_for(full_match.strip()) if full_match.strip() else []
                                search_cands = [val_search, f"Rs. {val_search}"]
                                # Add Indian grouping variants so Rs. 1,18,560.00 matches even when search token is US-grouped
                                if re.fullmatch(r"[0-9][0-9,]*(?:\.[0-9]{2})?", val_search):
                                    num_clean = parse_inr_optional(val_search)
                                    if num_clean is not None:
                                        w, _, d = f"{num_clean:.2f}".partition(".")
                                        if len(w) > 3:
                                            last3, rest, grps = w[-3:], w[:-3], []
                                            while len(rest) > 2:
                                                grps.insert(0, rest[-2:])
                                                rest = rest[:-2]
                                            if rest:
                                                grps.insert(0, rest)
                                            ind_w = ",".join(grps + [last3])
                                            search_cands.extend([f"{ind_w}.{d}", ind_w, f"{int(round(num_clean)):,}"])
                                val_rects = []
                                for sc in search_cands:
                                    val_rects = page.search_for(sc)
                                    if val_rects:
                                        break
                                chosen = None
                                if line_rects and val_rects:
                                    ty = line_rects[0].y0
                                    for vr in val_rects:
                                        if abs(vr.y0 - ty) <= 8.0:
                                            chosen = vr
                                            break
                                if not chosen and line_rects:
                                    chosen = line_rects[0]
                                elif not chosen and val_rects:
                                    chosen = val_rects[0]
                                if chosen:
                                    bbox = [round(chosen.x0, 2), round(chosen.y0, 2), round(chosen.x1, 2), round(chosen.y1, 2)]
                                    ev_score = 1.0
                                    ev_status = "COORDINATE_VERIFIED"
                                    page_num = p_idx + 1
                                    break
                            except Exception:
                                pass
                        else:
                            # 2) Check OCR line bounding boxes
                            for ln in ocr_lines_by_page.get(p_idx + 1, []):
                                if val_search in ln.get("text", ""):
                                    bx = ln.get("bbox") or [0.0, 0.0, 0.0, 0.0]
                                    if bx != [0.0, 0.0, 0.0, 0.0]:
                                        bbox = bx
                                        ev_score = 0.85
                                        ev_status = "OCR_COORDINATE_VERIFIED"
                                        page_num = p_idx + 1
                                        break
                            if bbox != [0.0, 0.0, 0.0, 0.0]:
                                break

                if raw_val_str is not None and str(raw_val_str).strip() != "":
                    citations.append(
                        SourceCitation(
                            field_name=raw_label,
                            page_number=page_num,
                            bounding_box=bbox,
                            raw_text=str(raw_val_str),
                            evidence_score=ev_score,
                            evidence_status=ev_status,
                            document_name=file_name,
                        )
                    )
                field_evidence.append(
                    make_field_evidence(
                        field_key=field_key,
                        raw_label=raw_label,
                        raw_source_text=full_match or raw_val_str,
                        normalized_value=norm_val,
                        filename=file_name,
                        page_number=page_num,
                        bounding_box=bbox,
                        table_row=table_row,
                        extraction_method=extraction_method,
                        parser_version=PARSER_VERSION,
                        processing_status=ev_status if norm_val is not None else "MISSING_IN_SOURCE",
                    )
                )
                if track_score:
                    field_scores.append(ev_score)
                return ev_score

            def find_table_kv(label_patterns: List[str]) -> Optional[Tuple[str, int, int]]:
                for p_idx, rows in tables_by_page:
                    for r_idx, row in enumerate(rows):
                        for c_idx, cell_val in enumerate(row):
                            c_clean = (cell_val or "").strip()
                            for pat in label_patterns:
                                if re.search(pat, c_clean, re.IGNORECASE):
                                    if c_idx + 1 < len(row):
                                        adj = (row[c_idx + 1] or "").strip()
                                        if adj and adj.lower() not in ("-", "na", "n/a") and not re.search(
                                            r"^(?:Name\s*and\s*address|PAN\s*of|Assessment\s*Year|Certificate\s*No|Last\s*updated|FY|AY)",
                                            adj,
                                            re.IGNORECASE,
                                        ):
                                            return adj, p_idx, r_idx + 1
                                    if r_idx + 1 < len(rows) and c_idx < len(rows[r_idx + 1]):
                                        below = (rows[r_idx + 1][c_idx] or "").strip()
                                        if below and below.lower() not in ("-", "na", "n/a"):
                                            return below, p_idx, r_idx + 2
                return None

            def extract_text_label_value(label_regex: str) -> Optional[str]:
                lines = _strip_test_boilerplate(all_text.splitlines())
                for i, ln in enumerate(lines):
                    m = re.match(rf"^(?:{label_regex})\s*[:\-]?\s*(.*)$", ln, re.IGNORECASE)
                    if m:
                        inline = (m.group(1) or "").strip()
                        if inline:
                            return inline
                        if i + 1 < len(lines):
                            nxt = lines[i + 1].strip()
                            if nxt and not re.match(r"^(?:Certificate|Last\s*updated|Name\s*and|PAN\s*of|TAN\s*of|Assessment|CIT|Period|Summary|Employee|Employer|FY|AY)\b", nxt, re.IGNORECASE):
                                return nxt
                return None

            # 1. Extract Metadata (Certificate No, Deductor/Employer, Deductee/Employee, PAN, TAN, AY, Period)
            cert_kv = find_table_kv([r"Certificate\s*No\.?", r"Certificate\s*reference"])
            cert_no = cert_kv[0].splitlines()[0].strip() if cert_kv else extract_text_label_value(r"Certificate\s*(?:No\.?|reference)")

            last_upd_kv = find_table_kv([r"Last\s*updated\s*on"])
            last_updated = last_upd_kv[0].splitlines()[0].strip() if last_upd_kv else extract_text_label_value(r"Last\s*updated\s*on")

            cit_kv = find_table_kv([r"CIT\s*\(TDS\)\s*jurisdiction"])
            cit_jurisdiction = cit_kv[0].splitlines()[0].strip() if cit_kv else extract_text_label_value(r"CIT\s*\(TDS\)\s*jurisdiction")

            emp_tan_kv = find_table_kv([r"Employer\s*TAN", r"TAN\s*of\s*(?:the\s*)?(?:Deductor|Employer)"])
            emp_tan: Optional[str] = None
            if emp_tan_kv:
                tm = re.search(r"([A-Z]{4}[0-9]{5}[A-Z0-9])", emp_tan_kv[0].upper())
                if tm:
                    emp_tan = tm.group(1)
            if not emp_tan:
                tm_txt = re.search(r"TAN\s*(?:of\s*(?:the\s*)?(?:Deductor|Employer))?[^\nA-Z0-9]{0,24}([A-Z]{4}[0-9]{5}[A-Z])", all_text, re.IGNORECASE)
                emp_tan = tm_txt.group(1).upper() if tm_txt else None

            emp_pan_kv = find_table_kv([r"Employer\s*PAN", r"PAN\s*of\s*(?:the\s*)?(?:Deductor|Employer)"])
            emp_pan: Optional[str] = None
            if emp_pan_kv:
                pm = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", emp_pan_kv[0].upper())
                if pm and "NOT ALLOTTED" not in emp_pan_kv[0].upper():
                    emp_pan = pm.group(1)
            else:
                pm_txt = re.search(r"PAN\s*of\s*(?:the\s*)?(?:Deductor|Employer)[^\nA-Z0-9]{0,24}([A-Z]{5}[0-9]{4}[A-Z])", all_text, re.IGNORECASE)
                emp_pan = pm_txt.group(1).upper() if pm_txt else None

            ee_pan_kv = find_table_kv([r"Employee\s*PAN", r"PAN\s*of\s*(?:the\s*)?(?:Employee|Deductee)", r"^PAN$"])
            ee_pan: Optional[str] = None
            if ee_pan_kv:
                pm = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", ee_pan_kv[0].upper())
                if pm:
                    ee_pan = pm.group(1)
            if not ee_pan:
                ee_m = re.search(
                    r"PAN\s*(?:of\s*(?:the\s*)?(?:Employee|Deductee|Transferor(?:\s*\(Seller\))?))?[^\nA-Z0-9]{0,24}([A-Z]{5}[0-9]{4}[A-Z]|DEMO-[0-9]{2})",
                    all_text,
                    re.IGNORECASE,
                )
                if ee_m:
                    ee_pan = ee_m.group(1).upper()
                else:
                    all_pans = re.findall(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", all_text.upper())
                    non_emp = [p for p in all_pans if p != emp_pan]
                    ee_pan = non_emp[0] if non_emp else (all_pans[0] if all_pans else None)

            emp_name_kv = find_table_kv([
                r"Employer\s*name",
                r"Deductor\s*name",
                r"Name\s*and\s*address\s*of\s*(?:the\s*)?(?:deductor|employer)",
                r"Name\s*of\s*(?:the\s*)?(?:Employer|Deductor)",
                r"^Employer$",
                r"^Deductor$",
            ])
            emp_name: Optional[str] = None
            emp_address: Optional[str] = None
            if emp_name_kv:
                parts = [p.strip() for p in emp_name_kv[0].splitlines() if p.strip()]
                if parts:
                    emp_name = parts[0]
                    if len(parts) > 1:
                        emp_address = ", ".join(parts[1:])
            if not emp_name:
                m_emp = re.search(
                    r"(?:Name\s*(?:and\s*Address)?\s*of\s*(?:the\s*)?(?:Employer|Deductor)|Employer)\s*[:\-\n]\s*([^\n]+)",
                    all_text,
                    re.IGNORECASE,
                )
                if m_emp:
                    cand = m_emp.group(1).strip()
                    if cand and not re.match(r"^(?:AY|FY|PAN|TAN|Certificate)\b", cand, re.IGNORECASE):
                        emp_name = cand

            # Split employer name & address if single line joined Training address
            if emp_name and not emp_address and "Training address" in emp_name:
                idx = emp_name.find("Training address")
                emp_address = emp_name[idx:].strip()
                emp_name = emp_name[:idx].strip(" ,-")

            ee_name_kv = find_table_kv([
                r"Employee\s*name",
                r"Name\s*and\s*address\s*of\s*(?:the\s*)?(?:employee|deductee)",
                r"Name\s*of\s*(?:the\s*)?(?:Employee|Deductee)",
                r"^Employee$",
                r"^Deductee$",
            ])
            ee_name: Optional[str] = None
            ee_address: Optional[str] = None
            if ee_name_kv:
                parts = [p.strip() for p in ee_name_kv[0].splitlines() if p.strip()]
                if parts:
                    ee_name = parts[0]
                    if len(parts) > 1:
                        ee_address = ", ".join(parts[1:])
            if not ee_name:
                m_ee = re.search(
                    r"(?:Name\s*(?:and\s*Address)?\s*of\s*(?:the\s*)?(?:Employee|Deductee)|Employee)\s*[:\-\n]\s*([^\n]+)",
                    all_text,
                    re.IGNORECASE,
                )
                if m_ee:
                    ee_name = m_ee.group(1).strip()
            if ee_name and not ee_address and "Training Address" in ee_name:
                idx = ee_name.find("Training Address")
                ee_address = ee_name[idx:].strip()
                ee_name = ee_name[:idx].strip(" ,-")

            ay_kv = find_table_kv([r"Assessment\s*Year", r"^AY$"])
            ay_m = re.search(r"([0-9]{4}\s*-\s*[0-9]{2,4})", ay_kv[0]) if ay_kv else None
            if not ay_m:
                ay_m = re.search(r"(?:Assessment\s*Year|\bAY)\s*[:\-\n/\s]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
            ay = ay_m.group(1).replace(" ", "") if ay_m else "2025-26"

            fy_kv = find_table_kv([r"Financial\s*Year", r"^FY$"])
            fy_m = re.search(r"([0-9]{4}\s*-\s*[0-9]{2,4})", fy_kv[0]) if fy_kv else None
            if not fy_m:
                fy_m = re.search(r"(?:Financial\s*Year|\bFY)\s*[:\-\n/]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
            fy = fy_m.group(1).replace(" ", "") if fy_m else None

            period_from: Optional[str] = None
            period_to: Optional[str] = None
            period_kv = find_table_kv([r"Period\s*(?:with\s*the\s*employer|from\s*/\s*to)"])
            period_str = period_kv[0] if period_kv else all_text
            pm_period = re.search(
                r"(\d{2}[/-](?:\d{2}|[A-Za-z]{3})[/-]\d{4})\s*(?:to|[-–])\s*(\d{2}[/-](?:\d{2}|[A-Za-z]{3})[/-]\d{4})",
                period_str,
                re.IGNORECASE,
            )
            if pm_period:
                period_from, period_to = pm_period.group(1).strip(), pm_period.group(2).strip()

            # Helper returning Optional[float] (None if missing, 0.0 ONLY if source explicitly has 0!)
            def extract_part_b_amount(
                *,
                field_key: str,
                label: str,
                table_row_patterns: List[str],
                text_patterns: List[str],
                col_choice: str = "last",  # "last" | "gross" | "qualifying" | "deductible"
                track_score: bool = False,
            ) -> Optional[float]:
                # Pass A: Inline text patterns
                for p_idx, p_text in enumerate(page_texts):
                    for pat in text_patterns:
                        m = re.search(pat, p_text, re.IGNORECASE)
                        if m:
                            raw_s = m.group(1).strip()
                            val = parse_inr_optional(raw_s)
                            if val is not None:
                                add_citation_and_evidence(
                                    field_key=field_key,
                                    raw_label=label,
                                    raw_val_str=raw_s,
                                    norm_val=val,
                                    preferred_page=p_idx,
                                    full_match=m.group(0),
                                    track_score=track_score,
                                )
                                return val

                # Pass B: pdfplumber structured tables across all pages
                for p_idx, rows in tables_by_page:
                    # Detect multi-column Chapter VI-A layout header if present
                    tbl_hdr = " ".join(" ".join(r) for r in rows[:3]).lower()
                    has_gross_ded_cols = "gross amount" in tbl_hdr and "deductible amount" in tbl_hdr
                    has_qual_col = "qualifying amount" in tbl_hdr
                    for r_idx, row in enumerate(rows):
                        joined = " ".join(c for c in row if c)
                        if any(re.search(tp, joined, re.IGNORECASE) for tp in table_row_patterns):
                            numeric_cells: List[Tuple[str, float]] = []
                            for c in row:
                                cn = extract_clean_cell_number(c)
                                if cn is not None:
                                    nv = parse_inr_optional(cn)
                                    if nv is not None:
                                        numeric_cells.append((cn, nv))
                            # Ignore leading section/item serial number cell if row[0] is pure item number like "1", "11", "12"
                            if row and re.fullmatch(r"\d{1,2}\.?", (row[0] or "").strip()) and numeric_cells:
                                first_cn = (row[0] or "").strip().rstrip(".")
                                if numeric_cells[0][0] == first_cn and len(numeric_cells) >= 2:
                                    numeric_cells = numeric_cells[1:]
                            if numeric_cells:
                                chosen_cn, chosen_val = numeric_cells[-1]
                                if has_gross_ded_cols and col_choice == "gross" and len(numeric_cells) >= 2:
                                    chosen_cn, chosen_val = numeric_cells[0]
                                elif has_qual_col and col_choice == "qualifying" and len(numeric_cells) >= 3:
                                    chosen_cn, chosen_val = numeric_cells[1]
                                add_citation_and_evidence(
                                    field_key=field_key,
                                    raw_label=label,
                                    raw_val_str=chosen_cn,
                                    norm_val=chosen_val,
                                    preferred_page=p_idx,
                                    full_match=joined,
                                    table_row=r_idx + 1,
                                    track_score=track_score,
                                )
                                return chosen_val

                # Pass C: plain multi-line fallback on page_texts (label on line i, amount on line i+1)
                for p_idx, p_text in enumerate(page_texts):
                    p_lines = _strip_test_boilerplate(p_text.splitlines())
                    for i, ln in enumerate(p_lines):
                        if any(re.search(tp, ln, re.IGNORECASE) for tp in table_row_patterns):
                            for offset in (1, 2):
                                if i + offset < len(p_lines):
                                    cand = p_lines[i + offset].strip()
                                    val = parse_inr_optional(cand)
                                    if val is not None:
                                        add_citation_and_evidence(
                                            field_key=field_key,
                                            raw_label=label,
                                            raw_val_str=cand,
                                            norm_val=val,
                                            preferred_page=p_idx,
                                            full_match=f"{ln} -> {cand}",
                                            track_score=track_score,
                                        )
                                        return val

                add_citation_and_evidence(
                    field_key=field_key,
                    raw_label=label,
                    raw_val_str=None,
                    norm_val=None,
                    preferred_page=0,
                    track_score=track_score,
                )
                return None

            amt_grp = r"(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)"

            # 2. Extract Quarterly Rows & Form 24G BIN / CIN Challan Records (Part A / Form 16A)
            quarters: List[TDSQuarterRecord] = []
            q_matches = re.findall(
                r"\((Q[1-4])\)[^\n]*?Amount\s*Paid\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)[^\n]*?Tax\s*Deducted\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)[^\n]*?Tax\s*Deposited\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            )
            for q_code, paid_s, ded_s, dep_s in q_matches:
                quarters.append(
                    TDSQuarterRecord(
                        quarter=q_code.upper(),
                        amount_paid_credited=parse_inr_optional(paid_s) or 0.0,
                        tax_deducted=parse_inr_optional(ded_s) or 0.0,
                        tax_deposited=parse_inr_optional(dep_s) or 0.0,
                    )
                )

            bin_records: List[Dict[str, Any]] = []
            cin_records: List[Dict[str, Any]] = []
            reported_annual_totals: Dict[str, Optional[float]] = {
                "amount_paid_credited": None,
                "tax_deducted": None,
                "tax_deposited": None,
                "bin_total_tax_deposited": None,
                "cin_total_tax_deposited": None,
            }
            form16a_payment_rows: List[Dict[str, Any]] = []

            if not quarters:
                spec_q_kv = find_table_kv([r"^Quarter$"])
                spec_q = (
                    spec_q_kv[0].strip().upper()
                    if spec_q_kv and re.match(r"^Q[1-4]$", spec_q_kv[0].strip(), re.IGNORECASE)
                    else None
                )
                seen_q = set()
                for p_idx, rows in tables_by_page:
                    tbl_hdr = " ".join(" ".join(r) for r in rows[:2]).lower() if rows else ""
                    has_paid_col = "amount paid" in tbl_hdr or "paid / credited" in tbl_hdr
                    for r_idx, row in enumerate(rows):
                        if not row:
                            continue
                        row_first = (row[0] or "").strip()
                        qm = re.match(r"^(Q[1-4])\b", row_first, re.IGNORECASE)
                        is_date_pay_row = (
                            is_form_16a
                            and has_paid_col
                            and "tax deducted" in tbl_hdr
                            and bool(re.match(r"^\d{4}-\d{2}-\d{2}$|^\d{2}[/-]\d{2}[/-]\d{4}$", row_first))
                        )
                        if qm or is_date_pay_row:
                            if qm:
                                q_code = qm.group(1).upper()
                            else:
                                q_code = spec_q
                                if not q_code:
                                    mm_m = re.search(r"^\d{4}-(\d{2})-", row_first)
                                    m_num = int(mm_m.group(1)) if mm_m else 4
                                    q_code = "Q1" if m_num in (4, 5, 6) else ("Q2" if m_num in (7, 8, 9) else ("Q3" if m_num in (10, 11, 12) else "Q4"))
                            if q_code in seen_q:
                                continue
                            nums = []
                            for c in row[1:]:
                                cn = extract_clean_cell_number(c)
                                if cn:
                                    v = parse_inr_optional(cn)
                                    if v is not None:
                                        nums.append(v)
                            if len(nums) >= 2:
                                if is_form_16a and not has_paid_col and len(nums) == 2:
                                    paid_v, ded_v, dep_v = 0.0, nums[0], nums[1]
                                else:
                                    paid_v = nums[0]
                                    ded_v = nums[1]
                                    dep_v = nums[2] if len(nums) >= 3 else ded_v
                                receipt_no = next(
                                    (
                                        c.splitlines()[-1].strip()
                                        for c in row[1:]
                                        if re.match(r"^[A-Z0-9\-]{6,20}$", (c or "").splitlines()[-1].strip())
                                        and not extract_clean_cell_number(c)
                                    ),
                                    None,
                                )
                                quarters.append(
                                    TDSQuarterRecord(
                                        quarter=q_code,
                                        receipt_number=receipt_no,
                                        amount_paid_credited=paid_v,
                                        tax_deducted=ded_v,
                                        tax_deposited=dep_v,
                                    )
                                )
                                seen_q.add(q_code)
                                add_citation_and_evidence(
                                    field_key=f"part_a.quarter_{q_code}",
                                    raw_label=f"Quarter {q_code} TDS",
                                    raw_val_str=str(int(dep_v) if dep_v == int(dep_v) else dep_v),
                                    norm_val={"quarter": q_code, "receipt": receipt_no, "paid": paid_v, "deducted": ded_v, "deposited": dep_v},
                                    preferred_page=p_idx,
                                    full_match=" | ".join(row),
                                    table_row=r_idx + 1,
                                )
                        elif row_first.lower().startswith("total") and ("amount paid" in tbl_hdr or "tax deducted" in tbl_hdr):
                            nums = []
                            for c in row[1:]:
                                cn = extract_clean_cell_number(c)
                                if cn:
                                    v = parse_inr_optional(cn)
                                    if v is not None:
                                        nums.append(v)
                            if len(nums) >= 3 and has_paid_col:
                                reported_annual_totals["amount_paid_credited"] = nums[0]
                                reported_annual_totals["tax_deducted"] = nums[1]
                                reported_annual_totals["tax_deposited"] = nums[2]
                            elif len(nums) >= 1 and "24g" in tbl_hdr:
                                reported_annual_totals["bin_total_tax_deposited"] = nums[-1]
                            elif len(nums) >= 1 and ("bsr" in tbl_hdr or "challan" in tbl_hdr):
                                reported_annual_totals["cin_total_tax_deposited"] = nums[-1]

            # Plain line fallback for Q1..Q4 and Total row (supports both space-aligned and pipe-delimited TRACES tables)
            if not quarters:
                seen_q = set()
                for line in all_text.splitlines():
                    qm_plain = re.match(
                        r"^\s*(Q[1-4])\b(?:\s*(?:\|\s*)?(?:19[2345][A-Z]?|206C|[A-Z0-9\-]{6,20}))?\s*(?:\|\s*|\s+)(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(?:\|\s*|\s+)(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)(?:\s*(?:\|\s*|\s+)(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?))?",
                        line,
                        re.IGNORECASE,
                    )
                    if qm_plain:
                        q_code, paid_s, ded_s, dep_s = qm_plain.groups()
                        q_up = q_code.upper()
                        if q_up in seen_q:
                            continue
                        seen_q.add(q_up)
                        ded_v = parse_inr_optional(ded_s) or 0.0
                        dep_v = parse_inr_optional(dep_s) if dep_s else ded_v
                        quarters.append(
                            TDSQuarterRecord(
                                quarter=q_up,
                                amount_paid_credited=parse_inr_optional(paid_s) or 0.0,
                                tax_deducted=ded_v,
                                tax_deposited=dep_v or 0.0,
                            )
                        )
                        continue
                    tm_plain = re.match(
                        r"^\s*Total\s*(?:\(Rs\.?\))?\s*(?:\|\s*|\s+)(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(?:\|\s*|\s+)(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)(?:\s*(?:\|\s*|\s+)(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?))?",
                        line,
                        re.IGNORECASE,
                    )
                    if tm_plain and reported_annual_totals["tax_deducted"] is None:
                        t_paid_s, t_ded_s, t_dep_s = tm_plain.groups()
                        reported_annual_totals["amount_paid_credited"] = parse_inr_optional(t_paid_s)
                        reported_annual_totals["tax_deducted"] = parse_inr_optional(t_ded_s)
                        reported_annual_totals["tax_deposited"] = parse_inr_optional(t_dep_s) if t_dep_s else reported_annual_totals["tax_deducted"]

            # Parse Form 24G / BIN tables, CIN challan tables, and Form 16A Summary of Payment tables
            for p_idx, rows in tables_by_page:
                tbl_hdr = " ".join(" ".join(r) for r in rows[:3]).lower() if rows else ""
                is_bin_tbl = "24g" in tbl_hdr or "ddo serial" in tbl_hdr or "voucher date" in tbl_hdr
                is_cin_tbl = "bsr code" in tbl_hdr or "challan serial" in tbl_hdr
                is_16a_pay_tbl = is_form_16a and ("nature of payment" in tbl_hdr or "deductee reference" in tbl_hdr)

                for r_idx, row in enumerate(rows):
                    if not row:
                        continue
                    r_first = (row[0] or "").strip()
                    r_join_low = " ".join(row).lower()
                    if is_bin_tbl:
                        if r_first.lower().startswith("total"):
                            for c in reversed(row):
                                nv = parse_inr_optional(extract_clean_cell_number(c) or c)
                                if nv is not None:
                                    reported_annual_totals["bin_total_tax_deposited"] = nv
                                    break
                        elif re.fullmatch(r"\d+", r_first) and len(row) >= 5:
                            amt_v = parse_inr_optional(extract_clean_cell_number(row[1]) or row[1])
                            if amt_v is not None:
                                bin_records.append(
                                    {
                                        "sl_no": int(r_first),
                                        "tax_deposited": amt_v,
                                        "form_24g_receipt": row[2],
                                        "ddo_serial": row[3],
                                        "transfer_voucher_date": row[4],
                                        "matching_status": row[5] if len(row) > 5 else None,
                                        "page_number": p_idx + 1,
                                        "table_row": r_idx + 1,
                                    }
                                )
                    elif is_cin_tbl:
                        if r_first.lower().startswith("total"):
                            for c in reversed(row):
                                nv = parse_inr_optional(extract_clean_cell_number(c) or c)
                                if nv is not None:
                                    reported_annual_totals["cin_total_tax_deposited"] = nv
                                    break
                        elif re.fullmatch(r"\d+", r_first) and len(row) >= 5 and "not applicable" not in r_join_low:
                            amt_v = parse_inr_optional(extract_clean_cell_number(row[1]) or row[1])
                            if amt_v is not None:
                                cin_records.append(
                                    {
                                        "sl_no": int(r_first),
                                        "tax_deposited": amt_v,
                                        "bsr_code": row[2],
                                        "date_of_deposit": row[3],
                                        "challan_serial": row[4],
                                        "matching_status": row[5] if len(row) > 5 else None,
                                        "page_number": p_idx + 1,
                                        "table_row": r_idx + 1,
                                    }
                                )
                    elif is_16a_pay_tbl:
                        if re.fullmatch(r"\d+", r_first) and len(row) >= 5:
                            paid_v = parse_inr_optional(extract_clean_cell_number(row[1]) or row[1])
                            sec_m = re.search(r"\b(19[2345][A-Z]{0,2})\b", row[2].upper())
                            form16a_payment_rows.append(
                                {
                                    "sl_no": int(r_first),
                                    "amount_paid_credited": paid_v,
                                    "nature_of_payment": row[2],
                                    "section": sec_m.group(1) if sec_m else None,
                                    "deductee_reference": row[3],
                                    "payment_date": row[4],
                                    "page_number": p_idx + 1,
                                    "table_row": r_idx + 1,
                                }
                            )

            # Fallback BIN extraction from plain text when OCR/borderless table lacks grid lines
            if has_part_a and not bin_records:
                for m in re.finditer(
                    r"^\s*(\d{1,2})\s+(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s+([A-Z0-9\-]*24G[A-Z0-9\-]*|[A-Z]{2,6}\d+[A-Z0-9]*)\s+([A-Z0-9\-]+)\s+(\d{2}/\d{2}/\d{4})\s+([^\n]+)$",
                    all_text,
                    re.MULTILINE | re.IGNORECASE,
                ):
                    sl_s, amt_s, rcp, ddo, dt_s, mstat = m.groups()
                    nv = parse_inr_optional(amt_s)
                    if nv is not None:
                        bin_records.append(
                            {
                                "sl_no": int(sl_s),
                                "tax_deposited": nv,
                                "form_24g_receipt": rcp.strip(),
                                "ddo_serial": ddo.strip(),
                                "transfer_voucher_date": dt_s.strip(),
                                "matching_status": mstat.strip(),
                            }
                        )

            # Determine Part A totals independently
            total_tds: float = 0.0
            total_tds_deducted: Optional[float] = reported_annual_totals["tax_deducted"]
            total_tds_deposited: Optional[float] = reported_annual_totals["tax_deposited"]

            if is_form_16a and quarters:
                total_tds_deducted = round(sum(q.tax_deducted for q in quarters), 2)
                total_tds_deposited = round(sum(q.tax_deposited for q in quarters), 2)
                total_tds = total_tds_deposited
            else:
                if total_tds_deducted is None:
                    total_tds_deducted = extract_part_b_amount(
                        field_key="part_a.total_tax_deducted",
                        label="Total TDS Deducted",
                        table_row_patterns=[r"Total\s*TDS\s*deducted", r"Total\s*tax\s*deducted"],
                        text_patterns=[rf"(?:Total\s*tax\s*deducted(?:\s*at\s*source)?|Net\s*tax\s*deducted(?:\s*at\s*source)?|Total\s*TDS\s*deducted)[^:\n]*:\s*{amt_grp}"],
                        track_score=has_part_a and not is_form_16a,
                    )
                if total_tds_deposited is None and reported_annual_totals["bin_total_tax_deposited"] is not None:
                    total_tds_deposited = reported_annual_totals["bin_total_tax_deposited"]
                if quarters:
                    if total_tds_deducted is None or total_tds_deducted == 0.0:
                        total_tds_deducted = round(sum(q.tax_deducted for q in quarters), 2)
                    if total_tds_deposited is None or total_tds_deposited == 0.0:
                        total_tds_deposited = round(sum(q.tax_deposited for q in quarters), 2)
                total_tds = float(total_tds_deposited if total_tds_deposited is not None else (total_tds_deducted or 0.0))

            if total_tds > 0:
                add_citation_and_evidence(
                    field_key="part_a.total_tax_deposited" if not is_form_16a else "form_16a.tax_deposited",
                    raw_label="Total TDS Deposited",
                    raw_val_str=f"{int(round(total_tds)):,}" if abs(total_tds - round(total_tds)) < 0.01 else f"{total_tds:,.2f}",
                    norm_val=total_tds,
                    preferred_page=0,
                    track_score=is_form_16a,
                )

            # 3. Extract Form 16 Part B Salary, Exemptions, Sec 16, Chapter VI-A, Employer Tax Computation
            part_b_raw: Dict[str, Any] = {}
            chapter_via_list: List[ChapterVIAItem] = []
            chapter_via_full: List[Dict[str, Any]] = []
            employer_tax_comp: Dict[str, Any] = {}

            if has_part_b:
                # Section A: Opting out of 115BAC(1A)?
                opt_kv = find_table_kv([r"Opting\s*out\s*of\s*taxation\s*u/s\s*115BAC"])
                opting_out = opt_kv[0].strip().upper() if opt_kv else extract_text_label_value(r"Opting\s*out\s*of\s*taxation\s*u/s\s*115BAC\(1A\)\??")

                s17_1 = extract_part_b_amount(
                    field_key="part_b.salary_us_17_1",
                    label="Salary u/s 17(1)",
                    table_row_patterns=[r"Salary\s*under\s*section\s*17\(1\)", r"17\(1\)", r"Gross\s*Salary"],
                    text_patterns=[rf"Salary\s*as\s*per\s*provisions\s*contained\s*in\s*sec(?:tion)?\s*17\(1\)[^:\n]*:\s*{amt_grp}", rf"Salary\s*under\s*section\s*17\(1\)[^:\n]*[:\s]+{amt_grp}"],
                    track_score=True,
                )
                s17_2 = extract_part_b_amount(
                    field_key="part_b.perquisites_us_17_2",
                    label="Perquisites u/s 17(2)",
                    table_row_patterns=[r"Perquisites\s*under\s*section\s*17\(2\)", r"17\(2\)"],
                    text_patterns=[rf"Value\s*of\s*perquisites\s*(?:under\s*)?(?:u/s|sec(?:tion)?)?\s*17\(2\)[^:\n]*:\s*{amt_grp}"],
                    track_score=True,
                )
                s17_3 = extract_part_b_amount(
                    field_key="part_b.profits_in_lieu_us_17_3",
                    label="Profits in lieu u/s 17(3)",
                    table_row_patterns=[r"Profits\s*in\s*lieu\s*of\s*salary\s*under\s*section\s*17\(3\)", r"17\(3\)"],
                    text_patterns=[rf"Profits\s*in\s*lieu\s*of\s*salary\s*(?:under\s*)?(?:u/s|sec(?:tion)?)?\s*17\(3\)[^:\n]*:\s*{amt_grp}"],
                    track_score=True,
                )
                reported_gross = extract_part_b_amount(
                    field_key="part_b.gross_salary",
                    label="Total gross salary",
                    table_row_patterns=[r"Total\s*gross\s*salary", r"Total\s*\(a\)\s*\+\s*\(b\)"],
                    text_patterns=[rf"Total\s*gross\s*salary\s*[:\-]?\s*{amt_grp}"],
                )
                if reported_gross is None and any(v is not None for v in (s17_1, s17_2, s17_3)):
                    reported_gross = round((s17_1 or 0.0) + (s17_2 or 0.0) + (s17_3 or 0.0), 2)

                # Optional salary component breakups (must NEVER be added on top of 17(1) gross_salary)
                comp_basic = extract_part_b_amount(field_key="part_b.basic_pay", label="Basic pay", table_row_patterns=[r"\bBasic\s*(?:Pay|Salary)\b"], text_patterns=[rf"\bBasic\s*(?:Pay|Salary)\s*[:\-]?\s*{amt_grp}"])
                comp_da = extract_part_b_amount(field_key="part_b.dearness_allowance", label="Dearness allowance", table_row_patterns=[r"\bDearness\s*Allowance\b", r"\bDA\b"], text_patterns=[rf"\bDearness\s*Allowance\s*[:\-]?\s*{amt_grp}"])
                comp_hra_rec = extract_part_b_amount(field_key="part_b.hra_received", label="HRA received", table_row_patterns=[r"^House\s*rent\s*allowance$"], text_patterns=[rf"^House\s*rent\s*allowance\s*[:\-]?\s*{amt_grp}"])
                comp_other_allow = extract_part_b_amount(field_key="part_b.other_allowances", label="Other taxable allowances", table_row_patterns=[r"Other\s*taxable\s*allowance"], text_patterns=[rf"Other\s*taxable\s*allowance\s*[:\-]?\s*{amt_grp}"])

                # Section 10 exemptions
                ex_10_5 = extract_part_b_amount(field_key="part_b.lta_us_10_5", label="Travel concession 10(5)", table_row_patterns=[r"10\(5\)", r"Travel\s*concession"], text_patterns=[rf"(?:Leave\s*Travel\s*Assistance|LTA|10\(5\))[^:\n]*:\s*{amt_grp}"])
                ex_10_13a = extract_part_b_amount(field_key="part_b.hra_us_10_13a", label="HRA exemption 10(13A)", table_row_patterns=[r"10\(13A\)", r"House\s*rent\s*allowance\s*exemption"], text_patterns=[rf"(?:House\s*Rent\s*Allowance|HRA\s*exemption|10\(13A\))[^:\n]*:\s*{amt_grp}"])
                ex_10_14 = extract_part_b_amount(field_key="part_b.special_allowances_10_14", label="Special allowances 10(14)", table_row_patterns=[r"10\(14\)"], text_patterns=[rf"10\(14\)[^:\n]*:\s*{amt_grp}"])
                ex_10_total = extract_part_b_amount(field_key="part_b.total_exempt_allowances", label="Total exemption u/s 10", table_row_patterns=[r"Total\s*exemption\s*under\s*section\s*10"], text_patterns=[rf"Total\s*exemption\s*under\s*section\s*10[^:\n]*:\s*{amt_grp}"])
                if ex_10_total is None and any(v is not None for v in (ex_10_5, ex_10_13a, ex_10_14)):
                    ex_10_total = round((ex_10_5 or 0.0) + (ex_10_13a or 0.0) + (ex_10_14 or 0.0), 2)

                # Section 16 deductions
                std_ded = extract_part_b_amount(
                    field_key="part_b.standard_deduction_us_16ia",
                    label="Standard Deduction u/s 16(ia)",
                    table_row_patterns=[r"16\(ia\)", r"Standard\s*deduction"],
                    text_patterns=[rf"Standard\s*deduction\s*(?:under\s*)?(?:u/s|sec(?:tion)?)?\s*16\(ia\)[^:\n]*:\s*{amt_grp}"],
                    track_score=True,
                )
                ent_allow = extract_part_b_amount(field_key="part_b.entertainment_allowance_us_16ii", label="Entertainment allowance 16(ii)", table_row_patterns=[r"16\(ii\)", r"Entertainment\s*allowance"], text_patterns=[rf"16\(ii\)[^:\n]*:\s*{amt_grp}"])
                prof_tax = extract_part_b_amount(
                    field_key="part_b.professional_tax_us_16iii",
                    label="Professional Tax u/s 16(iii)",
                    table_row_patterns=[r"16\(iii\)", r"Tax\s*on\s*employment", r"Professional\s*tax"],
                    text_patterns=[rf"(?:Tax\s*on\s*employment|Professional\s*tax)[^:\n]*:\s*{amt_grp}"],
                    track_score=True,
                )
                tot_sec16 = extract_part_b_amount(field_key="part_b.total_deductions_us_16", label="Total section 16 deductions", table_row_patterns=[r"Total\s*section\s*16\s*deductions"], text_patterns=[])
                if tot_sec16 is None and any(v is not None for v in (std_ded, ent_allow, prof_tax)):
                    tot_sec16 = round((std_ded or 0.0) + (ent_allow or 0.0) + (prof_tax or 0.0), 2)

                inc_salaries = extract_part_b_amount(
                    field_key="part_b.income_chargeable_under_salaries",
                    label="Income chargeable under Salaries",
                    table_row_patterns=[r"Income\s*chargeable\s*under\s*(?:the\s*head\s*)?Salaries"],
                    text_patterns=[rf"Income\s*chargeable\s*under\s*(?:the\s*head\s*)?Salaries[^:\n]*:\s*{amt_grp}"],
                    track_score=False,
                )
                if inc_salaries is None and reported_gross is not None:
                    inc_salaries = max(0.0, round(reported_gross - (ex_10_total or 0.0) - (tot_sec16 or 0.0), 2))

                hp_inc = extract_part_b_amount(field_key="part_b.income_from_house_property", label="House property income reported", table_row_patterns=[r"House\s*property\s*income"], text_patterns=[])
                oth_inc = extract_part_b_amount(field_key="part_b.income_from_other_sources", label="Other sources offered to employer", table_row_patterns=[r"Other\s*sources\s*offered\s*to\s*employer"], text_patterns=[])
                gti = extract_part_b_amount(field_key="part_b.gross_total_income", label="Gross total income (employer calculation)", table_row_patterns=[r"Gross\s*total\s*income"], text_patterns=[])
                if gti is None and inc_salaries is not None:
                    gti = round(inc_salaries + (hp_inc or 0.0) + (oth_inc or 0.0), 2)

                # Chapter VI-A items with BOTH gross_amount & deductible_amount
                ch6_defs = [
                    ("80C", r"\b80C\s*-|\b(?:Section|u/s)\s*80C\b", r"(?:Section|u/s)\s*80C\b[^:\n]*:\s*" + amt_grp),
                    ("80CCC", r"\b80CCC\b", r"80CCC[^:\n]*:\s*" + amt_grp),
                    ("80CCD(1)", r"\b80CCD\(1\)", r"80CCD\(1\)[^:\n]*:\s*" + amt_grp),
                    ("80CCD(1)+80C", r"Combined\s*80C", ""),
                    ("80CCD(1B)", r"80CCD\(1B\)", r"80CCD\(1B\)[^:\n]*:\s*" + amt_grp),
                    ("80CCD(2)", r"80CCD\(2\)", r"80CCD\(2\)[^:\n]*:\s*" + amt_grp),
                    ("80D", r"\b80D\b", r"(?:Section|u/s)\s*80D\b[^:\n]*:\s*" + amt_grp),
                    ("80E", r"\b80E\b", r"(?:Section|u/s)\s*80E\b[^:\n]*:\s*" + amt_grp),
                    ("80G", r"\b80G\b", r"(?:Section|u/s)\s*80G\b[^:\n]*:\s*" + amt_grp),
                    ("80TTA", r"\b80TTA\b", r"(?:Section|u/s)\s*80TTA\b[^:\n]*:\s*" + amt_grp),
                ]
                for sec_code, row_pat, txt_pat in ch6_defs:
                    t_pats = [txt_pat] if txt_pat else []
                    g_val = extract_part_b_amount(
                        field_key=f"part_b.chapter_via.{sec_code}.gross",
                        label=f"Chapter VI-A {sec_code} Gross",
                        table_row_patterns=[row_pat],
                        text_patterns=t_pats,
                        col_choice="gross",
                    )
                    d_val = extract_part_b_amount(
                        field_key=f"part_b.chapter_via.{sec_code}.deductible",
                        label=f"Chapter VI-A {sec_code} Deductible",
                        table_row_patterns=[row_pat],
                        text_patterns=t_pats,
                        col_choice="deductible",
                    )
                    q_val = extract_part_b_amount(
                        field_key=f"part_b.chapter_via.{sec_code}.qualifying",
                        label=f"Chapter VI-A {sec_code} Qualifying",
                        table_row_patterns=[row_pat],
                        text_patterns=[],
                        col_choice="qualifying",
                    )
                    if g_val is not None or d_val is not None:
                        chapter_via_full.append(
                            {
                                "section": sec_code,
                                "gross_amount": g_val,
                                "qualifying_amount": q_val,
                                "deductible_amount": d_val,
                            }
                        )
                        if sec_code != "80CCD(1)+80C" and ((d_val or 0.0) > 0 or (g_val or 0.0) > 0):
                            chapter_via_list.append(
                                ChapterVIAItem(
                                    section=sec_code,
                                    gross_amount=g_val or 0.0,
                                    deductible_amount=d_val if d_val is not None else (g_val or 0.0),
                                )
                            )

                agg_ch6 = extract_part_b_amount(
                    field_key="part_b.total_chapter_via",
                    label="Aggregate deductible Chapter VI-A amount",
                    table_row_patterns=[r"Aggregate\s*deductible\s*Chapter\s*VI-A"],
                    text_patterns=[rf"Aggregate\s*deductible\s*Chapter\s*VI-A[^:\n]*:\s*{amt_grp}"],
                )
                if agg_ch6 is None:
                    agg_ch6 = round(sum(it.deductible_amount for it in chapter_via_list if it.section != "80CCD(1)+80C"), 2)

                taxable_inc = extract_part_b_amount(
                    field_key="part_b.total_taxable_income",
                    label="Total taxable income",
                    table_row_patterns=[r"Total\s*taxable\s*income"],
                    text_patterns=[rf"Total\s*taxable\s*income[^:\n]*:\s*{amt_grp}"],
                )
                if taxable_inc is None and gti is not None:
                    taxable_inc = max(0.0, round(gti - (agg_ch6 or 0.0), 2))

                # Employer-reported tax block (Items 13-19)
                tax_on_inc = extract_part_b_amount(
                    field_key="employer_tax_computation.tax_on_total_income",
                    label="Tax on total income",
                    table_row_patterns=[r"^13\s+Tax\s*on\s*total\s*income|Tax\s*on\s*total\s*income"],
                    text_patterns=[rf"Tax\s*on\s*total\s*income[^:\n]*:\s*{amt_grp}"],
                )
                rebate_87a = extract_part_b_amount(
                    field_key="employer_tax_computation.rebate_us_87a",
                    label="Rebate under section 87A",
                    table_row_patterns=[r"Rebate\s*under\s*section\s*87A"],
                    text_patterns=[],
                )
                surcharge = extract_part_b_amount(
                    field_key="employer_tax_computation.surcharge",
                    label="Surcharge",
                    table_row_patterns=[r"^15\s+Surcharge|^Surcharge$"],
                    text_patterns=[],
                )
                cess = extract_part_b_amount(
                    field_key="employer_tax_computation.health_and_education_cess",
                    label="Health and education cess @ 4%",
                    table_row_patterns=[r"Health\s*and\s*education\s*cess"],
                    text_patterns=[rf"Health\s*and\s*education\s*cess[^:\n]*:\s*{amt_grp}"],
                )
                tax_payable = extract_part_b_amount(
                    field_key="employer_tax_computation.tax_payable",
                    label="Tax payable (employer)",
                    table_row_patterns=[r"^17\s+Tax\s*payable|^Tax\s*payable$"],
                    text_patterns=[],
                )
                relief_89 = extract_part_b_amount(
                    field_key="employer_tax_computation.relief_us_89",
                    label="Relief under section 89",
                    table_row_patterns=[r"Relief\s*under\s*section\s*89"],
                    text_patterns=[],
                )
                net_tax_payable = extract_part_b_amount(
                    field_key="employer_tax_computation.net_tax_payable",
                    label="Net tax payable (employer)",
                    table_row_patterns=[r"Net\s*tax\s*payable"],
                    text_patterns=[rf"Net\s*tax\s*payable[^:\n]*:\s*{amt_grp}"],
                )

                employer_tax_comp = {
                    "is_employer_computation_only": True,
                    "note": "Employer-reported Sec 192 tax computation only; independent ITR computation may differ when other income/deductions apply.",
                    "opting_out_115bac": opting_out,
                    "total_taxable_income": taxable_inc,
                    "tax_on_total_income": tax_on_inc,
                    "rebate_us_87a": rebate_87a,
                    "surcharge": surcharge,
                    "health_and_education_cess": cess,
                    "tax_payable": tax_payable,
                    "relief_us_89": relief_89,
                    "net_tax_payable": net_tax_payable,
                }

                part_b_model = Form16PartB(
                    salary_us_17_1=s17_1 or 0.0,
                    perquisites_us_17_2=s17_2 or 0.0,
                    profits_in_lieu_us_17_3=s17_3 or 0.0,
                    gross_salary=reported_gross or 0.0,
                    hra_us_10_13a=ex_10_13a or 0.0,
                    lta_us_10_5=ex_10_5 or 0.0,
                    other_exempt_allowances=ex_10_14 or 0.0,
                    total_exempt_allowances=ex_10_total or 0.0,
                    net_salary_after_exemptions=max(0.0, round((reported_gross or 0.0) - (ex_10_total or 0.0), 2)),
                    standard_deduction_us_16ia=std_ded if std_ded is not None else 0.0,
                    entertainment_allowance_us_16ii=ent_allow or 0.0,
                    professional_tax_us_16iii=prof_tax or 0.0,
                    total_deductions_us_16=tot_sec16 if tot_sec16 is not None else 0.0,
                    income_chargeable_under_salaries=inc_salaries or 0.0,
                    income_from_house_property=hp_inc or 0.0,
                    income_from_other_sources=oth_inc or 0.0,
                    gross_total_income=gti or 0.0,
                    chapter_via_deductions=chapter_via_list,
                    total_chapter_via=agg_ch6 or 0.0,
                    total_taxable_income=taxable_inc or 0.0,
                    tax_on_total_income=tax_on_inc or 0.0,
                    rebate_us_87a=rebate_87a or 0.0,
                    surcharge=surcharge or 0.0,
                    health_and_education_cess=cess or 0.0,
                    relief_us_89=relief_89 or 0.0,
                    net_tax_payable=net_tax_payable if net_tax_payable is not None else total_tds,
                )
                part_b_raw = part_b_model.model_dump()
                part_b_raw.update(
                    {
                        "opting_out_115bac": opting_out,
                        "salary_components_optional": {
                            "basic_pay": comp_basic,
                            "dearness_allowance": comp_da,
                            "hra_received": comp_hra_rec,
                            "other_allowances": comp_other_allow,
                        },
                        "chapter_via_schedule": chapter_via_full,
                        "employer_reported_tax_computation": employer_tax_comp,
                    }
                )

            # 4. Build Final Payload Strictly Separated by Form Type
            extracted_payload: Dict[str, Any] = {
                "document_subtype": cls_info["subtype"],
                "classification": cls_info,
                "certificate_reference": cert_no,
                "last_updated_on": last_updated,
                "financial_year": fy,
                "assessment_year": ay,
                "extraction_method": extraction_method,
                "parser_version": PARSER_VERSION,
                "field_evidence": field_evidence,
            }

            if is_form_16c or is_form_16d:
                sec_lbl = "194-IB" if is_form_16c else "194M"
                cert_lbl = "FORM_16C" if is_form_16c else "FORM_16D"
                ack_m = re.search(r"(?:Acknowledgement|Ack\.?)\s*(?:No\.?|Number)\s*[:\-]\s*([A-Z0-9]{6,20})", all_text, re.IGNORECASE)
                amt_paid = extract_part_b_amount(
                    field_key=f"{cert_lbl.lower()}.amount_paid",
                    label=f"Gross Amount Paid ({sec_lbl})",
                    table_row_patterns=[r"Amount\s*Paid", r"Rent\s*Paid", r"Contract\s*Consideration"],
                    text_patterns=[rf"(?:Total\s*Amount\s*Paid/Credited|Amount\s*Paid|Total\s*Rent\s*Paid)\s*[:\-]?\s*{amt_grp}"],
                    track_score=True,
                )
                tds_dep = total_tds or extract_part_b_amount(
                    field_key=f"{cert_lbl.lower()}.tds_deposited",
                    label=f"TDS Deposited ({sec_lbl})",
                    table_row_patterns=[r"Tax\s*Deposited", r"TDS\s*Deducted"],
                    text_patterns=[rf"(?:Total\s*Tax\s*Deposited|TDS\s*(?:Deducted|Deposited))\s*[:\-]?\s*{amt_grp}"],
                    track_score=True,
                )
                extracted_payload["tds_classification"] = "NON_SALARY_RENT_194IB" if is_form_16c else "NON_SALARY_CONTRACT_194M"
                extracted_payload[cert_lbl.lower()] = {
                    "certificate_type": cert_lbl,
                    "section": sec_lbl,
                    "acknowledgement_no": ack_m.group(1) if ack_m else None,
                    "deductor_pan": emp_pan,
                    "deductee_pan": ee_pan,
                    "amount_paid_credited": amt_paid,
                    "tds_deposited": tds_dep,
                }
            elif is_form_16b:
                ack_m = re.search(r"(?:Acknowledgement|Ack\.?)\s*(?:No\.?|Number)\s*[:\-]\s*([A-Z0-9]{6,20})", all_text, re.IGNORECASE)
                buyer_m = re.search(r"PAN\s*of\s*(?:the\s*)?(?:Transferee\s*(?:\(Buyer\))?|Buyer)\s*[:\-]\s*([A-Z]{5}[0-9]{4}[A-Z]|DEMO-[0-9]{2})", all_text, re.IGNORECASE)
                seller_m = re.search(r"PAN\s*of\s*(?:the\s*)?(?:Transferor\s*(?:\(Seller\))?|Seller)\s*[:\-]\s*([A-Z]{5}[0-9]{4}[A-Z]|DEMO-[0-9]{2})", all_text, re.IGNORECASE)
                prop_val = extract_part_b_amount(
                    field_key="form_16b.property_consideration",
                    label="Property Sale Consideration (194-IA)",
                    table_row_patterns=[r"Total\s*Value\s*of\s*Consideration", r"Sale\s*Consideration"],
                    text_patterns=[rf"(?:Total\s*Value\s*of\s*Consideration|Property\s*Sale\s*Consideration|Total\s*Amount\s*Paid/Credited)\s*[:\-]?\s*{amt_grp}"],
                    track_score=True,
                )
                if seller_m:
                    ee_pan = seller_m.group(1).upper()
                if buyer_m:
                    emp_pan = buyer_m.group(1).upper()
                extracted_payload["tds_classification"] = "NON_SALARY_PROPERTY_194IA"
                extracted_payload["form_16b"] = {
                    "certificate_type": "FORM_16B",
                    "section": "194-IA",
                    "acknowledgement_no": ack_m.group(1) if ack_m else None,
                    "transferee_buyer_pan": emp_pan,
                    "transferor_seller_pan": ee_pan,
                    "property_consideration": prop_val,
                    "tds_deposited_194ia": total_tds or (round((prop_val or 0.0) * 0.01, 2) if prop_val else None),
                }
            elif is_form_16a:
                sec_code = next((pr["section"] for pr in form16a_payment_rows if pr.get("section")), None)
                if not sec_code:
                    sec_m = re.search(r"\b(194[A-Z]{0,2}|195|193)\b", all_text.upper())
                    sec_code = sec_m.group(1) if sec_m else "194A"
                paid_total: Optional[float] = None
                if form16a_payment_rows:
                    vals = [r["amount_paid_credited"] for r in form16a_payment_rows if r.get("amount_paid_credited") is not None]
                    if vals:
                        paid_total = round(sum(vals), 2)
                        # Sync into quarters if single/matching Q row had 0.0
                        if len(quarters) == 1 and quarters[0].amount_paid_credited == 0.0:
                            quarters[0].amount_paid_credited = paid_total
                elif quarters:
                    paid_total = round(sum(q.amount_paid_credited for q in quarters), 2)

                if paid_total is None or paid_total == 0.0:
                    paid_total = extract_part_b_amount(
                        field_key="form_16a.amount_paid_credited",
                        label="Form 16A Amount Credited",
                        table_row_patterns=[r"Amount\s*paid\s*/\s*credited"],
                        text_patterns=[rf"(?:Total\s*Amount\s*Paid\s*/\s*Credited|Amount\s*Paid/Credited)[^:\n]*:\s*{amt_grp}"],
                    )
                if paid_total is not None:
                    add_citation_and_evidence(
                        field_key="form_16a.amount_paid_credited",
                        raw_label="Form 16A Gross Amount Credited",
                        raw_val_str=f"{int(round(paid_total)):,}" if abs(paid_total - round(paid_total)) < 0.01 else f"{paid_total:,.2f}",
                        norm_val=paid_total,
                        preferred_page=0,
                        track_score=True,
                    )

                extracted_payload["tds_classification"] = "NON_SALARY"
                extracted_payload["is_salary_tds"] = False
                extracted_payload["form_16a"] = {
                    "certificate_type": "FORM_16A",
                    "tds_classification": "NON_SALARY",
                    "certificate_no": cert_no,
                    "last_updated_on": last_updated,
                    "section": sec_code,
                    "deductor_name": emp_name,
                    "deductor_address": emp_address,
                    "deductor_pan": emp_pan,
                    "deductor_tan": emp_tan,
                    "deductee_name": ee_name,
                    "deductee_address": ee_address,
                    "deductee_pan": ee_pan,
                    "assessment_year": ay,
                    "period_from": period_from,
                    "period_to": period_to,
                    "quarters": [q.model_dump() for q in quarters],
                    "payment_transactions": form16a_payment_rows,
                    "cin_challans": cin_records,
                    "amount_paid_credited": paid_total,
                    "tax_deducted": total_tds_deducted,
                    "tax_deposited": total_tds_deposited,
                }
            else:
                extracted_payload["tds_classification"] = "SALARY_192"
                part_a_model = Form16PartA(
                    employer_name=emp_name or "Unknown Employer",
                    employer_tan=emp_tan or "UNKNOWN_TAN",
                    employer_pan=emp_pan,
                    employee_name=ee_name or "Unknown Employee",
                    employee_pan=ee_pan or "UNKNOWN",
                    assessment_year=ay,
                    period_from=period_from or "01-Apr-2024",
                    period_to=period_to or "31-Mar-2025",
                    quarters=quarters,
                    total_tax_deducted=total_tds_deducted if total_tds_deducted is not None else total_tds,
                    total_tax_deposited=total_tds_deposited if total_tds_deposited is not None else total_tds,
                )
                part_a_dict = part_a_model.model_dump()
                part_a_dict.update(
                    {
                        "certificate_no": cert_no,
                        "last_updated_on": last_updated,
                        "cit_tds_jurisdiction": cit_jurisdiction,
                        "employer_address": emp_address,
                        "employee_address": ee_address,
                        "reported_annual_totals": reported_annual_totals,
                        "bin_records": bin_records,
                        "cin_records": cin_records,
                    }
                )
                extracted_payload["part_a"] = part_a_dict
                extracted_payload["part_b"] = part_b_raw if has_part_b else Form16PartB().model_dump()
                if has_part_b:
                    extracted_payload["employer_metadata"] = {
                        "employer_name": emp_name,
                        "employer_address": emp_address,
                        "employer_pan": emp_pan,
                        "employer_tan": emp_tan,
                        "employee_name": ee_name,
                        "employee_address": ee_address,
                        "employee_pan": ee_pan,
                        "certificate_reference": cert_no,
                        "financial_year": fy,
                        "assessment_year": ay,
                    }

            computed_evidence_score = round(sum(field_scores) / len(field_scores), 4) if field_scores else 0.0
            doc_prefix = (
                "f16b-" if is_form_16b
                else ("f16c-" if is_form_16c
                else ("f16d-" if is_form_16d
                else ("f16a-" if is_form_16a else "f16-")))
            )

            return ExtractionResult(
                document_id=doc_prefix + (ee_pan or "UNKNOWN"),
                document_type=(
                    "OTHER_PROOF" if (is_form_16a or is_form_16d)
                    else ("PROPERTY_DOCUMENT" if (is_form_16b or is_form_16c) else "FORM_16")
                ),
                file_name=file_name,
                client_pan=ee_pan or "UNKNOWN",
                assessment_year=ay,
                extracted_data=extracted_payload,
                citations=citations,
                evidence_score=computed_evidence_score,
                evidence_methodology="COORDINATE_LOCALIZATION_RATIO",
                processed_at=datetime.now(timezone.utc).isoformat(),
            )
        finally:
            doc.close()
