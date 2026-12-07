"""
AIS / TIS (Annual Information Statement & Taxpayer Information Summary) Parser (Phase 02)
Deterministic Engine keeping AIS and TIS strictly separate, preserving reported/processed/derived
values and feedback statuses, extracting both Part B1 (TDS) & Part B2 (SFT), and flagging
overlapping salary/interest entries so they are never double-counted as extra income.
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
    AISTISData,
    AISTISItem,
    ExtractionResult,
    SourceCitation,
)


_NUM_CELL_RE = re.compile(r"^(?:Rs\.?|INR|₹)?\s*[0-9][0-9,]*(?:\.[0-9]{1,2})?$", re.IGNORECASE)

_AIS_CODE_MAP: Dict[str, Tuple[str, str]] = {
    "TDS-192": ("Salary", "Salary Employer"),
    "SAL": ("Salary", "Salary Employer"),
    "TDS-194A": ("Interest Income", "Deductor (Sec 194A)"),
    "TDS-194J": ("Professional Receipts", "Deductor (Sec 194J)"),
    "TDS-194C": ("Contract Receipts", "Deductor (Sec 194C)"),
    "TDS-194I": ("Rental Income", "Deductor (Sec 194I)"),
    "TDS-194H": ("Commission / Brokerage", "Deductor (Sec 194H)"),
    "TDS-194": ("Dividend Income", "Deductor (Sec 194)"),
    "INT-SAV": ("Savings Bank Interest", "Reporting Bank (SFT-005)"),
    "INT-TD": ("Term Deposit Interest", "Reporting Bank (SFT-005)"),
    "INT-FD": ("Term Deposit Interest", "Reporting Bank (SFT-005)"),
    "INT-DEP": ("Deposit Interest", "Reporting Bank (SFT-005)"),
    "INT-OTH": ("Other Interest", "Reporting Institution"),
    "SFT-005": ("Interest from Deposit / Savings", "Reporting Bank (SFT-005)"),
    "DIV-001": ("Dividend Income", "Domestic Listed Equities / Depositories"),
    "SFT-015": ("Dividend Income", "Depositories / Companies"),
    "SFT-016": ("Interest / Securities", "Depository"),
    "SFT-017": ("Capital Gains", "AMC / Depository (SFT-017)"),
    "SFT-018": ("Sale of Securities / Units", "Depository / Broker (SFT-018)"),
    "BUS": ("Business Receipts", "Reporting Counterparty"),
}


def _resolve_natural_ais_code(label: str) -> Optional[str]:
    low = (label or "").strip().lower()
    if not low:
        return None
    up = low.upper()
    if up in _AIS_CODE_MAP:
        return up
    if "salary" in low or "(192)" in low:
        return "TDS-192"
    if "194a" in low:
        return "TDS-194A"
    if "194j" in low:
        return "TDS-194J"
    if "194c" in low:
        return "TDS-194C"
    if "194i" in low:
        return "TDS-194I"
    if "194h" in low:
        return "TDS-194H"
    if "savings" in low:
        return "INT-SAV"
    if "deposit" in low or "fixed deposit" in low or "fd interest" in low:
        return "INT-TD"
    if "dividend" in low:
        return "DIV-001"
    if "capital gain" in low or "securities" in low or "mutual fund" in low:
        return "SFT-017"
    return None


def _normalize_feedback_status(raw_cell: Optional[str]) -> str:
    txt = re.sub(r"\s+", " ", str(raw_cell or "")).strip()
    if not txt:
        return "No feedback"
    return txt


class AISTISParser(BaseDocParser):
    """Deterministic parser for Income Tax Portal AIS & TIS PDFs."""

    def parse(
        self,
        pdf_path: str,
        file_name: str = "AIS_TIS.pdf",
        passwords: Optional[List[str]] = None,
    ) -> ExtractionResult:
        ctx = open_pdf_with_text_and_ocr(pdf_path, passwords=passwords)
        doc = ctx["doc"]
        try:
            all_text = ctx["all_text"]
            tables_by_page = ctx["tables_by_page"]
            extraction_method = ctx["extraction_method"]

            cls_info = classify_document_content(all_text, filename=file_name)
            source_type = "TIS" if cls_info["document_type"] == "TIS" or (
                "taxpayer information summary" in all_text.lower() and "annual information statement" not in all_text.lower()
            ) else "AIS"

            citations: List[SourceCitation] = []
            field_evidence: List[Dict[str, Any]] = []
            field_scores: List[float] = []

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
                for p_idx in range(len(doc)):
                    rects = doc[p_idx].search_for(target_text) if not ctx["used_ocr"] else []
                    if rects:
                        r = rects[0]
                        bbox = [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)]
                        citations.append(
                            SourceCitation(
                                field_name=field_name,
                                page_number=p_idx + 1,
                                bounding_box=bbox,
                                raw_text=target_text,
                                evidence_score=1.0 if matched_pattern else 0.5,
                                evidence_status="COORDINATE_VERIFIED" if matched_pattern else "NOT_LOCATED",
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

            pan_match = re.search(r"PAN[^\nA-Z0-9]{0,20}([A-Z]{5}[0-9]{4}[A-Z])", all_text, re.IGNORECASE)
            if not pan_match:
                pan_match = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", all_text.upper())
            pan = pan_match.group(1).upper() if pan_match else "UNKNOWN"
            field_scores.append(1.0 if pan_match else 0.0)

            name: Optional[str] = None
            statement_date: Optional[str] = None
            dob: Optional[str] = None
            for _, rows in tables_by_page:
                for row in rows:
                    for c_idx, cell in enumerate(row):
                        c_low = (cell or "").strip().lower()
                        adj = (row[c_idx + 1] or "").strip() if c_idx + 1 < len(row) else ""
                        if not name and re.fullmatch(r"taxpayer\s*name|name\s*of\s*assessee|name", c_low) and adj:
                            name = re.sub(r"\s+", " ", adj).strip()
                        if not dob and c_low == "date of birth" and adj:
                            dob = adj.strip()
                        if not statement_date and c_low in ("statement date", "generated on") and adj:
                            statement_date = adj.strip()

            if not name:
                name_match = re.search(r"Name\s*[:\-\n]\s*([A-Za-z0-9\s\.\,\-&]+?)(?:\r?\n|Financial|Date)", all_text, re.IGNORECASE)
                if name_match:
                    name = re.sub(r"\s+", " ", name_match.group(1)).strip()

            fy_match = re.search(r"(?:Financial\s*Year|FY)\s*[:\-\s]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
            fy = fy_match.group(1).replace(" ", "") if fy_match else "2025-26"
            ay_match = re.search(r"(?:Assessment\s*Year|AY)\s*[:\-\s]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
            ay = ay_match.group(1).replace(" ", "") if ay_match else "2026-27"

            items: List[AISTISItem] = []
            tds_tcs_entries: List[Dict[str, Any]] = []
            sft_entries: List[Dict[str, Any]] = []
            tis_summary_entries: List[Dict[str, Any]] = []
            tis_source_wise_entries: List[Dict[str, Any]] = []
            seen_items = set()

            def _add_ais_item(
                code: str,
                category: str,
                desc: str,
                entity: str,
                gross_val: float,
                taxable_val: float,
                tds_val: float,
                count: int = 1,
                cite_str: str = "",
                cite_label: str = "",
                feedback_status: str = "No feedback",
                table_row: Optional[int] = None,
            ):
                key = (code.upper(), round(gross_val, 2), round(taxable_val, 2))
                if key in seen_items:
                    return
                seen_items.add(key)
                items.append(
                    AISTISItem(
                        info_code=code.upper(),
                        category=category,
                        description=desc,
                        source_reporting_entity=entity,
                        gross_amount=gross_val,
                        taxable_amount=taxable_val,
                        tax_deducted=tds_val,
                        count=count,
                        feedback_status=feedback_status,
                    )
                )
                if cite_str:
                    field_scores.append(
                        find_coord_citation(
                            cite_str,
                            cite_label or f"{source_type} {code.upper()}",
                            True,
                            field_key=f"{source_type.lower()}.{code.upper()}",
                            norm_val={"code": code.upper(), "reported_value": gross_val, "processed_value": taxable_val, "tds": tds_val, "feedback": feedback_status},
                            table_row=table_row,
                        )
                    )

            # 1. Bracketed inline patterns ([TDS-192], [INT-SAV], [DIV-001], [SFT-017], [TDS-194J])
            tds192_m = re.search(
                r"\[TDS-192\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)(?:[^\n]*TDS\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?))?",
                all_text,
                re.IGNORECASE,
            )
            if tds192_m:
                desc, amt_s, tds_s = tds192_m.groups()
                gross_val = parse_inr_optional(amt_s) or 0.0
                tds_val = parse_inr_optional(tds_s) or 0.0
                _add_ais_item("TDS-192", "Salary", desc.strip(), "Salary Employer", gross_val, gross_val, tds_val, 12, amt_s.strip(), f"{source_type} Salary (TDS-192)", "No feedback")

            int_sav_m = re.search(
                r"\[INT-SAV\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            )
            if int_sav_m:
                desc, amt_s = int_sav_m.groups()
                amt_val = parse_inr_optional(amt_s) or 0.0
                _add_ais_item("INT-SAV", "Savings Bank Interest", desc.strip(), "Reporting Bank (SFT-005)", amt_val, amt_val, 0.0, 4, amt_s.strip(), f"{source_type} Savings Interest (INT-SAV)", "No feedback")

            for fd_m in re.finditer(
                r"\[(INT-FD|INT-TD|INT-DEP|SFT-005)\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            ):
                code, desc, amt_s = fd_m.groups()
                amt_val = parse_inr_optional(amt_s) or 0.0
                _add_ais_item(code.upper(), "Term Deposit / FD Interest", desc.strip(), "Reporting Bank / NBFC (SFT-005)", amt_val, amt_val, 0.0, 4, amt_s.strip(), f"{source_type} FD Interest ({code.upper()})", "No feedback")

            div_m = re.search(
                r"\[DIV-001\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            )
            if div_m:
                desc, amt_s = div_m.groups()
                amt_val = parse_inr_optional(amt_s) or 0.0
                tds_val = round(amt_val * 0.10, 2) if amt_val > 5000 else 0.0
                _add_ais_item("DIV-001", "Dividend Income", desc.strip(), "Domestic Listed Equities / Depositories", amt_val, amt_val, tds_val, 6, amt_s.strip(), f"{source_type} Dividend (DIV-001)", "No feedback")

            sft17_m = re.search(
                r"\[SFT-017\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            )
            if sft17_m:
                desc, amt_s = sft17_m.groups()
                gross_val = parse_inr_optional(amt_s) or 0.0
                _add_ais_item("SFT-017", "Capital Gains", desc.strip(), "AMC / Depository (SFT-017)", gross_val, gross_val, 0.0, 8, amt_s.strip(), f"{source_type} Securities (SFT-017)", "No feedback")

            for non_sal_m in re.finditer(
                r"\[(TDS-194[A-Z]?)\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)(?:[^\n]*TDS\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?))?",
                all_text,
                re.IGNORECASE,
            ):
                code, desc, amt_s, tds_s = non_sal_m.groups()
                cat, ent = _AIS_CODE_MAP.get(code.upper(), ("Other Receipts", "Reporting Entity"))
                amt_val = parse_inr_optional(amt_s) or 0.0
                tds_val = parse_inr_optional(tds_s) or 0.0
                _add_ais_item(code.upper(), cat, desc.strip(), ent, amt_val, amt_val, tds_val, 1, amt_s.strip(), f"{source_type} {code.upper()}", "No feedback")

            # 2. Structured pdfplumber tables (AIS Part B1/B2 and TIS Summary + Source-wise Summary)
            tis_codes_seen = set()
            for _, rows in tables_by_page:
                header_text = " ".join(" ".join(r) for r in rows[:2]).lower() if rows else ""
                is_part_b1_tds = "tax deducted" in header_text or "tax withheld" in header_text or "reported amount" in header_text
                is_part_b2_sft = "reported value" in header_text and "processed" in header_text and "information category" in header_text
                is_tis_summary = "value processed by system" in header_text and ("accepted by taxpayer" in header_text or "confirmed by source" in header_text or len(rows[0]) == 3)
                is_source_summary = "source-wise summary" in header_text or ("category" in header_text and "source" in header_text and "processed value" in header_text and not is_part_b2_sft)

                for r_idx, row in enumerate(rows):
                    if len(row) < 3:
                        continue
                    raw_col0 = (row[0] or "").strip()
                    if r_idx <= 1 and any(h in raw_col0.lower() for h in ("information category", "category", "part b")):
                        continue
                    code_cand = raw_col0.upper()
                    resolved_code = code_cand if code_cand in _AIS_CODE_MAP else _resolve_natural_ais_code(raw_col0)
                    if not resolved_code or resolved_code not in _AIS_CODE_MAP:
                        continue

                    reporting_source = re.sub(r"\s+", " ", (row[1] or "")).strip() if len(row) >= 2 and not extract_clean_cell_number(row[1]) else raw_col0
                    desc_low = reporting_source.lower()
                    if resolved_code in ("SFT-017", "SFT-018") and any(k in desc_low for k in ("purchase cost", "cost of acquisition")):
                        continue

                    # Collect numeric columns cleanly
                    start_idx = 1 if (raw_col0.upper() not in _AIS_CODE_MAP and extract_clean_cell_number(row[1])) else 2
                    nums: List[float] = []
                    raw_amt_cell = ""
                    for c in row[start_idx:]:
                        cn = extract_clean_cell_number(c)
                        if cn:
                            nv = parse_inr_optional(cn)
                            if nv is not None:
                                if not raw_amt_cell:
                                    raw_amt_cell = cn
                                nums.append(nv)
                    if not nums:
                        continue

                    feedback_cell = next(
                        (
                            _normalize_feedback_status(c)
                            for c in reversed(row)
                            if (c or "").strip() and not extract_clean_cell_number(c) and any(k in (c or "").lower() for k in ("feedback", "accepted", "denied", "modified", "pending"))
                        ),
                        "No feedback",
                    )

                    reported_val = nums[0]
                    processed_val = nums[1] if (is_part_b2_sft or is_source_summary) and len(nums) >= 2 else reported_val
                    derived_val = nums[1] if is_tis_summary and len(nums) >= 2 else processed_val
                    tds_val = nums[1] if is_part_b1_tds and len(nums) >= 2 else 0.0

                    cat, default_ent = _AIS_CODE_MAP[resolved_code]
                    entity_clean = reporting_source if reporting_source != raw_col0 else default_ent

                    if is_source_summary:
                        tis_source_wise_entries.append(
                            {
                                "information_category": raw_col0,
                                "info_code": resolved_code,
                                "reporting_source": entity_clean,
                                "reported_value": reported_val,
                                "processed_value": processed_val,
                                "feedback_status": feedback_cell,
                            }
                        )
                        if resolved_code in tis_codes_seen:
                            continue

                    if is_tis_summary:
                        tis_summary_entries.append(
                            {
                                "information_category": raw_col0,
                                "info_code": resolved_code,
                                "processed_value": reported_val,
                                "derived_or_confirmed_value": derived_val,
                            }
                        )

                    if is_part_b1_tds and not is_part_b2_sft:
                        tds_tcs_entries.append(
                            {
                                "information_category": raw_col0,
                                "info_code": resolved_code,
                                "reporting_source": entity_clean,
                                "reported_value": reported_val,
                                "tax_deducted": tds_val,
                                "feedback_status": feedback_cell,
                                "table_row": r_idx + 1,
                            }
                        )

                    if is_part_b2_sft:
                        sft_code = "SFT-005" if resolved_code == "INT-TD" else resolved_code
                        overlaps = None
                        if resolved_code == "INT-TD" and any(e["info_code"] == "TDS-194A" and abs(e["reported_value"] - reported_val) < 1.0 for e in tds_tcs_entries):
                            overlaps = "TDS-194A"
                        sft_entries.append(
                            {
                                "information_category": raw_col0,
                                "info_code": sft_code,
                                "reporting_source": entity_clean,
                                "reported_value": reported_val,
                                "processed_value": processed_val,
                                "derived_value": processed_val,
                                "feedback_status": feedback_cell,
                                "overlaps_with": overlaps,
                                "table_row": r_idx + 1,
                            }
                        )

                    # Do not double-count overlapping TDS-194A and SFT FD interest or TIS source-wise summary rows into unified items[]
                    if resolved_code == "INT-TD" and any(it.info_code == "TDS-194A" and abs(it.taxable_amount - reported_val) < 1.0 for it in items):
                        continue
                    if resolved_code == "TDS-192" and any(it.info_code == "TDS-192" and abs(it.taxable_amount - reported_val) < 1.0 for it in items):
                        continue
                    if resolved_code == "INT-SAV" and any(it.info_code == "INT-SAV" and abs(it.taxable_amount - reported_val) < 1.0 for it in items):
                        continue

                    tis_codes_seen.add(resolved_code)
                    if resolved_code in ("SFT-017", "SFT-018") and "sale proceeds" in desc_low:
                        has_gain = any(r[0].strip().upper() == resolved_code and "gain" in (r[1] if len(r) > 1 else "").lower() for r in rows)
                        if has_gain:
                            continue

                    _add_ais_item(
                        resolved_code,
                        cat,
                        entity_clean,
                        default_ent,
                        reported_val,
                        processed_val,
                        tds_val,
                        1,
                        raw_amt_cell,
                        f"{source_type} {cat} ({resolved_code})",
                        feedback_status=feedback_cell,
                        table_row=r_idx + 1,
                    )

            if pan != "UNKNOWN":
                field_scores.append(find_coord_citation(pan, "Assessee PAN", True, field_key="pan", norm_val=pan))

            total_income = round(sum(i.taxable_amount for i in items), 2)
            total_tds = round(sum(i.tax_deducted for i in items), 2)

            data = AISTISData(
                pan=pan,
                taxpayer_name=name or "Unknown Taxpayer",
                financial_year=fy,
                assessment_year=ay,
                items=items,
                total_reported_income=total_income,
                total_tds_reported=total_tds,
            )

            computed_evidence_score = round(sum(field_scores) / len(field_scores), 4) if field_scores else 0.0
            payload = data.model_dump()
            payload.update(
                {
                    "document_subtype": source_type,
                    "source_type": source_type,
                    "statement_date": statement_date,
                    "date_of_birth": dob,
                    "tds_tcs_entries": tds_tcs_entries,
                    "sft_entries": sft_entries,
                    "tis_category_summary": tis_summary_entries,
                    "tis_source_wise_summary": tis_source_wise_entries,
                    "deduplication_note": "AIS & TIS stored as separate evidence sources; overlapping SFT Deposit Interest & TDS-194A flagged without double counting.",
                    "extraction_method": extraction_method,
                    "parser_version": PARSER_VERSION,
                    "field_evidence": field_evidence,
                }
            )

            return ExtractionResult(
                document_id=f"{source_type.lower()}-{pan}",
                document_type="AIS_TIS",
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
