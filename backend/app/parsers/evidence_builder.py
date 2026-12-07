"""
Standardized Per-Field Source Evidence Builder (Phase 02)
Ensures every extracted financial field retains complete deterministic provenance:
- raw_label, raw_source_text, normalized_value
- document_id, filename, page_number, bounding_box
- table_row / worksheet_cell, extraction_method, parser_version, processing_status
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


PARSER_VERSION = "2.0.0-phase2"


def make_field_evidence(
    *,
    field_key: str,
    raw_label: str,
    raw_source_text: Optional[str],
    normalized_value: Any,
    filename: str,
    document_id: Optional[str] = None,
    page_number: Optional[int] = 1,
    bounding_box: Optional[List[float]] = None,
    table_row: Optional[int] = None,
    worksheet_cell: Optional[str] = None,
    extraction_method: str = "PYMUPDF_PDFPLUMBER",
    parser_version: str = PARSER_VERSION,
    processing_status: Optional[str] = None,
) -> Dict[str, Any]:
    bbox = [round(float(x), 2) for x in (bounding_box or [0.0, 0.0, 0.0, 0.0])[:4]]
    has_bbox = bbox != [0.0, 0.0, 0.0, 0.0]
    if processing_status is None:
        if normalized_value is None and (raw_source_text is None or not str(raw_source_text).strip()):
            processing_status = "MISSING_IN_SOURCE"
        elif has_bbox:
            processing_status = "COORDINATE_VERIFIED"
        else:
            processing_status = "EXTRACTED"

    return {
        "field_key": field_key,
        "raw_label": raw_label,
        "raw_source_text": raw_source_text,
        "normalized_value": normalized_value,
        "document_id": document_id,
        "filename": filename,
        "page_number": page_number,
        "bounding_box": bbox if has_bbox else None,
        "table_row": table_row,
        "worksheet_cell": worksheet_cell,
        "extraction_method": extraction_method,
        "parser_version": parser_version,
        "processing_status": processing_status,
    }


def stamp_document_id_on_evidence(extracted_data: Dict[str, Any], document_id: str) -> Dict[str, Any]:
    """Backfills the persisted DB document_id onto all field_evidence entries without altering extracted values."""
    if not isinstance(extracted_data, dict):
        return extracted_data
    ev_list = extracted_data.get("field_evidence")
    if isinstance(ev_list, list):
        for entry in ev_list:
            if isinstance(entry, dict) and not entry.get("document_id"):
                entry["document_id"] = document_id
    ev_map = extracted_data.get("field_evidence_map")
    if isinstance(ev_map, dict):
        for entry in ev_map.values():
            if isinstance(entry, dict) and not entry.get("document_id"):
                entry["document_id"] = document_id
    return extracted_data


def build_evidence_from_citations(
    citations: List[Dict[str, Any]],
    *,
    filename: str,
    extraction_method: str,
    existing_evidence: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Merges structured field_evidence with SourceCitation records when parsers only produced citations."""
    result: List[Dict[str, Any]] = list(existing_evidence or [])
    seen_keys = {e.get("field_key") for e in result if isinstance(e, dict) and e.get("field_key")}
    for c in citations or []:
        if not isinstance(c, dict):
            continue
        fk = str(c.get("field_name") or "").strip()
        if not fk or fk in seen_keys:
            continue
        seen_keys.add(fk)
        bbox = c.get("bounding_box") or [0.0, 0.0, 0.0, 0.0]
        raw_t = str(c.get("raw_text") or "")
        loc = str(c.get("evidence_status") or "EXTRACTED")
        ws_cell = None
        tbl_row = None
        m_ws = re.search(r"([A-Za-z0-9_]+![A-Z]{1,4}\d+)", raw_t)
        if m_ws:
            ws_cell = m_ws.group(1)
        m_row = re.search(r"\brow\s+(\d+)\b", raw_t, re.IGNORECASE)
        if m_row:
            try:
                tbl_row = int(m_row.group(1))
            except ValueError:
                pass
        result.append(
            make_field_evidence(
                field_key=fk,
                raw_label=fk,
                raw_source_text=raw_t,
                normalized_value=raw_t,
                filename=c.get("document_name") or filename,
                page_number=int(c.get("page_number") or 1),
                bounding_box=bbox,
                table_row=tbl_row,
                worksheet_cell=ws_cell,
                extraction_method=extraction_method,
                processing_status=loc,
            )
        )
    return result
