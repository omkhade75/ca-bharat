"""
Form 26AS (TRACES) Parser - Zero-LLM Deterministic Engine
Supports real TRACES table layouts, tabular PDFs, and inline pipe-delimited PDFs:
- Part I / Part A: Salary TDS (Sec 192) & Non-Salary TDS (194A/194C/194H/194I/194J/194IA/195)
- Part III / Part B: TCS (Sec 206C)
- Part IV / Part C: Advance Tax & Self-Assessment Tax Challans
Zero hardcoded deductor names or synthetic amounts.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import fitz
import pdfplumber

from .base_parser import BaseDocParser
from ..models.document_models import (
    ExtractionResult,
    Form26ASAdvanceTaxItem,
    Form26ASData,
    Form26ASTDSItem,
    SourceCitation,
)


def _norm_cell(cell: Any) -> str:
    return re.sub(r"\s+", " ", str(cell or "")).strip()


def _extract_clean_cell_number(cell: Any) -> Optional[str]:
    """Strips stray single-letter watermark fragments prepended before formatted numbers."""
    raw = str(cell or "").strip()
    if not raw:
        return None
    if _NUM_CELL_RE.match(raw):
        return raw
    # Strip isolated 1-letter watermark artifacts (e.g. 'N\n190,400' or 'C\nE2,000,000')
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if lines:
        last_line = lines[-1]
        cleaned_last = re.sub(r"^[A-Z](?=[0-9])", "", last_line)
        if _NUM_CELL_RE.match(cleaned_last):
            return cleaned_last
    return None


_TAN_RE = re.compile(r"\b([A-Z]{4}[0-9]{5}[A-Z])\b")
_SEC_RE = re.compile(r"\b(192|193|194[A-Z]{0,2}|195|196[A-Z]?|206C)\b", re.IGNORECASE)
_NUM_CELL_RE = re.compile(r"^(?:Rs\.?|INR|₹)?\s*[0-9][0-9,]*(?:\.[0-9]{1,2})?$", re.IGNORECASE)


class Form26ASParser(BaseDocParser):
    """Deterministic parser for Income Tax Department / TRACES Form 26AS PDFs."""

    def parse(
        self,
        pdf_path: str,
        file_name: str = "Form_26AS.pdf",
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
                raise ValueError("Form 26AS PDF is password-protected and could not be unlocked with client credentials.")

        try:
            all_text = ""
            citations: List[SourceCitation] = []
            field_scores: List[float] = []

            for i in range(len(doc)):
                page_text = doc[i].get_text("text") or ""
                all_text += f"\n--- PAGE {i + 1} ---\n" + page_text

            if not all_text.strip():
                raise ValueError("No extractable text layer found in Form 26AS PDF.")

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

            # 1. PAN & Header Metadata
            pan_match = re.search(r"Assessee\s*PAN[^\nA-Z0-9]{0,20}([A-Z]{5}[0-9]{4}[A-Z])", all_text, re.IGNORECASE)
            if not pan_match:
                pan_match = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", all_text.upper())
            pan = pan_match.group(1).upper() if pan_match else "UNKNOWN"
            field_scores.append(1.0 if pan_match else 0.0)

            name = "Unknown Taxpayer"
            for _, rows in tables_by_page:
                for row in rows:
                    if len(row) >= 2 and re.search(r"Assessee\s*name|Name\s*of\s*Assessee", row[0], re.IGNORECASE):
                        name = row[1]
                        break
                if name != "Unknown Taxpayer":
                    break
            if name == "Unknown Taxpayer":
                name_match = re.search(
                    r"Name\s*of\s*Assessee\s*[:\-\s]*([A-Za-z0-9\s\.\,\-&]+?)(?:\r?\n|Financial)",
                    all_text,
                    re.IGNORECASE,
                )
                if name_match:
                    name = name_match.group(1).strip()

            fy_match = re.search(r"Financial\s*Year\s*[:\-\s]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
            fy = fy_match.group(1).replace(" ", "") if fy_match else "2024-25"

            ay_match = re.search(r"Assessment\s*Year\s*[:\-\s]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
            ay = ay_match.group(1).replace(" ", "") if ay_match else "2025-26"

            tds_salary_items: List[Form26ASTDSItem] = []
            tds_non_salary_items: List[Form26ASTDSItem] = []
            tcs_items: List[Dict[str, Any]] = []
            advance_tax_items: List[Form26ASAdvanceTaxItem] = []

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

            def find_coord_citation(target_text: str, field_name: str, matched_pattern: bool = True) -> float:
                if not target_text or len(doc) == 0:
                    return 0.0
                candidates = [target_text]
                if re.fullmatch(r"[0-9][0-9,]*\.[0-9]{2}", target_text.strip()):
                    try:
                        num_val = float(target_text.replace(",", ""))
                        ind = _format_indian_number(num_val)
                        us = f"{num_val:,.2f}"
                        plain = f"{num_val:.2f}"
                        for c in (ind, us, plain, ind.rstrip("0").rstrip(".")):
                            if c not in candidates:
                                candidates.append(c)
                    except ValueError:
                        pass
                for p_idx in range(len(doc)):
                    rects = []
                    matched_cand = target_text
                    for cand in candidates:
                        rects = doc[p_idx].search_for(cand)
                        if rects:
                            matched_cand = cand
                            break
                    if rects:
                        r = rects[0]
                        citations.append(
                            SourceCitation(
                                field_name=field_name,
                                page_number=p_idx + 1,
                                bounding_box=[round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)],
                                raw_text=matched_cand,
                                evidence_score=1.0 if matched_pattern else 0.5,
                                evidence_status="COORDINATE_VERIFIED" if matched_pattern else "NOT_LOCATED",
                                document_name=file_name,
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
                return 0.6 if matched_pattern else 0.0

            seen_tds_keys = set()

            def _add_tds_row(ded_name: str, ded_tan: str, section: str, gross_v: float, ded_v: float, dep_v: float, status: str = "MATCHED"):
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
                        field_scores.append(find_coord_citation(tan_up, "Salary Deductor TAN", True))
                    field_scores.append(find_coord_citation(f"{dep_v:,.2f}", "Salary TDS Deposited (Sec 192)", True))
                else:
                    tds_non_salary_items.append(item)
                    if tan_up != "UNKNOWNTAN":
                        field_scores.append(find_coord_citation(tan_up, f"Non-Salary Deductor TAN ({sec_up})", True))
                    field_scores.append(find_coord_citation(f"{dep_v:,.2f}", f"Non-Salary TDS ({sec_up})", True))

            # 2. Inline pipe-delimited TRACES Part I / Part II / Part IV patterns (legacy + synthetic)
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
                    self.clean_numeric_str(amt_s),
                    self.clean_numeric_str(tds_s),
                    self.clean_numeric_str(dep_s),
                )

            for m in re.finditer(
                r"Deductor\s*:\s*([^|\n]+?)\s*\|\s*(?:TAN\s*:\s*([A-Z]{4}[0-9]{5}[A-Z])\s*\|\s*)?Section\s*:\s*(194[A-Z]{0,2}|195|193|206C)\s*\|\s*Amount\s*Credited\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)\s*\|\s*Tax\s*Deposited\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            ):
                ded_name, ded_tan, sec_code, amt_s, dep_s = m.groups()
                dep_val = self.clean_numeric_str(dep_s)
                _add_tds_row(
                    ded_name.strip(),
                    (ded_tan or "UNKNOWNTAN").upper(),
                    sec_code.upper(),
                    self.clean_numeric_str(amt_s),
                    dep_val,
                    dep_val,
                )

            # 3. Structured pdfplumber table extraction (Real TRACES Part A / Part A1 / Part B / Part C)
            for _, rows in tables_by_page:
                current_deductor: Optional[Dict[str, Any]] = None
                for row_idx, row in enumerate(rows):
                    row_joined = " ".join(row)
                    tan_m = _TAN_RE.search(row_joined.upper())
                    sec_m = _SEC_RE.search(row_joined)
                    if tan_m:
                        tan_val = tan_m.group(1).upper()
                        # Collect numeric columns while ignoring leading Sl. No. column
                        nums = []
                        for c_idx, c in enumerate(row):
                            if c_idx == 0 and re.fullmatch(r"\d{1,3}", (c or "").strip()):
                                continue
                            cleaned_c = _extract_clean_cell_number(c)
                            if cleaned_c and cleaned_c.strip() != (sec_m.group(1) if sec_m else ""):
                                nums.append(self.clean_numeric_str(cleaned_c))

                        ded_name = next(
                            (
                                c
                                for c in row
                                if c
                                and not _TAN_RE.fullmatch(c.upper())
                                and not _SEC_RE.fullmatch(c)
                                and not _extract_clean_cell_number(c)
                                and not re.fullmatch(r"\d+", c)
                                and c.upper() not in ("MATCHED", "UNMATCHED", "F", "P", "O")
                            ),
                            "Deductor",
                        )
                        ded_name = re.sub(r"^DeTductor\s*name\s*", "", ded_name, flags=re.IGNORECASE).strip()

                        if sec_m and len(nums) >= 2:
                            sec_val = sec_m.group(1).upper()
                            gross_v = nums[0]
                            ded_v = nums[1]
                            dep_v = nums[2] if len(nums) >= 3 else ded_v
                            status_val = "UNMATCHED" if ("UNMATCHED" in row_joined.upper() or dep_v + 0.01 < ded_v) else "MATCHED"
                            _add_tds_row(ded_name, tan_val, sec_val, gross_v, ded_v, dep_v, status_val)
                            continue
                        elif len(nums) >= 2:
                            # TRACES Part I deductor summary row without section on same row; look ahead for Section row
                            inferred_sec = None
                            provisional_seen = False
                            for look_row in rows[row_idx + 1:]:
                                look_join = " ".join(look_row)
                                if _TAN_RE.search(look_join.upper()):
                                    break
                                if not inferred_sec and look_row:
                                    l_sec = _SEC_RE.fullmatch((look_row[0] or "").strip()) or _SEC_RE.search(look_join)
                                    if l_sec:
                                        inferred_sec = l_sec.group(1).upper()
                                if any((cell or "").strip().upper() == "P" for cell in look_row):
                                    provisional_seen = True
                            gross_v = nums[0]
                            ded_v = nums[1]
                            dep_v = nums[2] if len(nums) >= 3 else ded_v
                            sec_val = inferred_sec or "192"
                            status_val = "UNMATCHED" if (provisional_seen or "UNMATCHED" in row_joined.upper() or dep_v + 0.01 < ded_v) else "MATCHED"
                            _add_tds_row(ded_name, tan_val, sec_val, gross_v, ded_v, dep_v, status_val)
                            current_deductor = None
                            continue

                    if not tan_m and sec_m and any(k in row_joined.lower() for k in ("match", "unmatched")) and len(rows[row_idx]) >= 3:
                        sec_val = sec_m.group(1).upper()
                        nums = []
                        for c_idx, c in enumerate(row):
                            if c_idx == 0 and re.fullmatch(r"\d{1,3}", (c or "").strip()):
                                continue
                            cleaned_c = _extract_clean_cell_number(c)
                            if cleaned_c and cleaned_c.strip() != sec_val:
                                nums.append(self.clean_numeric_str(cleaned_c))
                        if len(nums) >= 2:
                            status_val = "UNMATCHED" if "UNMATCHED" in row_joined.upper() else "MATCHED"
                            _add_tds_row("Deductor", "UNKNOWNTAN", sec_val, nums[0], nums[1], nums[2] if len(nums) >= 3 else nums[1], status_val)
                            continue

                    # Advance Tax / Self-Assessment Tax table rows (BSR Code + Challan + Date + Amount)
                    bsr_m = re.search(r"\b(\d{7})\b", row_joined)
                    date_m = re.search(r"\b(\d{2}[-/][A-Za-z0-9]{2,3}[-/]\d{2,4})\b", row_joined)
                    if bsr_m and date_m and any(k in row_joined.lower() for k in ("advance", "self-assessment", "self assessment", "0021", "challan")):
                        nums = [self.clean_numeric_str(c) for c in row if _NUM_CELL_RE.match(c.strip()) and not re.fullmatch(r"\d{7}", c.strip())]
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

            # 3b. Borderless plain-text TRACES line fallback (<Name> <TAN> <Section> <Gross> <Deducted> <Deposited>)
            if not tds_salary_items and not tds_non_salary_items:
                for line in all_text.splitlines():
                    tan_m = _TAN_RE.search(line.upper())
                    sec_m = _SEC_RE.search(line)
                    if not (tan_m and sec_m):
                        continue
                    tan_val = tan_m.group(1).upper()
                    sec_val = sec_m.group(1).upper()
                    # Extract numbers after section code so numbers inside company names aren't confused
                    tail = line[sec_m.end():]
                    nums = [
                        self.clean_numeric_str(n)
                        for n in re.findall(r"(?:Rs\.?|INR|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", tail)
                    ]
                    if len(nums) >= 2:
                        ded_name = line[:tan_m.start()].strip(" |:-") or "Deductor"
                        _add_tds_row(
                            ded_name,
                            tan_val,
                            sec_val,
                            nums[0],
                            nums[1],
                            nums[2] if len(nums) >= 3 else nums[1],
                            "UNMATCHED" if "UNMATCHED" in line.upper() else "MATCHED",
                        )

            # 4. Inline Part IV Advance Tax / Self-Assessment Tax pattern (legacy)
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
                        tax_paid=self.clean_numeric_str(amt_s),
                    )
                )

            total_tds = round(sum(i.total_tax_deposited for i in tds_salary_items + tds_non_salary_items), 2)
            total_adv = round(sum(i.tax_paid for i in advance_tax_items), 2)

            data = Form26ASData(
                pan=pan,
                taxpayer_name=name,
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
                field_scores.append(find_coord_citation(pan, "Assessee PAN", True))

            computed_evidence_score = round(sum(field_scores) / len(field_scores), 4) if field_scores else 0.0

            return ExtractionResult(
                document_id="26as-" + pan,
                document_type="FORM_26AS",
                file_name=file_name,
                client_pan=pan,
                assessment_year=ay,
                extracted_data=data.model_dump(),
                citations=citations,
                evidence_score=computed_evidence_score,
                evidence_methodology="COORDINATE_LOCALIZATION_RATIO",
                processed_at=datetime.now(timezone.utc).isoformat(),
            )
        finally:
            doc.close()
