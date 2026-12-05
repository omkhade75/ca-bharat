"""
Form 16 (Part A & Part B) and Form 16A Parser - Zero-LLM Deterministic Engine
Supports real TRACES PDF tables, multi-line tabular PDFs, and colon-delimited layouts
with PyMuPDF bounding-box coordinate citations.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import fitz
import pdfplumber

from .base_parser import BaseDocParser
from ..models.document_models import (
    ChapterVIAItem,
    ExtractionResult,
    Form16PartA,
    Form16PartB,
    SourceCitation,
    TDSQuarterRecord,
)


def _norm_cell(cell: Any) -> str:
    return re.sub(r"\s+", " ", str(cell or "")).strip()


def _extract_clean_cell_number(cell: Any) -> Optional[str]:
    raw = str(cell or "").strip()
    if not raw:
        return None
    if re.match(r"^(?:Rs\.?|INR|₹)?\s*[0-9][0-9,]*(?:\.[0-9]{1,2})?$", raw, re.IGNORECASE):
        return re.sub(r"^(?:Rs\.?|INR|₹)\s*", "", raw, flags=re.IGNORECASE)
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if lines:
        last_line = re.sub(r"^[A-Z](?=[0-9])", "", lines[-1])
        if re.match(r"^(?:Rs\.?|INR|₹)?\s*[0-9][0-9,]*(?:\.[0-9]{1,2})?$", last_line, re.IGNORECASE):
            return re.sub(r"^(?:Rs\.?|INR|₹)\s*", "", last_line, flags=re.IGNORECASE)
    return None


class Form16Parser(BaseDocParser):
    """Deterministic parser for TRACES / Employer issued Form 16 (Part A & B) and Form 16A PDFs."""

    def parse(
        self,
        pdf_path: str,
        file_name: str = "Form_16.pdf",
        passwords: Optional[List[str]] = None,
    ) -> ExtractionResult:
        doc = fitz.open(pdf_path)
        if doc.is_encrypted:
            unlocked = False
            for pwd in (passwords or []):
                if pwd and doc.authenticate(str(pwd)) > 0:
                    unlocked = True
                    break
            if not unlocked:
                doc.close()
                raise ValueError("PDF is password-protected and could not be unlocked with client credentials.")

        try:
            all_text = ""
            page_texts: List[str] = []
            for i in range(len(doc)):
                p_text = doc[i].get_text("text") or ""
                page_texts.append(p_text)
                all_text += f"\n--- PAGE {i + 1} ---\n" + p_text

            if not all_text.strip():
                raise ValueError("No extractable text layer found in PDF (possible scanned image without OCR layer).")

            # Extract tables via pdfplumber for real TRACES / tabular Form 16 & Form 16A PDFs
            tables_by_page: List[Tuple[int, List[List[str]]]] = []
            try:
                unlock_pwd = next((str(p) for p in (passwords or []) if p), None)
                with pdfplumber.open(pdf_path, password=unlock_pwd) as plumber_pdf:
                    for p_idx, p_page in enumerate(plumber_pdf.pages):
                        for tbl in (p_page.extract_tables() or []):
                            cleaned_rows = [[_norm_cell(c) for c in row] for row in (tbl or []) if row]
                            if cleaned_rows:
                                tables_by_page.append((p_idx, cleaned_rows))
            except Exception:
                tables_by_page = []

            is_form_16a = bool(
                re.search(r"\bFORM\s*(?:NO\.?\s*)?16A\b", all_text, re.IGNORECASE)
                and not re.search(r"\bFORM\s*(?:NO\.?\s*)?16\b(?!A)", all_text, re.IGNORECASE)
            )
            is_form_16b = bool(
                re.search(r"\bFORM\s*(?:NO\.?\s*)?16B\b", all_text, re.IGNORECASE)
                or re.search(r"\b194[\-\s]?IA\b", all_text, re.IGNORECASE)
            )

            citations: List[SourceCitation] = []
            field_scores: List[float] = []

            def add_citation_for_value(raw_val: str, field_name: str, preferred_page: Optional[int] = None, full_match: str = "") -> float:
                ev_score = 0.6
                ev_status = "TEXT_MATCH_ONLY"
                bbox = [0.0, 0.0, 0.0, 0.0]
                page_num = (preferred_page + 1) if preferred_page is not None else 1
                pages_to_search = [preferred_page] if preferred_page is not None else list(range(len(doc)))

                for p_idx in pages_to_search:
                    if p_idx is None or p_idx < 0 or p_idx >= len(doc):
                        continue
                    page = doc[p_idx]
                    try:
                        line_rects = page.search_for(full_match.strip()) if full_match.strip() else []
                        val_rects = page.search_for(f"Rs. {raw_val}") or page.search_for(raw_val)
                        chosen_rect = None
                        if line_rects and val_rects:
                            target_y = line_rects[0].y0
                            for vr in val_rects:
                                if abs(vr.y0 - target_y) <= 8.0:
                                    chosen_rect = vr
                                    break
                        if not chosen_rect and line_rects:
                            chosen_rect = line_rects[0]
                        elif not chosen_rect and val_rects:
                            chosen_rect = val_rects[0]

                        if chosen_rect:
                            bbox = [
                                round(chosen_rect.x0, 2),
                                round(chosen_rect.y0, 2),
                                round(chosen_rect.x1, 2),
                                round(chosen_rect.y1, 2),
                            ]
                            ev_score = 1.0
                            ev_status = "COORDINATE_VERIFIED"
                            page_num = p_idx + 1
                            break
                    except Exception:
                        pass

                citations.append(
                    SourceCitation(
                        field_name=field_name,
                        page_number=page_num,
                        bounding_box=bbox,
                        raw_text=raw_val,
                        evidence_score=ev_score,
                        evidence_status=ev_status,
                        document_name=file_name,
                    )
                )
                return ev_score

            # 1. Extract Header Metadata (TAN, PAN, Names, AY) across both inline & table layouts
            def find_table_kv(label_patterns: List[str]) -> Optional[str]:
                for _, rows in tables_by_page:
                    for r_idx, row in enumerate(rows):
                        if len(row) >= 2:
                            for col_idx, cell_val in enumerate(row):
                                for pat in label_patterns:
                                    if re.search(pat, cell_val or "", re.IGNORECASE):
                                        # First check adjacent right cell(s) if not another label
                                        if col_idx + 1 < len(row):
                                            adj = (row[col_idx + 1] or "").strip()
                                            if adj and adj.lower() not in ("-", "na", "n/a") and not re.search(r"Name\s*and\s*address|PAN\s*of|Assessment\s*Year", adj, re.IGNORECASE):
                                                return adj
                                        # Otherwise check same column in next row (side-by-side header layout)
                                        if r_idx + 1 < len(rows) and col_idx < len(rows[r_idx + 1]):
                                            below = (rows[r_idx + 1][col_idx] or "").strip()
                                            if below and below.lower() not in ("-", "na", "n/a"):
                                                return below.splitlines()[0].strip()
                return None

            emp_tan = find_table_kv([r"Employer\s*TAN", r"TAN\s*of\s*(?:the\s*)?(?:Deductor|Employer)"])
            if emp_tan:
                tan_m = re.search(r"([A-Z]{4}[0-9]{5}[A-Z])", emp_tan.upper())
                emp_tan = tan_m.group(1) if tan_m else "UNKNOWN_TAN"
            else:
                emp_tan_match = re.search(
                    r"TAN\s*(?:of\s*(?:the\s*)?(?:Deductor|Employer))?[^\nA-Z0-9]{0,24}([A-Z]{4}[0-9]{5}[A-Z])",
                    all_text,
                    re.IGNORECASE,
                )
                emp_tan = emp_tan_match.group(1).upper() if emp_tan_match else "UNKNOWN_TAN"

            emp_pan_kv = find_table_kv([r"Employer\s*PAN", r"PAN\s*of\s*(?:the\s*)?(?:Deductor|Employer)"])
            if emp_pan_kv and re.search(r"([A-Z]{5}[0-9]{4}[A-Z])", emp_pan_kv.upper()):
                emp_pan = re.search(r"([A-Z]{5}[0-9]{4}[A-Z])", emp_pan_kv.upper()).group(1)
            else:
                emp_pan_match = re.search(
                    r"PAN\s*of\s*(?:the\s*)?(?:Deductor|Employer)[^\nA-Z0-9]{0,24}([A-Z]{5}[0-9]{4}[A-Z])",
                    all_text,
                    re.IGNORECASE,
                )
                emp_pan = emp_pan_match.group(1).upper() if emp_pan_match else ""

            ee_pan_kv = find_table_kv([r"Employee\s*PAN", r"PAN\s*of\s*(?:the\s*)?(?:Employee|Deductee)"])
            if ee_pan_kv and re.search(r"([A-Z]{5}[0-9]{4}[A-Z])", ee_pan_kv.upper()):
                ee_pan = re.search(r"([A-Z]{5}[0-9]{4}[A-Z])", ee_pan_kv.upper()).group(1)
            else:
                ee_pan_match = re.search(
                    r"PAN\s*of\s*(?:the\s*)?(?:Employee|Deductee|Transferor(?:\s*\(Seller\))?)[^\nA-Z0-9]{0,24}([A-Z]{5}[0-9]{4}[A-Z]|DEMO-[0-9]{2})",
                    all_text,
                    re.IGNORECASE,
                )
                if ee_pan_match:
                    ee_pan = ee_pan_match.group(1).upper()
                else:
                    all_pans = re.findall(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", all_text.upper())
                    non_emp_pans = [p for p in all_pans if p != emp_pan]
                    ee_pan = non_emp_pans[0] if non_emp_pans else (all_pans[0] if all_pans else "UNKNOWN")

            ee_name = find_table_kv([r"Employee\s*name", r"Name\s*and\s*address\s*of\s*(?:the\s*)?(?:employee|deductee)", r"Name\s*of\s*(?:the\s*)?(?:Employee|Deductee)"])
            if not ee_name:
                ee_name_match = re.search(
                    r"Name\s*(?:and\s*Address)?\s*of\s*(?:the\s*)?(?:Employee|Deductee)\s*[:\-\s]*([A-Za-z0-9\s\.\,\-&]+?)(?:\r?\n|$)",
                    all_text,
                    re.IGNORECASE,
                )
                ee_name = ee_name_match.group(1).strip() if ee_name_match else "Unknown Employee"
            elif "\n" in ee_name:
                ee_name = ee_name.splitlines()[0].strip()

            emp_name = find_table_kv([r"Employer\s*name", r"Deductor\s*name", r"Name\s*and\s*address\s*of\s*(?:the\s*)?(?:deductor|employer)", r"Name\s*of\s*(?:the\s*)?(?:Employer|Deductor)"])
            if not emp_name:
                emp_name_match = re.search(
                    r"Name\s*(?:and\s*Address)?\s*of\s*(?:the\s*)?(?:Employer|Deductor)\s*[:\-\s]*([A-Za-z0-9\s\.\,\-&]+?)(?:\r?\n|$)",
                    all_text,
                    re.IGNORECASE,
                )
                emp_name = emp_name_match.group(1).strip() if emp_name_match else "Unknown Employer"
            elif "\n" in emp_name:
                emp_name = emp_name.splitlines()[0].strip()

            ay_match = re.search(r"Assessment\s*Year\s*[:\-\s/]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
            if not ay_match:
                ay_match = re.search(r"\bAY\s*[:\-\s]*([0-9]{4}\s*-\s*[0-9]{2,4})\b", all_text, re.IGNORECASE)
            ay = ay_match.group(1).replace(" ", "") if ay_match else "2025-26"

            # Helper: search both regex text patterns AND pdfplumber table rows
            def find_amount_with_citation(
                text_patterns: List[str],
                table_row_patterns: List[str],
                field_name: str,
                track_evidence: bool = True,
            ) -> float:
                # Pass A: Inline/newline regex across page texts
                for page_idx, p_text in enumerate(page_texts):
                    for pat in text_patterns:
                        m = re.search(pat, p_text, re.IGNORECASE)
                        if m:
                            raw_val = m.group(1).strip()
                            val = self.clean_numeric_str(raw_val)
                            score = add_citation_for_value(raw_val, field_name, page_idx, m.group(0))
                            if track_evidence:
                                field_scores.append(score)
                            return val

                # Pass B: pdfplumber structured tables (last numeric cell on matching row)
                for page_idx, rows in tables_by_page:
                    for row in rows:
                        joined = " ".join(row)
                        if any(re.search(tp, joined, re.IGNORECASE) for tp in table_row_patterns):
                            for cell in reversed(row):
                                if re.match(r"^(?:Rs\.?|INR|₹)?\s*[0-9][0-9,]*(?:\.[0-9]{1,2})?$", cell.strip(), re.IGNORECASE):
                                    raw_val = re.sub(r"^(?:Rs\.?|INR|₹)\s*", "", cell.strip(), flags=re.IGNORECASE)
                                    val = self.clean_numeric_str(raw_val)
                                    score = add_citation_for_value(raw_val, field_name, page_idx, raw_val)
                                    if track_evidence:
                                        field_scores.append(score)
                                    return val

                if track_evidence:
                    field_scores.append(0.0)
                return 0.0

            amt_grp = r"(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)"

            is_salary_form16 = not is_form_16a and not is_form_16b
            # 2. Extract Salary Components (Part B)
            salary_17_1 = find_amount_with_citation(
                [
                    rf"Salary\s*as\s*per\s*provisions\s*contained\s*in\s*sec(?:tion)?\s*17\(1\)[^:\n]*:\s*{amt_grp}",
                    rf"Gross\s*Salary\s*(?:\(?\s*u/s\s*17\(1\)\s*\)?)?[^:\n]*[:\s]+{amt_grp}",
                ],
                [r"17\(1\)", r"Gross\s*Salary"],
                "Salary u/s 17(1)",
                track_evidence=is_salary_form16,
            )
            perquisites_17_2 = find_amount_with_citation(
                [
                    rf"Value\s*of\s*perquisites\s*(?:under\s*)?(?:u/s|sec(?:tion)?)?\s*17\(2\)[^:\n]*:\s*{amt_grp}",
                ],
                [r"17\(2\)", r"Value\s*of\s*perquisites"],
                "Perquisites u/s 17(2)",
                track_evidence=is_salary_form16,
            )
            profits_17_3 = find_amount_with_citation(
                [
                    rf"Profits\s*in\s*lieu\s*of\s*salary\s*(?:under\s*)?(?:u/s|sec(?:tion)?)?\s*17\(3\)[^:\n]*:\s*{amt_grp}",
                ],
                [r"17\(3\)", r"Profits\s*in\s*lieu"],
                "Profits in lieu u/s 17(3)",
                track_evidence=is_salary_form16,
            )
            gross_salary = salary_17_1 + perquisites_17_2 + profits_17_3

            # Exemptions u/s 10
            hra = find_amount_with_citation(
                [rf"(?:House\s*Rent\s*Allowance|HRA|10\(13A\))[^:\n]*:\s*{amt_grp}"],
                [r"10\(13A\)", r"House\s*Rent\s*Allowance"],
                "HRA u/s 10(13A)",
                track_evidence=False,
            )
            lta = find_amount_with_citation(
                [rf"(?:Leave\s*Travel\s*Assistance|LTA|10\(5\))[^:\n]*:\s*{amt_grp}"],
                [r"10\(5\)", r"Leave\s*Travel"],
                "LTA u/s 10(5)",
                track_evidence=False,
            )
            total_exemptions = hra + lta

            # Deductions u/s 16
            std_deduction = find_amount_with_citation(
                [rf"Standard\s*deduction\s*(?:under\s*)?(?:u/s|sec(?:tion)?)?\s*16\(ia\)[^:\n]*:\s*{amt_grp}"],
                [r"16\(ia\)", r"Standard\s*Deduction"],
                "Standard Deduction u/s 16(ia)",
                track_evidence=is_salary_form16,
            )
            prof_tax = find_amount_with_citation(
                [rf"(?:Tax\s*on\s*employment|Professional\s*tax)[^:\n]*:\s*{amt_grp}"],
                [r"16\(iii\)", r"Tax\s*on\s*employment", r"Professional\s*Tax"],
                "Professional Tax u/s 16(iii)",
                track_evidence=is_salary_form16,
            )
            total_deductions_16 = std_deduction + prof_tax
            income_salaries = max(0.0, gross_salary - total_exemptions - total_deductions_16)

            # Chapter VI-A Deductions
            c_80c = find_amount_with_citation(
                [rf"(?:Section\s*80C|Life\s*Insurance|EPF|PPF)[^:\n]*:\s*{amt_grp}"],
                [r"\b80C\b(?!CD)"],
                "Deduction u/s 80C",
                track_evidence=False,
            )
            c_80ccd = find_amount_with_citation(
                [rf"(?:Section\s*80CCD\(1B\)|NPS)[^:\n]*:\s*{amt_grp}"],
                [r"80CCD\s*\(1B\)"],
                "Deduction u/s 80CCD(1B)",
                track_evidence=False,
            )
            c_80d = find_amount_with_citation(
                [rf"(?:Section\s*80D|Health\s*Insurance|Mediclaim)[^:\n]*:\s*{amt_grp}"],
                [r"\b80D\b"],
                "Deduction u/s 80D",
                track_evidence=False,
            )
            c_80e = find_amount_with_citation(
                [rf"(?:Section\s*80E|Education\s*Loan\s*Interest)[^:\n]*:\s*{amt_grp}"],
                [r"\b80E\b"],
                "Deduction u/s 80E",
                track_evidence=False,
            )
            c_80tta = find_amount_with_citation(
                [rf"(?:Section\s*80TTA|Savings\s*Interest\s*Deduction)[^:\n]*:\s*{amt_grp}"],
                [r"\b80TTA\b"],
                "Deduction u/s 80TTA",
                track_evidence=False,
            )

            chapter_via_list: List[ChapterVIAItem] = []
            if c_80c > 0:
                chapter_via_list.append(ChapterVIAItem(section="80C", gross_amount=c_80c, deductible_amount=min(c_80c, 150000.0)))
            if c_80ccd > 0:
                chapter_via_list.append(ChapterVIAItem(section="80CCD(1B)", gross_amount=c_80ccd, deductible_amount=min(c_80ccd, 50000.0)))
            if c_80d > 0:
                chapter_via_list.append(ChapterVIAItem(section="80D", gross_amount=c_80d, deductible_amount=min(c_80d, 100000.0)))
            if c_80e > 0:
                chapter_via_list.append(ChapterVIAItem(section="80E", gross_amount=c_80e, deductible_amount=c_80e))
            if c_80tta > 0:
                chapter_via_list.append(ChapterVIAItem(section="80TTA", gross_amount=c_80tta, deductible_amount=min(c_80tta, 10000.0)))

            total_chapter_via = sum(item.deductible_amount for item in chapter_via_list)

            # 3. Dynamic Quarterly TDS Parsing (both inline TRACES & tabular rows)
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
                        amount_paid_credited=self.clean_numeric_str(paid_s),
                        tax_deducted=self.clean_numeric_str(ded_s),
                        tax_deposited=self.clean_numeric_str(dep_s),
                    )
                )

            if not quarters:
                seen_q = set()
                for _, rows in tables_by_page:
                    table_header = " ".join(rows[0] + (rows[1] if len(rows) > 1 else [])).lower() if rows else ""
                    has_amount_paid_col = "amount paid" in table_header or "paid / credited" in table_header
                    for row in rows:
                        if not row:
                            continue
                        qm = re.match(r"^(Q[1-4])\b", row[0].strip(), re.IGNORECASE)
                        if qm:
                            q_code = qm.group(1).upper()
                            if q_code in seen_q:
                                continue
                            nums = []
                            for c in row[1:]:
                                cleaned_num = _extract_clean_cell_number(c)
                                if cleaned_num:
                                    nums.append(self.clean_numeric_str(cleaned_num))
                            if len(nums) >= 2:
                                if is_form_16a and not has_amount_paid_col and len(nums) == 2:
                                    paid_v = 0.0
                                    ded_v = nums[0]
                                    dep_v = nums[1]
                                else:
                                    paid_v = nums[0]
                                    ded_v = nums[1]
                                    dep_v = nums[2] if len(nums) >= 3 else ded_v
                                receipt_no = next(
                                    (
                                        c.splitlines()[-1].strip()
                                        for c in row[1:]
                                        if re.match(r"^[A-Z0-9]{6,16}$", (c or "").splitlines()[-1].strip())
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

            if not quarters:
                seen_q = set()
                for line in all_text.splitlines():
                    qm_plain = re.match(
                        r"^\s*(Q[1-4])\b(?:\s+(?:19[2345][A-Z]?|206C|[A-Z0-9]{6,16}))?\s+(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s+(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)(?:\s+(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?))?",
                        line,
                        re.IGNORECASE,
                    )
                    if qm_plain:
                        q_code, paid_s, ded_s, dep_s = qm_plain.groups()
                        q_up = q_code.upper()
                        if q_up in seen_q:
                            continue
                        seen_q.add(q_up)
                        ded_v = self.clean_numeric_str(ded_s)
                        dep_v = self.clean_numeric_str(dep_s) if dep_s else ded_v
                        quarters.append(
                            TDSQuarterRecord(
                                quarter=q_up,
                                amount_paid_credited=self.clean_numeric_str(paid_s),
                                tax_deducted=ded_v,
                                tax_deposited=dep_v,
                            )
                        )

            if is_form_16a and quarters:
                total_tds = round(sum(q.tax_deposited for q in quarters), 2)
                field_scores.append(
                    add_citation_for_value(
                        f"{int(round(total_tds)):,}" if abs(total_tds - round(total_tds)) < 0.01 else f"{total_tds:,.2f}",
                        "Total TDS Deducted",
                        0,
                        "",
                    )
                )
            else:
                total_tds = find_amount_with_citation(
                    [
                        rf"(?:Total\s*tax\s*deducted(?:\s*at\s*source)?|Net\s*tax\s*deducted(?:\s*at\s*source)?|Total\s*TDS\s*deducted)[^:\n]*:\s*{amt_grp}",
                    ],
                    [r"Total\s*TDS\s*deducted", r"Total\s*tax\s*deducted", r"Total\s*\(Rs\.\)"],
                    "Total TDS Deducted",
                )
                if quarters and total_tds == 0.0:
                    total_tds = round(sum(q.tax_deposited for q in quarters), 2)

            # Form 16B Immovable Property TDS Certificate (Sec 194-IA) if detected
            form_16b_payload: Optional[Dict[str, Any]] = None
            if is_form_16b:
                ack_m = re.search(r"(?:Acknowledgement|Ack\.?)\s*(?:No\.?|Number)\s*[:\-]\s*([A-Z0-9]{6,20})", all_text, re.IGNORECASE)
                buyer_m = re.search(r"PAN\s*of\s*(?:the\s*)?(?:Transferee\s*(?:\(Buyer\))?|Buyer)\s*[:\-]\s*([A-Z]{5}[0-9]{4}[A-Z]|DEMO-[0-9]{2})", all_text, re.IGNORECASE)
                seller_m = re.search(r"PAN\s*of\s*(?:the\s*)?(?:Transferor\s*(?:\(Seller\))?|Seller)\s*[:\-]\s*([A-Z]{5}[0-9]{4}[A-Z]|DEMO-[0-9]{2})", all_text, re.IGNORECASE)
                prop_val = find_amount_with_citation(
                    [rf"(?:Total\s*Value\s*of\s*Consideration|Property\s*Sale\s*Consideration|Total\s*Amount\s*Paid/Credited)\s*[:\-]?\s*{amt_grp}"],
                    [r"Total\s*Value\s*of\s*Consideration", r"Sale\s*Consideration", r"Amount\s*Paid"],
                    "Property Sale Consideration (194-IA)",
                )
                tds_194ia = total_tds or round(prop_val * 0.01, 2)
                if seller_m:
                    ee_pan = seller_m.group(1).upper()
                if buyer_m:
                    emp_pan = buyer_m.group(1).upper()
                form_16b_payload = {
                    "certificate_type": "FORM_16B",
                    "section": "194-IA",
                    "acknowledgement_no": ack_m.group(1) if ack_m else None,
                    "transferee_buyer_pan": emp_pan or None,
                    "transferor_seller_pan": ee_pan,
                    "property_consideration": prop_val,
                    "tds_deposited_194ia": tds_194ia,
                }

            # Form 16A Non-Salary TDS Certificate metadata if detected
            form_16a_payload: Optional[Dict[str, Any]] = None
            if is_form_16a and not is_form_16b:
                sec_m = re.search(r"\b(194[A-Z]{0,2}|195|193)\b", all_text.upper())
                sec_code = sec_m.group(1) if sec_m else "194A"
                paid_total = round(sum(q.amount_paid_credited for q in quarters), 2)
                if paid_total == 0.0:
                    for _, rows in tables_by_page:
                        tbl_txt = " ".join(" ".join(r) for r in rows).lower()
                        if "summary of payment" in tbl_txt or "nature of payment" in tbl_txt:
                            for r in rows:
                                joined_r = " ".join(r).lower()
                                if "total" in joined_r or sec_code.lower() in joined_r:
                                    for c in r:
                                        cn = _extract_clean_cell_number(c)
                                        if cn and not re.fullmatch(r"\d{1,2}", cn.strip()):
                                            v = self.clean_numeric_str(cn)
                                            if v > total_tds:
                                                paid_total = v
                                                break
                                    if paid_total > 0.0:
                                        break
                        if paid_total > 0.0:
                            break
                if paid_total == 0.0:
                    paid_total = find_amount_with_citation(
                        [rf"(?:Total\s*Amount\s*Paid\s*/\s*Credited|Amount\s*Paid/Credited)[^:\n]*:\s*{amt_grp}"],
                        [r"Amount\s*paid\s*/\s*credited"],
                        "Form 16A Amount Credited",
                        track_evidence=False,
                    )
                form_16a_payload = {
                    "certificate_type": "FORM_16A",
                    "section": sec_code,
                    "deductor_name": emp_name,
                    "deductor_tan": emp_tan,
                    "deductee_pan": ee_pan,
                    "amount_paid_credited": paid_total,
                    "tax_deducted": total_tds,
                    "tax_deposited": total_tds,
                }

            computed_evidence_score = round(sum(field_scores) / len(field_scores), 4) if field_scores else 0.0

            part_a = Form16PartA(
                employer_name=emp_name,
                employer_tan=emp_tan,
                employer_pan=emp_pan,
                employee_name=ee_name,
                employee_pan=ee_pan,
                assessment_year=ay,
                period_from="01-Apr-2024",
                period_to="31-Mar-2025",
                quarters=quarters,
                total_tax_deducted=total_tds,
                total_tax_deposited=total_tds,
            )

            part_b = Form16PartB(
                salary_us_17_1=salary_17_1,
                perquisites_us_17_2=perquisites_17_2,
                profits_in_lieu_us_17_3=profits_17_3,
                gross_salary=gross_salary,
                hra_us_10_13a=hra,
                lta_us_10_5=lta,
                total_exempt_allowances=total_exemptions,
                net_salary_after_exemptions=max(0.0, gross_salary - total_exemptions),
                standard_deduction_us_16ia=std_deduction,
                professional_tax_us_16iii=prof_tax,
                total_deductions_us_16=total_deductions_16,
                income_chargeable_under_salaries=income_salaries,
                gross_total_income=income_salaries,
                chapter_via_deductions=chapter_via_list,
                total_chapter_via=total_chapter_via,
                total_taxable_income=max(0.0, income_salaries - total_chapter_via),
                net_tax_payable=total_tds,
            )

            extracted_payload: Dict[str, Any] = {
                "part_a": part_a.model_dump(),
                "part_b": part_b.model_dump(),
            }
            if form_16a_payload:
                extracted_payload["form_16a"] = form_16a_payload
            if form_16b_payload:
                extracted_payload["form_16b"] = form_16b_payload

            doc_prefix = "f16b-" if is_form_16b else ("f16a-" if is_form_16a else "f16-")
            return ExtractionResult(
                document_id=doc_prefix + ee_pan,
                document_type="FORM_16",
                file_name=file_name,
                client_pan=ee_pan,
                assessment_year=ay,
                extracted_data=extracted_payload,
                citations=citations,
                evidence_score=computed_evidence_score,
                evidence_methodology="COORDINATE_LOCALIZATION_RATIO",
                processed_at=datetime.now(timezone.utc).isoformat(),
            )
        finally:
            doc.close()
