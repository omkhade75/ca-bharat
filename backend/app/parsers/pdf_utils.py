"""
Shared PDF, Password, Table, Currency & Local OCR Utilities (Phase 02)
Used uniformly across Form16Parser, Form26ASParser, AISTISParser, and StructuredDocumentExtractor
without duplicating extraction or OCR fallback code.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from typing import Any, Dict, List, Optional, Tuple

import fitz
import pdfplumber

from .local_ocr import ocr_pdf_pages


_NA_TOKENS = {"", "-", "--", "n/a", "na", "nil", "none", "null", "unknown", "not allotted"}
_NUM_RE = re.compile(r"^[+-]?(?:Rs\.?|INR|₹)?\s*(?:\(\s*)?[0-9][0-9,]*(?:\.[0-9]{1,2})?\s*\)?$", re.IGNORECASE)


def strip_watermark_tokens(raw: Any) -> str:
    """
    Removes diagonal watermark fragments (isolated 1-letter lines or stacked capital prefixes
    before digits/dates/codes, e.g. 'C\\nE2,000,000' -> '2,000,000', 'P\\nS\\nBank' -> 'Bank')
    while preserving genuine single-letter status codes ('F', 'P', 'A').
    """
    s = str(raw or "").strip()
    if not s:
        return ""
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    if len(lines) == 1:
        # Handle inline joined watermark + formatted number like "E2,000,000" or "TEST-FD-001 N" (never strip Q1..Q4)
        one = re.sub(r"^(?!Q[1-4]\b)[A-Z](?=[0-9][0-9,]{1,}(?:\.[0-9]{1,2})?$)", "", lines[0])
        one = re.sub(r"\s+[CEMNPST]$", "", one)
        return one.strip()
    # Multi-line cell: drop leading isolated single-letter watermark lines when followed by real content
    while len(lines) > 1 and re.fullmatch(r"[A-Z]", lines[0]):
        lines.pop(0)
    while len(lines) > 1 and re.fullmatch(r"[A-Z]", lines[-1]):
        lines.pop()
    # Also strip stray capital letter glued to start of numeric/date line after watermark intersection
    cleaned_lines = [
        re.sub(r"^(?!Q[1-4]\b)[A-Z](?=[0-9][0-9,]{1,}(?:\.[0-9]{1,2})?$)", "", ln)
        for ln in lines
    ]
    return re.sub(r"\s+", " ", "\n".join(cleaned_lines)).strip()


def norm_cell(cell: Any) -> str:
    return strip_watermark_tokens(cell)


def parse_inr_optional(raw: Any) -> Optional[float]:
    """
    Parses Indian/standard numeric currency string into float.
    Returns 0.0 ONLY when '0' / '0.00' is explicitly present in the source;
    returns None for blank / '-' / 'N/A' / unparseable tokens (never coerces missing to zero).
    """
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        if raw != raw:
            return None
        return float(raw)
    if isinstance(raw, Decimal):
        return float(raw) if raw.is_finite() else None

    s = str(raw).strip()
    if s.lower() in _NA_TOKENS:
        return None

    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1].strip()

    s = (
        s.replace("₹", "")
        .replace("Rs.", "")
        .replace("Rs", "")
        .replace("INR", "")
        .replace(",", "")
        .replace(" ", "")
        .strip()
    )
    if s.lower() in _NA_TOKENS:
        return None
    if not re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", s):
        return None
    try:
        dec = Decimal(s)
    except InvalidOperation:
        return None
    val = float(-dec if negative else dec)
    return round(val, 2)


def extract_clean_cell_number(cell: Any) -> Optional[str]:
    """Cleans single-cell formatted number, ignoring stray single-letter watermark prefixes."""
    raw = str(cell or "").strip()
    if not raw:
        return None
    cleaned = re.sub(r"\s+", " ", raw).strip()
    if _NUM_RE.match(cleaned):
        return re.sub(r"^(?:Rs\.?|INR|₹)\s*", "", cleaned, flags=re.IGNORECASE).strip()
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if lines:
        last_line = re.sub(r"^[A-Z](?=[0-9])", "", lines[-1])
        if _NUM_RE.match(last_line):
            return re.sub(r"^(?:Rs\.?|INR|₹)\s*", "", last_line, flags=re.IGNORECASE).strip()
    return None


def _reconstruct_rows_from_ocr_lines(ocr_lines: List[Dict[str, Any]], y_tol: float = 8.0) -> List[List[str]]:
    """Groups spatially aligned OCR lines into row cells ordered left-to-right by X coordinate."""
    valid = []
    for ln in ocr_lines or []:
        txt = str(ln.get("text") or "").strip()
        bx = ln.get("bbox") or [0.0, 0.0, 0.0, 0.0]
        if not txt or len(bx) < 4:
            continue
        cy = (float(bx[1]) + float(bx[3])) / 2.0
        valid.append((cy, float(bx[0]), txt))
    if not valid:
        return []
    valid.sort(key=lambda item: (item[0], item[1]))
    grouped: List[List[Tuple[float, float, str]]] = []
    for item in valid:
        if not grouped:
            grouped.append([item])
            continue
        avg_cy = sum(x[0] for x in grouped[-1]) / len(grouped[-1])
        if abs(item[0] - avg_cy) <= y_tol:
            grouped[-1].append(item)
        else:
            grouped.append([item])
    rows: List[List[str]] = []
    for grp in grouped:
        grp_sorted = sorted(grp, key=lambda x: x[1])
        cells = [norm_cell(x[2]) for x in grp_sorted if norm_cell(x[2])]
        if cells:
            rows.append(cells)
    return rows


def open_pdf_with_text_and_ocr(
    pdf_path: str,
    passwords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Opens a PDF safely (handling passwords), extracts page-wise text and pdfplumber tables,
    and automatically runs local offline OCR if a PDF is scanned (image-only).
    Raises ValueError on bad password or completely unreadable scan.
    """
    doc = fitz.open(pdf_path)
    unlock_pwd_used: Optional[str] = None
    if doc.is_encrypted or doc.needs_pass:
        unlocked = False
        for pwd in (passwords or []):
            if pwd and doc.authenticate(str(pwd)) > 0:
                unlocked = True
                unlock_pwd_used = str(pwd)
                break
        if not unlocked:
            doc.close()
            raise ValueError("PDF is password-protected; provide authorized document password (e.g. PAN/DOB) to unlock.")

    page_texts: List[str] = []
    for idx in range(len(doc)):
        page_texts.append(doc[idx].get_text("text") or "")

    total_chars = sum(len(t.strip()) for t in page_texts)
    image_only_indices = [idx for idx, t in enumerate(page_texts) if len(t.strip()) < 20]
    used_ocr = False
    ocr_engine: Optional[str] = None
    ocr_lines_by_page: Dict[int, List[Dict[str, Any]]] = {}
    ocr_reconstructed_tables: List[Tuple[int, List[List[str]]]] = []

    if image_only_indices:
        # Run local offline OCR on full scanned PDFs OR individual scanned pages inside mixed digital/scan PDFs
        ocr_res = ocr_pdf_pages(doc, page_indices=None if total_chars < 20 else image_only_indices)
        if ocr_res.get("ok"):
            used_ocr = True
            ocr_engine = ocr_res.get("engine")
            for p_info in ocr_res.get("pages") or []:
                pno = int(p_info["page_number"])
                if not p_info.get("ok"):
                    continue
                lines = p_info.get("lines") or []
                ocr_lines_by_page[pno] = lines
                # Reconstruct visual left-to-right row order using bounding-box Y coordinates
                rows = _reconstruct_rows_from_ocr_lines(lines)
                if rows:
                    ocr_reconstructed_tables.append((pno - 1, rows))
                    if 0 <= (pno - 1) < len(page_texts):
                        page_texts[pno - 1] = "\n".join(" | ".join(r) for r in rows)
                elif 0 <= (pno - 1) < len(page_texts):
                    page_texts[pno - 1] = p_info.get("text") or ""
        elif total_chars < 20:
            err = ocr_res.get("error") or "No selectable text found and local OCR could not decode document."
            doc.close()
            raise ValueError(f"Unreadable scanned PDF: {err}")

    all_text = "\n".join(f"\n--- PAGE {i + 1} ---\n{txt}" for i, txt in enumerate(page_texts))

    tables_by_page: List[Tuple[int, List[List[str]]]] = []
    if total_chars >= 20:
        try:
            with pdfplumber.open(pdf_path, password=unlock_pwd_used) as plumber_pdf:
                for p_idx, p_page in enumerate(plumber_pdf.pages):
                    if p_idx in image_only_indices:
                        continue
                    for tbl in (p_page.extract_tables() or []):
                        cleaned_rows = [[norm_cell(c) for c in row] for row in (tbl or []) if row and any(c is not None and str(c).strip() for c in row)]
                        if cleaned_rows:
                            tables_by_page.append((p_idx, cleaned_rows))
        except Exception:
            tables_by_page = []
    if ocr_reconstructed_tables:
        tables_by_page.extend(ocr_reconstructed_tables)
        tables_by_page.sort(key=lambda item: item[0])

    return {
        "doc": doc,
        "page_texts": page_texts,
        "all_text": all_text,
        "tables_by_page": tables_by_page,
        "used_ocr": used_ocr,
        "ocr_engine": ocr_engine,
        "ocr_lines_by_page": ocr_lines_by_page,
        "extraction_method": ocr_engine or "PYMUPDF_PDFPLUMBER",
    }


def extract_borderless_text_tables(
    pdf_path: str,
    passwords: Optional[List[str]] = None,
) -> List[Tuple[int, List[List[str]]]]:
    """Extracts column-aligned tables for borderless Indian bank/ledger PDFs lacking drawn grid lines."""
    unlock_pwd: Optional[str] = None
    try:
        d = fitz.open(pdf_path)
        try:
            if d.is_encrypted or d.needs_pass:
                for pwd in (passwords or []):
                    if pwd and d.authenticate(str(pwd)) > 0:
                        unlock_pwd = str(pwd)
                        break
        finally:
            d.close()
    except Exception:
        pass

    out: List[Tuple[int, List[List[str]]]] = []
    try:
        with pdfplumber.open(pdf_path, password=unlock_pwd) as plumber_pdf:
            for p_idx, p_page in enumerate(plumber_pdf.pages):
                raw_tables = p_page.extract_tables(
                    {
                        "vertical_strategy": "text",
                        "horizontal_strategy": "text",
                        "snap_tolerance": 4,
                        "join_tolerance": 3,
                    }
                ) or []
                for tbl in raw_tables:
                    cleaned_rows = [[norm_cell(c) for c in row] for row in (tbl or []) if row and any(c is not None and str(c).strip() for c in row)]
                    if cleaned_rows:
                        out.append((p_idx, cleaned_rows))
    except Exception:
        return []
    return out
