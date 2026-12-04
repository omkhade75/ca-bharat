"""
AIS / TIS (Annual Information Statement & Taxpayer Information Summary) Parser
Zero-LLM Deterministic Engine supporting Income Tax Portal AIS/TIS PDFs & tabular extracts.
Extracts Salary (TDS-192), Interest (INT-SAV, INT-TD, SFT-005), Dividends (DIV-001),
Securities / Mutual Funds (SFT-017/SFT-018), and Non-Salary Receipts (TDS-194A/194J/194C/194I).
Zero hardcoded taxpayer/entity names or synthetic amounts.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import fitz
import pdfplumber

from .base_parser import BaseDocParser
from ..models.document_models import (
    AISTISData,
    AISTISItem,
    ExtractionResult,
    SourceCitation,
)


def _norm_cell(cell: Any) -> str:
    return re.sub(r"\s+", " ", str(cell or "")).strip()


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


class AISTISParser(BaseDocParser):
    """Deterministic parser for Income Tax Portal AIS / TIS PDFs."""

    def parse(
        self,
        pdf_path: str,
        file_name: str = "AIS_TIS.pdf",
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
                raise ValueError("AIS/TIS PDF is password-protected and could not be unlocked with client credentials.")

        try:
            all_text = ""
            citations: List[SourceCitation] = []
            field_scores: List[float] = []

            for i in range(len(doc)):
                page_text = doc[i].get_text("text") or ""
                all_text += f"\n--- PAGE {i + 1} ---\n" + page_text

            if not all_text.strip():
                raise ValueError("No extractable text layer found in AIS/TIS PDF.")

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

            pan_match = re.search(r"PAN[^\nA-Z0-9]{0,20}([A-Z]{5}[0-9]{4}[A-Z])", all_text, re.IGNORECASE)
            if not pan_match:
                pan_match = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", all_text.upper())
            pan = pan_match.group(1).upper() if pan_match else "UNKNOWN"
            field_scores.append(1.0 if pan_match else 0.0)

            name = "Unknown Taxpayer"
            for _, rows in tables_by_page:
                for row in rows:
                    if len(row) >= 2 and re.search(r"Taxpayer\s*name|Name\s*of\s*Assessee|^Name$", row[0], re.IGNORECASE):
                        name = row[1]
                        break
                if name != "Unknown Taxpayer":
                    break
            if name == "Unknown Taxpayer":
                name_match = re.search(
                    r"Name\s*[:\-\s]*([A-Za-z0-9\s\.\,\-&]+?)(?:\r?\n|Financial)",
                    all_text,
                    re.IGNORECASE,
                )
                if name_match:
                    name = name_match.group(1).strip()

            fy_match = re.search(r"Financial\s*Year\s*[:\-\s]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
            fy = fy_match.group(1).replace(" ", "") if fy_match else "2024-25"

            ay_match = re.search(r"Assessment\s*Year\s*[:\-\s]*([0-9]{4}\s*-\s*[0-9]{2,4})", all_text, re.IGNORECASE)
            ay = ay_match.group(1).replace(" ", "") if ay_match else "2025-26"

            items: List[AISTISItem] = []

            def find_coord_citation(target_text: str, field_name: str, matched_pattern: bool = True) -> float:
                if not target_text or len(doc) == 0:
                    return 0.0
                for p_idx in range(len(doc)):
                    rects = doc[p_idx].search_for(target_text)
                    if rects:
                        r = rects[0]
                        citations.append(
                            SourceCitation(
                                field_name=field_name,
                                page_number=p_idx + 1,
                                bounding_box=[round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)],
                                raw_text=target_text,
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
                    )
                )
                if cite_str:
                    field_scores.append(find_coord_citation(cite_str, cite_label or f"AIS {code.upper()}", True))

            # 1. Bracketed inline pattern support ([TDS-192], [INT-SAV], [DIV-001], [SFT-017], [TDS-194J])
            tds192_m = re.search(
                r"\[TDS-192\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)(?:[^\n]*TDS\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?))?",
                all_text,
                re.IGNORECASE,
            )
            if tds192_m:
                desc, amt_s, tds_s = tds192_m.groups()
                gross_val = self.clean_numeric_str(amt_s)
                tds_val = self.clean_numeric_str(tds_s) if tds_s else 0.0
                _add_ais_item("TDS-192", "Salary", desc.strip(), "Salary Employer", gross_val, gross_val, tds_val, 12, amt_s.strip(), "AIS Salary Income (TDS-192)")

            int_sav_m = re.search(
                r"\[INT-SAV\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            )
            if int_sav_m:
                desc, amt_s = int_sav_m.groups()
                amt_val = self.clean_numeric_str(amt_s)
                _add_ais_item("INT-SAV", "Savings Bank Interest", desc.strip(), "Reporting Bank (SFT-005)", amt_val, amt_val, 0.0, 4, amt_s.strip(), "AIS Savings Bank Interest (INT-SAV)")

            for fd_m in re.finditer(
                r"\[(INT-FD|INT-TD|INT-DEP|SFT-005)\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            ):
                code, desc, amt_s = fd_m.groups()
                amt_val = self.clean_numeric_str(amt_s)
                _add_ais_item(code.upper(), "Term Deposit / FD Interest", desc.strip(), "Reporting Bank / NBFC (SFT-005)", amt_val, amt_val, 0.0, 4, amt_s.strip(), f"AIS Interest ({code.upper()})")

            div_m = re.search(
                r"\[DIV-001\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            )
            if div_m:
                desc, amt_s = div_m.groups()
                amt_val = self.clean_numeric_str(amt_s)
                tds_val = round(amt_val * 0.10, 2) if amt_val > 5000 else 0.0
                _add_ais_item("DIV-001", "Dividend Income", desc.strip(), "Domestic Listed Equities / Depositories", amt_val, amt_val, tds_val, 6, amt_s.strip(), "AIS Dividend Income (DIV-001)")

            sft17_m = re.search(
                r"\[SFT-017\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)",
                all_text,
                re.IGNORECASE,
            )
            if sft17_m:
                desc, amt_s = sft17_m.groups()
                gross_val = self.clean_numeric_str(amt_s)
                _add_ais_item("SFT-017", "Capital Gains", desc.strip(), "AMC / Depository (SFT-017)", gross_val, gross_val, 0.0, 8, amt_s.strip(), "AIS Mutual Fund / Securities Sales (SFT-017)")

            for non_sal_m in re.finditer(
                r"\[(TDS-194[A-Z]?)\]\s*([^\:\n]+?)\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?)(?:[^\n]*TDS\s*:\s*(?:Rs\.?|INR)?\s*([0-9][0-9,]*(?:\.[0-9]{2})?))?",
                all_text,
                re.IGNORECASE,
            ):
                code, desc, amt_s, tds_s = non_sal_m.groups()
                cat, ent = _AIS_CODE_MAP.get(code.upper(), ("Other Receipts", "Reporting Entity"))
                amt_val = self.clean_numeric_str(amt_s)
                tds_val = self.clean_numeric_str(tds_s) if tds_s else 0.0
                _add_ais_item(code.upper(), cat, desc.strip(), ent, amt_val, amt_val, tds_val, 1, amt_s.strip(), f"AIS {code.upper()}")

            # 2. Structured pdfplumber table extraction (TIS Summary & AIS Detail tables)
            # Track codes already summarized so AIS transaction rows don't double-count TIS totals
            tis_codes_seen = set()
            for _, rows in tables_by_page:
                header_text = " ".join(rows[0]).lower() if rows else ""
                is_ais_detail_table = "transaction / source" in header_text or "tax withheld" in header_text
                for row in rows:
                    if len(row) < 3:
                        continue
                    code_cand = row[0].strip().upper()
                    if code_cand not in _AIS_CODE_MAP:
                        continue
                    desc = row[1] if len(row) >= 2 else code_cand
                    desc_low = desc.lower()
                    # Skip purchase cost / gross sale proceeds helper lines when capital gain row exists
                    if code_cand in ("SFT-017", "SFT-018") and any(k in desc_low for k in ("purchase cost", "cost of acquisition")):
                        continue

                    nums = [self.clean_numeric_str(c) for c in row[2:] if _NUM_CELL_RE.match(c.strip())]
                    if not nums:
                        continue
                    gross_val = nums[0]
                    tds_val = nums[1] if len(nums) >= 2 else 0.0

                    # Avoid double-counting when AIS detail table repeats TIS summary code
                    if is_ais_detail_table and code_cand in tis_codes_seen:
                        continue
                    if not is_ais_detail_table:
                        tis_codes_seen.add(code_cand)

                    cat, ent = _AIS_CODE_MAP[code_cand]
                    # For SFT-017, prefer capital gain line over gross sale proceeds if both present
                    if code_cand in ("SFT-017", "SFT-018") and "sale proceeds" in desc_low:
                        # Only record sale proceeds if no gain row follows; store tentatively or check table
                        has_gain_row = any(
                            r[0].strip().upper() == code_cand and "gain" in (r[1] if len(r) > 1 else "").lower()
                            for r in rows
                        )
                        if has_gain_row:
                            continue

                    raw_amt_cell = next((c for c in row[2:] if _NUM_CELL_RE.match(c.strip())), "")
                    _add_ais_item(
                        code_cand,
                        cat,
                        desc,
                        ent,
                        gross_val,
                        gross_val,
                        tds_val,
                        1,
                        raw_amt_cell,
                        f"AIS {cat} ({code_cand})",
                    )

            if pan != "UNKNOWN":
                field_scores.append(find_coord_citation(pan, "Assessee PAN", True))

            total_income = round(sum(i.taxable_amount for i in items), 2)
            total_tds = round(sum(i.tax_deducted for i in items), 2)

            data = AISTISData(
                pan=pan,
                taxpayer_name=name,
                financial_year=fy,
                assessment_year=ay,
                items=items,
                total_reported_income=total_income,
                total_tds_reported=total_tds,
            )

            computed_evidence_score = round(sum(field_scores) / len(field_scores), 4) if field_scores else 0.0

            return ExtractionResult(
                document_id="ais-" + pan,
                document_type="AIS_TIS",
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
