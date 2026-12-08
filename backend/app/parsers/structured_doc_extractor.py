"""
Generic Financial Document Intelligence Extractor (PDF, XLSX, CSV & OCR Fallback)
Zero hardcoding by taxpayer name, case ID, or file name.
Uses PyMuPDF (fitz) word geometry, pdfplumber tables, OpenPyXL worksheet inspection,
Python CSV reader, Decimal arithmetic, and optional pytesseract OCR fallback.
"""

from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import shutil
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

import fitz
import openpyxl
import pdfplumber

from ..models.document_models import SourceCitation


_NA_TOKENS = {"", "-", "--", "n/a", "na", "nil", "none", "null", "unknown"}


def parse_financial_decimal(raw: Any) -> Optional[Decimal]:
    """
    Normalizes Indian & international currency numbers into exact Decimal.
    Returns None for blank or N/A tokens (never coerces missing data to 0).
    """
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, Decimal):
        return raw if raw.is_finite() else None
    if isinstance(raw, int):
        return Decimal(raw)
    if isinstance(raw, float):
        if raw != raw:
            return None
        return Decimal(str(raw))

    text = str(raw).strip()
    if text.lower() in _NA_TOKENS:
        return None

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()

    text = (
        text.replace("₹", "")
        .replace("Rs.", "")
        .replace("Rs", "")
        .replace("INR", "")
        .replace(",", "")
        .replace(" ", "")
        .strip()
    )
    if text.lower() in _NA_TOKENS:
        return None
    if not re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", text):
        return None
    try:
        dec = Decimal(text)
    except InvalidOperation:
        return None
    return -dec if negative else dec


def _dec_to_num(val: Optional[Decimal]) -> Optional[float]:
    if val is None:
        return None
    return float(val.quantize(Decimal("0.01"))) if val != val.to_integral_value() else float(val)


def sanitize_excel_formula_injection(value: Any) -> Any:
    """Prevents spreadsheet formula injection when exporting untrusted source strings."""
    if not isinstance(value, str):
        return value
    stripped = value.lstrip()
    if stripped.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def _is_subtotal_label(label: str) -> bool:
    low = (label or "").strip().lower()
    if not low:
        return False
    return bool(
        re.match(
            r"^(?:total|sub[-\s]?total|grand\s+total|net\s+(?:book\s+)?profit|profit\s+before\s+tax|gross\s+(?:salary|total)|total\s+expenses|total\s+credits|total\s+assets)\b",
            low,
        )
    )


def _is_footer_or_note_row(cells: List[str], header_len: int) -> bool:
    non_empty = [c for c in cells if str(c or "").strip()]
    if not non_empty:
        return True
    first = non_empty[0].strip().lower()
    if header_len >= 2 and len(non_empty) == 1 and (
        "synthetic" in first
        or "demo only" in first
        or "note" in first
        or "not valid" in first
    ):
        return True
    return False


def _cluster_words_into_table_rows(page: fitz.Page) -> List[Dict[str, Any]]:
    """
    Groups PyMuPDF words into horizontal rows (shared y) and splits columns by horizontal gaps,
    preserving bounding boxes `[x0, y0, x1, y1]` for every row and cell.
    """
    words = page.get_text("words") or []
    if not words:
        return []
    # words: (x0, y0, x1, y1, word, block_no, line_no, word_no)
    sorted_words = sorted(words, key=lambda w: (round(w[1], 1), w[0]))
    lines: List[List[Tuple[Any, ...]]] = []
    for w in sorted_words:
        if not lines:
            lines.append([w])
            continue
        prev_y = sum(item[1] for item in lines[-1]) / len(lines[-1])
        if abs(w[1] - prev_y) <= 3.5:
            lines[-1].append(w)
        else:
            lines.append([w])

    structured_rows: List[Dict[str, Any]] = []
    for line in lines:
        line_sorted = sorted(line, key=lambda w: w[0])
        cells: List[Dict[str, Any]] = []
        curr_words = [line_sorted[0]]
        for w in line_sorted[1:]:
            prev_x1 = curr_words[-1][2]
            if w[0] - prev_x1 > 14.0:
                cells.append({
                    "text": " ".join(x[4] for x in curr_words).strip(),
                    "bbox": [
                        round(min(x[0] for x in curr_words), 2),
                        round(min(x[1] for x in curr_words), 2),
                        round(max(x[2] for x in curr_words), 2),
                        round(max(x[3] for x in curr_words), 2),
                    ],
                })
                curr_words = [w]
            else:
                curr_words.append(w)
        if curr_words:
            cells.append({
                "text": " ".join(x[4] for x in curr_words).strip(),
                "bbox": [
                    round(min(x[0] for x in curr_words), 2),
                    round(min(x[1] for x in curr_words), 2),
                    round(max(x[2] for x in curr_words), 2),
                    round(max(x[3] for x in curr_words), 2),
                ],
            })
        structured_rows.append(
            {
                "cells": cells,
                "texts": [c["text"] for c in cells],
                "line_text": " | ".join(c["text"] for c in cells),
                "bbox": [
                    round(min(c["bbox"][0] for c in cells), 2),
                    round(min(c["bbox"][1] for c in cells), 2),
                    round(max(c["bbox"][2] for c in cells), 2),
                    round(max(c["bbox"][3] for x in cells for c in [x]), 2),
                ],
            }
        )
    return structured_rows


def _try_ocr_pdf_pages(doc: fitz.Document) -> Tuple[List[Tuple[int, str]], bool]:
    """Runs local offline OCR (Tesseract or Windows.Media.Ocr) when a PDF has no selectable text layer."""
    from .local_ocr import ocr_pdf_pages

    res = ocr_pdf_pages(doc)
    if not res.get("ok"):
        return [], False
    return [(int(p["page_number"]), str(p.get("text") or "")) for p in (res.get("pages") or [])], True


def _detect_doc_subtype(full_text: str, headers: List[str], filename: str = "") -> str:
    from .doc_classifier import classify_document_content

    low = (full_text + "\n" + " ".join(headers)).lower()
    if "balance sheet" in low or ("liabilities/equity" in low and "assets" in low):
        return "BALANCE_SHEET"
    if (
        "profit and loss" in low
        or "profit & loss" in low
        or ("sales turnover" in low and "total expenses" in low)
        or ("revenue excluding gst" in low and "profit before tax" in low)
    ):
        return "PROFIT_LOSS"
    if "transaction history" in low or ("debit inr" in low and "credit inr" in low and "balance inr" in low):
        return "BANK_STATEMENT"
    if "land and cultivation record" in low or ("survey / gat reference" in low and "crop season" in low):
        return "AGRICULTURAL_LAND_RECORD"
    if "agricultural produce sale" in low and ("weighment" in low or "gross value inr" in low):
        return "AGRICULTURAL_SALE_RECEIPT"
    if "agricultural income declaration" in low or "crop gross sales declared" in low:
        return "FARM_DECLARATION"
    if "wage payment voucher" in low:
        return "WAGE_VOUCHER"
    if "leave and licence agreement" in low or ("licensor" in low and "annual consideration" in low):
        return "RENT_AGREEMENT"
    if "residential rent receipt" in low:
        return "RENT_RECEIPT"
    if "tax invoice specimen" in low or "commercial invoice / bill specimen" in low:
        return "INVOICE_SPECIMEN"
    if "gst payment working receipt" in low:
        return "GST_PAYMENT_RECEIPT"
    if "vendor withholding remittance working" in low:
        return "VENDOR_TDS_REMITTANCE"
    if "opening capital and bank reconciliation" in low:
        return "OPENING_CAPITAL_RECORD"
    if "gst outward taxable supplies" in low or ("outward taxable" in low and "quarter" in low):
        return "GST_SUMMARY"
    if "unposted service invoice" in low or ("invoice reference" in low and "unpaid at year-end" in low):
        return "UNPOSTED_INVOICE"
    if "invoice ref" in low and "posted to books" in low:
        return "INVOICE_REGISTER"
    if "freelance consulting invoice register" in low or ("consulting" in low and "invoice" in low and "quarter" not in low):
        return "FREELANCE_INVOICES"
    if "sales excluding gst" in low or ("sales register" in low and "quarter" in low):
        return "SALES_REGISTER"
    if "expense category" in low or ("cost of goods sold" in low and "amount (inr)" in low and "turnover" not in low and "revenue" not in low):
        return "EXPENSE_LEDGER"
    if "credit (inr)" in low and "description" in low:
        return "BANK_TRANSACTIONS"
    if "bank receipts summary" in low or "annual bank credit summary" in low or "total bank credits" in low or ("total credits" in low and "savings interest" in low):
        return "BANK_RECEIPTS_SUMMARY"
    if "rental statement" in low or ("monthly rent" in low and "months let" in low):
        return "RENT_STATEMENT"
    if "municipal property tax" in low or "municipal tax payment" in low or "municipal tax paid by owner" in low:
        return "MUNICIPAL_TAX_RECEIPT"
    if "savings interest certificate" in low or "interest credited during fy" in low:
        return "INTEREST_CERTIFICATE"
    if "crop loan disbursement" in low or "loan disbursement confirmation" in low or "loan principal credited" in low:
        return "LOAN_CONFIRMATION"
    if "parent-to-child transfer confirmation" in low or "family support confirmation" in low or "sender relationship" in low:
        return "FAMILY_TRANSFER_CONFIRMATION"
    if "declaration" in low or "declared amount" in low:
        return "TAXPAYER_DECLARATION"

    cls_res = classify_document_content(full_text, headers=headers, filename=filename)
    if cls_res["document_type"] != "UNCLASSIFIED":
        return cls_res["subtype"]
    return "SUPPORTING_DOCUMENT"


def _extract_identity_metadata(full_text: str) -> Dict[str, Any]:
    meta: Dict[str, Any] = {}
    m_name = re.search(r"Taxpayer\s*:\s*([^\n|]+)", full_text, re.IGNORECASE)
    if m_name:
        meta["taxpayer_name"] = m_name.group(1).strip()
    m_case = re.search(r"Case\s*:\s*([A-Za-z0-9_\-]+)", full_text, re.IGNORECASE)
    if m_case:
        meta["case_ref"] = m_case.group(1).strip()
    m_fy = re.search(r"FY\s*(\d{4}-\d{2})", full_text, re.IGNORECASE)
    if m_fy:
        meta["financial_year"] = m_fy.group(1)
    m_ay = re.search(r"AY\s*(\d{4}-\d{2})", full_text, re.IGNORECASE)
    if m_ay:
        meta["assessment_year"] = m_ay.group(1)
    m_pan = re.search(r"(?:Synthetic\s*identity|PAN)\s*:\s*([A-Z0-9\-]+)", full_text, re.IGNORECASE)
    if m_pan:
        meta["taxpayer_id"] = m_pan.group(1).strip().upper()
    m_tan = re.search(r"Employer\s*TAN\s*:\s*([A-Z0-9\-]+)", full_text, re.IGNORECASE)
    if m_tan:
        meta["employer_tan"] = m_tan.group(1).strip().upper()
    return meta


def _detect_invoice_direction(full_text: str) -> str:
    """Determines invoice direction from internal Taxpayer vs Supplier vs Recipient headers (never filenames)."""
    low = (full_text or "").lower()
    m_tp = re.search(r"Taxpayer\s*:\s*([^\n|]+)", full_text or "", re.IGNORECASE)
    m_sup = re.search(r"(?:^|\n)Supplier\s*(?:\n|:)\s*([^\n]+)", full_text or "", re.IGNORECASE)
    m_rec = re.search(r"(?:^|\n)Recipient\s*(?:\n|:)\s*([^\n]+)", full_text or "", re.IGNORECASE)
    tp_tokens = {w.lower() for w in re.findall(r"[a-zA-Z]{3,}", m_tp.group(1)) if w.lower() not in ("pvt", "ltd", "demo", "example", "the", "and")} if m_tp else set()
    sup_tokens = {w.lower() for w in re.findall(r"[a-zA-Z]{3,}", m_sup.group(1))} if m_sup else set()
    rec_tokens = {w.lower() for w in re.findall(r"[a-zA-Z]{3,}", m_rec.group(1))} if m_rec else set()
    taxpayer_is_supplier = bool(tp_tokens and sup_tokens and (tp_tokens & sup_tokens))
    taxpayer_is_recipient = bool(tp_tokens and rec_tokens and (tp_tokens & rec_tokens)) and not taxpayer_is_supplier
    if taxpayer_is_recipient:
        if any(k in low for k in ("seed", "fertilizer", "cultivation", "farm input", "pesticide", "irrigation", "harvest")):
            return "FARM_EXPENSE_BILL"
        if any(k in low for k in ("software", "workstation", "hosting", "license", "training", "broadband", "courier", "internet")):
            return "EXPENSE_BILL"
        return "PURCHASE_INVOICE"
    if taxpayer_is_supplier:
        if any(k in low for k in ("consultancy", "technical", "freelance", "advisory")):
            return "PROFESSIONAL_FEE_INVOICE"
        return "SALES_INVOICE"
    return "INVOICE_SPECIMEN"


def _detect_header_column_map(headers: List[str]) -> Dict[str, int]:
    """Maps flexible spreadsheet or PDF register column headers to canonical invoice fields."""
    cmap: Dict[str, int] = {}
    for idx, raw_h in enumerate(headers):
        hl = re.sub(r"[^a-z0-9]+", " ", str(raw_h or "").lower()).strip()
        if not hl:
            continue
        if "supplier gstin" in hl or "seller gstin" in hl or "vendor gstin" in hl or hl == "supplier gst" or hl == "gstin of supplier":
            cmap.setdefault("supplier_gstin", idx)
        elif "customer gstin" in hl or "buyer gstin" in hl or "recipient gstin" in hl or hl == "gstin of buyer":
            cmap.setdefault("customer_gstin", idx)
        elif hl == "gstin" or "gstin" in hl:
            cmap.setdefault("supplier_gstin", idx)
        elif any(k in hl for k in ("invoice no", "invoice number", "inv no", "invoice ref", "bill no", "document no", "note no", "voucher no")) or hl == "invoice":
            cmap.setdefault("invoice_number", idx)
        elif any(k in hl for k in ("invoice date", "inv date", "bill date", "note date")) or hl == "date":
            cmap.setdefault("invoice_date", idx)
        elif "financial year" in hl or hl in ("fy", "f y"):
            cmap.setdefault("financial_year", idx)
        elif any(k in hl for k in ("transaction type", "doc type", "document type", "voucher type", "supply type")) or hl == "type":
            cmap.setdefault("transaction_type", idx)
        elif "taxable" in hl:
            cmap.setdefault("taxable_amount", idx)
        elif "cgst" in hl:
            cmap.setdefault("cgst", idx)
        elif "sgst" in hl or "utgst" in hl:
            cmap.setdefault("sgst", idx)
        elif "igst" in hl:
            cmap.setdefault("igst", idx)
        elif any(k in hl for k in ("invoice total", "total invoice", "grand total", "total value", "total amount", "gross value", "bill amount")) or hl == "total":
            cmap.setdefault("invoice_total", idx)
    return cmap


def _parse_rows_into_structured_financials(
    *,
    subtype: str,
    table_rows: List[Dict[str, Any]],
    full_text: str,
    filename: str,
    source_kind: str,
    headers: Optional[List[str]] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """
    Maps tabular rows & label/value rows generically into normalized canonical structures
    using exact Decimal math, preserving per-row citations & locations.
    """
    kv: Dict[str, Decimal] = {}
    kv_text: Dict[str, str] = {}
    line_items: List[Dict[str, Any]] = []
    citations: List[Dict[str, Any]] = []
    warnings: List[str] = []
    header_col_map: Dict[str, int] = _detect_header_column_map(headers or [])

    for row in table_rows:
        cells = [str(c or "").strip() for c in (row.get("cells") or [])]
        if not cells:
            continue
        loc = row.get("location") or ""
        page_num = int(row.get("page_number") or 1)
        bbox = row.get("bbox") or [0.0, 0.0, 0.0, 0.0]

        # Skip boilerplate headers/footers cleanly
        joined_low = " ".join(cells).lower()
        if (
            joined_low.startswith("synthetic test")
            or joined_low.startswith("ca bharat ai")
            or joined_low.startswith("taxpayer:")
            or joined_low.startswith("fy ")
            or joined_low.startswith("synthetic identity")
            or joined_low.startswith("synthetic demo only")
        ):
            continue

        # Handle 3-col Balance Sheet row (`Side`, `Particulars`, `Amount`) or 2-col (`Particulars`, `Amount`)
        if len(cells) >= 3 and subtype == "BALANCE_SHEET":
            side = cells[0].strip()
            part = cells[1].strip()
            amt_dec = parse_financial_decimal(cells[2])
            if amt_dec is not None and side.lower() not in ("side",):
                key_slug = re.sub(r"[^a-z0-9]+", "_", f"{side}_{part}".lower()).strip("_")
                kv[key_slug] = amt_dec
                line_items.append(
                    {
                        "side": side,
                        "label": part,
                        "amount": _dec_to_num(amt_dec),
                        "is_subtotal": _is_subtotal_label(part),
                        "location": loc,
                        "page_number": page_num,
                    }
                )
                citations.append(
                    SourceCitation(
                        field_name=key_slug,
                        page_number=page_num,
                        bounding_box=bbox,
                        raw_text=f"{side} | {part}: {cells[2]}" + (f" [{loc}]" if loc else ""),
                        evidence_score=1.0 if bbox != [0.0, 0.0, 0.0, 0.0] else 0.85,
                        evidence_status="COORDINATE_VERIFIED" if bbox != [0.0, 0.0, 0.0, 0.0] else "CELL_OR_ROW_VERIFIED",
                        document_name=filename,
                    ).model_dump()
                )
            continue

        # Multi-column ledger rows (Quarter | Amount paid | TDS OR Invoice | Date | Amount OR Date | Desc | Credit)
        if len(cells) >= 3:
            last_dec = parse_financial_decimal(cells[-1])
            mid_dec = parse_financial_decimal(cells[-2])
            first_low = cells[0].lower()
            detected_row_hdr = _detect_header_column_map(cells)
            if first_low in ("quarter", "invoice ref", "invoice", "date", "side", "particulars", "description", "expense category", "category", "information category") or (
                "invoice_number" in detected_row_hdr and ("taxable_amount" in detected_row_hdr or "invoice_total" in detected_row_hdr)
            ):
                if "invoice_number" in detected_row_hdr:
                    header_col_map = detected_row_hdr
                continue
            item_entry: Dict[str, Any] = {
                "label": cells[0],
                "columns": cells,
                "is_subtotal": _is_subtotal_label(cells[0]),
                "location": loc,
                "page_number": page_num,
            }
            if "invoice_number" in header_col_map and not item_entry["is_subtotal"]:
                def _cell_at(k: str) -> Optional[str]:
                    ci = header_col_map.get(k)
                    return cells[ci].strip() if (ci is not None and ci < len(cells) and cells[ci].strip()) else None

                inv_no = _cell_at("invoice_number")
                inv_dt = _cell_at("invoice_date")
                sup_g = _cell_at("supplier_gstin")
                cust_g = _cell_at("customer_gstin")
                tx_type = _cell_at("transaction_type")
                fy_cell = _cell_at("financial_year")
                tax_d = parse_financial_decimal(_cell_at("taxable_amount") or "")
                cgst_d = parse_financial_decimal(_cell_at("cgst") or "")
                sgst_d = parse_financial_decimal(_cell_at("sgst") or "")
                igst_d = parse_financial_decimal(_cell_at("igst") or "")
                tot_d = parse_financial_decimal(_cell_at("invoice_total") or "")
                if inv_no:
                    item_entry["invoice_number"] = inv_no
                    item_entry["invoice_ref"] = inv_no
                if inv_dt:
                    item_entry["invoice_date"] = inv_dt
                    item_entry["date"] = inv_dt
                if sup_g:
                    item_entry["supplier_gstin"] = sup_g.upper()
                if cust_g:
                    item_entry["customer_gstin"] = cust_g.upper()
                if tx_type:
                    item_entry["transaction_type"] = tx_type.upper()
                if fy_cell:
                    item_entry["financial_year"] = fy_cell
                if tax_d is not None:
                    item_entry["taxable_amount"] = _dec_to_num(tax_d)
                if cgst_d is not None:
                    item_entry["cgst"] = _dec_to_num(cgst_d)
                if sgst_d is not None:
                    item_entry["sgst"] = _dec_to_num(sgst_d)
                if igst_d is not None:
                    item_entry["igst"] = _dec_to_num(igst_d)
                if tot_d is not None:
                    item_entry["invoice_total"] = _dec_to_num(tot_d)
                    item_entry["amount"] = _dec_to_num(tot_d)
                elif tax_d is not None:
                    item_entry["amount"] = _dec_to_num(tax_d)
            if subtype == "INVOICE_REGISTER" and len(cells) >= 4:
                amt_d = parse_financial_decimal(cells[2])
                if amt_d is not None:
                    item_entry["invoice_ref"] = cells[0]
                    item_entry["period"] = cells[1]
                    item_entry["amount"] = _dec_to_num(amt_d)
                    item_entry["posted_to_books"] = cells[3].strip().lower() in ("yes", "true", "posted", "1")
                    line_items.append(item_entry)
                    citations.append(
                        SourceCitation(
                            field_name=f"invoice_{cells[0]}",
                            page_number=page_num,
                            bounding_box=bbox,
                            raw_text=f"{cells[0]} ({cells[1]}): {cells[2]} [Posted={cells[3]}]" + (f" [{loc}]" if loc else ""),
                            evidence_score=0.95,
                            evidence_status="CELL_OR_ROW_VERIFIED",
                            document_name=filename,
                        ).model_dump()
                    )
                continue
            if subtype in ("FORM_16_PART_A", "FORM_26AS", "CORRECTED_FORM_26AS") and mid_dec is not None and last_dec is not None:
                item_entry["quarter"] = cells[0]
                item_entry["amount_paid"] = _dec_to_num(mid_dec)
                item_entry["tds"] = _dec_to_num(last_dec)
                line_items.append(item_entry)
                citations.append(
                    SourceCitation(
                        field_name=f"tds_{cells[0].lower()}",
                        page_number=page_num,
                        bounding_box=bbox,
                        raw_text=f"{cells[0]}: Paid={cells[1]}, TDS={cells[2]}",
                        evidence_score=1.0 if bbox != [0.0, 0.0, 0.0, 0.0] else 0.85,
                        evidence_status="COORDINATE_VERIFIED" if bbox != [0.0, 0.0, 0.0, 0.0] else "TEXT_MATCH_ONLY",
                        document_name=filename,
                    ).model_dump()
                )
                continue
            if last_dec is not None:
                found_date = next((c for c in cells if re.match(r"^\d{4}-\d{2}-\d{2}$", c)), None)
                item_entry["date"] = found_date
                item_entry["description"] = " | ".join(cells[1:-1]) if len(cells) > 2 else cells[0]
                item_entry["amount"] = _dec_to_num(last_dec)
                line_items.append(item_entry)
                citations.append(
                    SourceCitation(
                        field_name=re.sub(r"[^a-z0-9]+", "_", f"{cells[0]}_{item_entry['description']}".lower()).strip("_")[:48],
                        page_number=page_num,
                        bounding_box=bbox,
                        raw_text=" | ".join(cells) + (f" [{loc}]" if loc else ""),
                        evidence_score=1.0 if bbox != [0.0, 0.0, 0.0, 0.0] else 0.85,
                        evidence_status="COORDINATE_VERIFIED" if bbox != [0.0, 0.0, 0.0, 0.0] else "CELL_OR_ROW_VERIFIED",
                        document_name=filename,
                    ).model_dump()
                )
            continue

        # 2-column Key / Value rows
        if len(cells) == 2:
            label, val_raw = cells[0], cells[1]
            if label.lower() in (
                "particulars",
                "description",
                "information category",
                "category",
                "quarter",
                "expense category",
            ):
                continue
            amt_dec = parse_financial_decimal(val_raw)
            key_slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
            if amt_dec is not None:
                kv[key_slug] = amt_dec
                line_items.append(
                    {
                        "label": label,
                        "amount": _dec_to_num(amt_dec),
                        "is_subtotal": _is_subtotal_label(label),
                        "location": loc,
                        "page_number": page_num,
                    }
                )
            else:
                kv_text[key_slug] = val_raw
                line_items.append(
                    {
                        "label": label,
                        "text_value": val_raw,
                        "is_subtotal": False,
                        "location": loc,
                        "page_number": page_num,
                    }
                )
            citations.append(
                SourceCitation(
                    field_name=key_slug,
                    page_number=page_num,
                    bounding_box=bbox,
                    raw_text=f"{label}: {val_raw}" + (f" [{loc}]" if loc else ""),
                    evidence_score=1.0 if bbox != [0.0, 0.0, 0.0, 0.0] else 0.85,
                    evidence_status="COORDINATE_VERIFIED" if bbox != [0.0, 0.0, 0.0, 0.0] else "CELL_OR_ROW_VERIFIED",
                    document_name=filename,
                ).model_dump()
            )

    # Compute normalized financials strictly using Decimal from parsed data
    norm: Dict[str, Any] = {
        "document_subtype": subtype,
        "extraction_method": source_kind,
        "is_corrected_statement": subtype == "CORRECTED_FORM_26AS",
        "is_overlapping_summary": subtype == "TIS",
    }

    if subtype == "FORM_16_PART_B":
        basic = kv.get("basic_salary")
        hra = kv.get("house_rent_allowance_gross") or kv.get("house_rent_allowance")
        other_all = kv.get("other_allowance")
        stated_gross = kv.get("gross_salary")
        exempt = kv.get("exempt_allowances_claimed")
        prof_tax = kv.get("professional_tax_claimed")
        comp_sum = sum((v for v in (basic, hra, other_all) if v is not None), Decimal("0"))
        eff_gross = stated_gross if stated_gross is not None else (comp_sum if comp_sum > 0 else None)
        if stated_gross is not None and (basic is not None or hra is not None or other_all is not None):
            if comp_sum != stated_gross:
                warnings.append(
                    f"Salary component sum ({comp_sum}) differs from stated Gross Salary ({stated_gross})."
                )
        norm.update(
            {
                "basic_salary": _dec_to_num(basic),
                "hra_received": _dec_to_num(hra),
                "other_allowance": _dec_to_num(other_all),
                "gross_salary": _dec_to_num(eff_gross),
                "computed_gross_salary": _dec_to_num(comp_sum) if comp_sum > 0 else _dec_to_num(eff_gross),
                "exempt_allowances": _dec_to_num(exempt),
                "professional_tax": _dec_to_num(prof_tax),
            }
        )
    elif subtype in ("FORM_16_PART_A", "FORM_26AS", "CORRECTED_FORM_26AS"):
        q_rows = [r for r in line_items if not r.get("is_subtotal") and r.get("tds") is not None]
        tot_rows = [r for r in line_items if r.get("is_subtotal") and r.get("tds") is not None]
        sum_paid = sum((Decimal(str(r["amount_paid"])) for r in q_rows if r.get("amount_paid") is not None), Decimal("0"))
        sum_tds = sum((Decimal(str(r["tds"])) for r in q_rows), Decimal("0"))
        stated_paid = Decimal(str(tot_rows[0]["amount_paid"])) if tot_rows and tot_rows[0].get("amount_paid") is not None else None
        stated_tds = Decimal(str(tot_rows[0]["tds"])) if tot_rows else None
        if stated_tds is not None and q_rows and sum_tds != stated_tds:
            warnings.append(f"Quarterly TDS sum ({sum_tds}) differs from stated total ({stated_tds}).")
        eff_paid = stated_paid if stated_paid is not None else (sum_paid if q_rows else None)
        eff_tds = stated_tds if stated_tds is not None else (sum_tds if q_rows else None)
        if eff_paid is None and eff_tds is None and full_text:
            inline_m = re.search(
                r"\b192\b[^\n\d]*?(?:Salary|Credited|Paid)[^\n\d]*?(?:Rs\.?|INR)?\s*([\d,]+(?:\.\d+)?)\s*(?:TDS|Tax\s*Deducted)[^\n\d]*?(?:Rs\.?|INR)?\s*([\d,]+(?:\.\d+)?)",
                full_text,
                re.IGNORECASE,
            )
            if inline_m:
                eff_paid = _to_decimal(inline_m.group(1))
                eff_tds = _to_decimal(inline_m.group(2))
        norm.update(
            {
                "quarters": q_rows,
                "total_amount_paid": _dec_to_num(eff_paid),
                "total_tds": _dec_to_num(eff_tds),
                "computed_tds": _dec_to_num(sum_tds) if q_rows else _dec_to_num(eff_tds),
            }
        )
    elif subtype in ("AIS", "TIS"):
        if "salary" in kv:
            norm["salary"] = _dec_to_num(kv["salary"])
        if "savings_bank_interest" in kv:
            norm["savings_interest"] = _dec_to_num(kv["savings_bank_interest"])
        if "rental_receipts" in kv:
            norm["rental_receipts"] = _dec_to_num(kv["rental_receipts"])
        if "dividend" in kv or "dividend_income" in kv:
            norm["dividend_income"] = _dec_to_num(kv.get("dividend") or kv.get("dividend_income"))
    elif subtype == "PROFIT_LOSS":
        rev = (
            kv.get("sales_turnover")
            or kv.get("revenue_excluding_gst")
            or kv.get("revenue_from_operations")
            or kv.get("net_sales_exclusive_of_gst")
            or kv.get("revenue")
        )
        stated_exp = kv.get("total_expenses") or kv.get("total_expense")
        stated_profit = kv.get("net_book_profit") or kv.get("profit_before_tax") or kv.get("book_profit")
        exp_items: Dict[str, float] = {}
        comp_exp_sum = Decimal("0")
        non_exp_prefixes = (
            "sales turnover",
            "revenue excluding gst",
            "revenue from operations",
            "total revenue",
            "net sales",
            "opening stock",
            "closing stock",
            "cost of goods sold",
            "gross profit",
            "book profit",
            "net book profit",
            "profit before tax",
            "total expense",
            "total expenses",
        )
        for r in line_items:
            if r.get("is_subtotal"):
                continue
            lbl = (r.get("label") or "").strip()
            low = lbl.lower()
            if any(k in low for k in non_exp_prefixes):
                continue
            amt_v = r.get("amount")
            if amt_v is not None:
                exp_items[lbl] = amt_v
                comp_exp_sum += Decimal(str(amt_v))
        eff_exp = stated_exp if stated_exp is not None else (comp_exp_sum if exp_items else None)
        comp_profit = (rev - eff_exp) if (rev is not None and eff_exp is not None) else None
        if stated_exp is not None and exp_items and comp_exp_sum != stated_exp:
            warnings.append(f"P&L expense line sum ({comp_exp_sum}) differs from stated total expenses ({stated_exp}).")
        if stated_profit is not None and comp_profit is not None and comp_profit != stated_profit:
            warnings.append(f"Derived P&L profit ({comp_profit}) differs from stated profit ({stated_profit}).")
        norm.update(
            {
                "revenue": _dec_to_num(rev),
                "purchases": _dec_to_num(kv.get("purchases")),
                "wages": _dec_to_num(kv.get("wages")),
                "total_expenses": _dec_to_num(eff_exp),
                "computed_expenses": _dec_to_num(comp_exp_sum) if exp_items else _dec_to_num(eff_exp),
                "book_profit": _dec_to_num(stated_profit if stated_profit is not None else comp_profit),
                "computed_book_profit": _dec_to_num(comp_profit),
                "expense_breakdown": exp_items,
            }
        )
    elif subtype == "BALANCE_SHEET":
        asset_items = [r for r in line_items if str(r.get("side", "")).lower().startswith("asset") and not r.get("is_subtotal")]
        liab_items = [r for r in line_items if str(r.get("side", "")).lower().startswith("liab") and not r.get("is_subtotal")]
        comp_assets = sum((Decimal(str(r["amount"])) for r in asset_items if r.get("amount") is not None), Decimal("0"))
        comp_liab = sum((Decimal(str(r["amount"])) for r in liab_items if r.get("amount") is not None), Decimal("0"))
        stated_assets = kv.get("assets_total") or kv.get("total_assets")
        stated_liab = kv.get("liabilities_equity_total") or kv.get("total_equity_and_liabilities")
        eff_assets = stated_assets if stated_assets is not None else (comp_assets if asset_items else None)
        eff_liab = stated_liab if stated_liab is not None else (comp_liab if liab_items else None)
        diff = (eff_assets - eff_liab) if (eff_assets is not None and eff_liab is not None) else None
        if diff is not None and diff != Decimal("0"):
            warnings.append(f"Balance sheet out of balance by INR {diff}.")
        payables_val = kv.get("liabilities_equity_payables")
        if payables_val is None and (kv.get("gst_payable") is not None or kv.get("vendor_tds_payable") is not None):
            payables_val = (kv.get("gst_payable") or Decimal("0")) + (kv.get("vendor_tds_payable") or Decimal("0"))
        norm.update(
            {
                "fixed_assets": _dec_to_num(kv.get("assets_fixed_assets_net") or kv.get("assets_fixed_assets") or kv.get("fixed_assets")),
                "receivables": _dec_to_num(kv.get("assets_receivables") or kv.get("trade_receivables")),
                "tds_receivable": _dec_to_num(kv.get("customer_tds_receivable")),
                "bank_balance": _dec_to_num(kv.get("assets_bank") or kv.get("bank_balance")),
                "total_assets": _dec_to_num(eff_assets),
                "share_capital": _dec_to_num(kv.get("liabilities_equity_share_capital") or kv.get("opening_paid_up_capital_fixture") or kv.get("opening_paid_up_capital")),
                "borrowings": _dec_to_num(kv.get("liabilities_equity_borrowings") or kv.get("borrowings")),
                "payables": _dec_to_num(payables_val),
                "gst_payable": _dec_to_num(kv.get("gst_payable")),
                "vendor_tds_payable": _dec_to_num(kv.get("vendor_tds_payable")),
                "current_year_pbt": _dec_to_num(kv.get("liabilities_equity_current_year_profit_before_tax") or kv.get("current_year_pre_tax_profit")),
                "total_liabilities_and_equity": _dec_to_num(eff_liab),
                "balance_sheet_difference": _dec_to_num(diff),
            }
        )
    elif subtype == "GST_SUMMARY":
        q_rows = [r for r in line_items if not r.get("is_subtotal") and r.get("amount") is not None]
        comp_sum = sum((Decimal(str(r["amount"])) for r in q_rows), Decimal("0"))
        stated_tot = kv.get("total")
        if stated_tot is not None and q_rows and comp_sum != stated_tot:
            warnings.append(f"Quarterly GST supplies sum ({comp_sum}) differs from stated total ({stated_tot}).")
        norm.update(
            {
                "gst_taxable_supplies": _dec_to_num(stated_tot if stated_tot is not None else (comp_sum if q_rows else None)),
                "computed_gst_supplies": _dec_to_num(comp_sum) if q_rows else _dec_to_num(stated_tot),
                "quarters": q_rows,
            }
        )
    elif subtype == "INVOICE_REGISTER":
        inv_rows = [r for r in line_items if r.get("invoice_ref")]
        tot_inv = sum((Decimal(str(r["amount"])) for r in inv_rows if r.get("amount") is not None), Decimal("0"))
        posted_inv = sum((Decimal(str(r["amount"])) for r in inv_rows if r.get("posted_to_books") and r.get("amount") is not None), Decimal("0"))
        unposted = [r for r in inv_rows if not r.get("posted_to_books")]
        unposted_tot = sum((Decimal(str(r["amount"])) for r in unposted if r.get("amount") is not None), Decimal("0"))
        norm.update(
            {
                "invoice_total": _dec_to_num(tot_inv),
                "posted_invoice_total": _dec_to_num(posted_inv),
                "unposted_invoice_total": _dec_to_num(unposted_tot),
                "unposted_invoices": unposted,
                "invoice_count": len(inv_rows),
            }
        )
    elif subtype == "SALES_REGISTER":
        data_rows = [r for r in line_items if not r.get("is_subtotal") and r.get("amount") is not None]
        tot_sales = sum((Decimal(str(r["amount"])) for r in data_rows), Decimal("0"))
        norm.update({"sales_turnover": _dec_to_num(tot_sales), "rows": data_rows})
    elif subtype == "EXPENSE_LEDGER":
        data_rows = [r for r in line_items if not r.get("is_subtotal") and r.get("amount") is not None]
        tot_exp = sum((Decimal(str(r["amount"])) for r in data_rows), Decimal("0"))
        norm.update(
            {
                "total_expenses": _dec_to_num(tot_exp),
                "expense_breakdown": {r["label"]: r["amount"] for r in data_rows},
            }
        )
    elif subtype == "BANK_RECEIPTS_SUMMARY":
        sales_dep = kv.get("deposited_cash_and_digital_sales") or kv.get("professional_receipts")
        loan_amt = kv.get("business_loan_credit") or kv.get("loan_principal_credited")
        fam_amt = kv.get("family_support_transfer")
        int_amt = kv.get("savings_interest_credit") or kv.get("savings_interest")
        stated_tot = kv.get("total_bank_credits") or kv.get("total_credits")
        data_rows = [r for r in line_items if not r.get("is_subtotal") and r.get("amount") is not None]
        comp_tot = sum((Decimal(str(r["amount"])) for r in data_rows), Decimal("0"))
        if stated_tot is not None and data_rows and comp_tot != stated_tot:
            warnings.append(f"Bank credit breakdown sum ({comp_tot}) differs from stated total ({stated_tot}).")
        norm.update(
            {
                "total_bank_credits": _dec_to_num(stated_tot if stated_tot is not None else comp_tot),
                "deposited_sales": _dec_to_num(kv.get("deposited_cash_and_digital_sales")),
                "professional_receipts": _dec_to_num(kv.get("professional_receipts")),
                "loan_receipts": _dec_to_num(loan_amt),
                "family_support_transfer": _dec_to_num(fam_amt),
                "savings_interest": _dec_to_num(int_amt),
            }
        )
    elif subtype == "BANK_TRANSACTIONS":
        tot = Decimal("0")
        prof = Decimal("0")
        fam = Decimal("0")
        intr = Decimal("0")
        loan = Decimal("0")
        other_unc = Decimal("0")
        for r in line_items:
            if r.get("is_subtotal") or r.get("amount") is None:
                continue
            amt_d = Decimal(str(r["amount"]))
            tot += amt_d
            desc = str(r.get("description") or r.get("label") or "").lower()
            if "interest" in desc:
                intr += amt_d
                r["classification"] = "SAVINGS_INTEREST"
            elif "family" in desc or "father" in desc or "mother" in desc or "gift" in desc:
                fam += amt_d
                r["classification"] = "FAMILY_SUPPORT_TRANSFER"
            elif "loan" in desc:
                loan += amt_d
                r["classification"] = "LOAN_RECEIPT"
            elif "client" in desc or "consult" in desc or "fee" in desc or "sale" in desc or "receipt" in desc:
                prof += amt_d
                r["classification"] = "PROFESSIONAL_OR_BUSINESS_RECEIPT"
            else:
                other_unc += amt_d
                r["classification"] = "REQUIRES_CLASSIFICATION"
        norm.update(
            {
                "total_bank_credits": _dec_to_num(tot),
                "professional_receipts": _dec_to_num(prof) if prof > 0 else None,
                "family_support_transfer": _dec_to_num(fam) if fam > 0 else None,
                "savings_interest": _dec_to_num(intr) if intr > 0 else None,
                "loan_receipts": _dec_to_num(loan) if loan > 0 else None,
                "unclassified_credits": _dec_to_num(other_unc) if other_unc > 0 else None,
            }
        )
    elif subtype == "RENT_STATEMENT":
        norm.update(
            {
                "monthly_rent": _dec_to_num(kv.get("monthly_rent")),
                "months_let": _dec_to_num(kv.get("months_let")),
                "annual_gross_rent": _dec_to_num(kv.get("annual_gross_rent")),
            }
        )
    elif subtype == "RENT_RECEIPT":
        amt = kv.get("amount_inr") or kv.get("amount")
        norm.update(
            {
                "reference": kv_text.get("reference"),
                "receipt_date": kv_text.get("date"),
                "monthly_rent": _dec_to_num(amt),
                "receipt_amount": _dec_to_num(amt),
            }
        )
    elif subtype == "RENT_AGREEMENT":
        m_mon = re.search(r"Monthly\s*licence\s*fee\s*INR\s*([0-9,]+(?:\.\d+)?)", full_text, re.IGNORECASE)
        m_ann = re.search(r"Annual\s*consideration\s*INR\s*([0-9,]+(?:\.\d+)?)", full_text, re.IGNORECASE)
        mon_d = parse_financial_decimal(m_mon.group(1)) if m_mon else None
        ann_d = parse_financial_decimal(m_ann.group(1)) if m_ann else None
        norm.update(
            {
                "monthly_rent": _dec_to_num(mon_d),
                "annual_gross_rent": _dec_to_num(ann_d),
                "security_deposit": 0.0 if "no security deposit" in full_text.lower() else None,
            }
        )
    elif subtype == "MUNICIPAL_TAX_RECEIPT":
        norm["municipal_tax_paid"] = _dec_to_num(
            kv.get("municipal_tax_paid_by_owner") or kv.get("amount_inr") or next(iter(kv.values()), None)
        )
    elif subtype == "INTEREST_CERTIFICATE":
        norm["savings_interest"] = _dec_to_num(
            kv.get("interest_credited_during_fy") or kv.get("amount_inr") or next(iter(kv.values()), None)
        )
    elif subtype == "LOAN_CONFIRMATION":
        norm["loan_principal_credited"] = _dec_to_num(
            kv.get("loan_principal_credited") or kv.get("amount_inr") or next(iter(kv.values()), None)
        )
    elif subtype == "FAMILY_TRANSFER_CONFIRMATION":
        norm.update(
            {
                "family_transfer_amount": _dec_to_num(kv.get("amount_inr") or kv.get("amount")),
                "sender_relationship": kv_text.get("sender_relationship") or kv_text.get("counterparty"),
                "transfer_purpose": kv_text.get("purpose") or kv_text.get("narration_purpose"),
            }
        )
    elif subtype == "WAGE_VOUCHER":
        norm.update(
            {
                "reference": kv_text.get("reference"),
                "payment_date": kv_text.get("date"),
                "wage_amount": _dec_to_num(kv.get("amount_inr") or kv.get("amount")),
            }
        )
    elif subtype == "VENDOR_TDS_REMITTANCE":
        norm.update(
            {
                "reference": kv_text.get("reference"),
                "payment_date": kv_text.get("date"),
                "tds_remitted_amount": _dec_to_num(kv.get("amount_inr") or kv.get("amount")),
            }
        )
    elif subtype == "GST_PAYMENT_RECEIPT":
        norm.update(
            {
                "reference": kv_text.get("reference"),
                "payment_date": kv_text.get("date"),
                "gst_paid_amount": _dec_to_num(kv.get("amount_inr") or kv.get("amount")),
            }
        )
    elif subtype == "OPENING_CAPITAL_RECORD":
        norm.update(
            {
                "opening_capital": _dec_to_num(kv.get("opening_paid_up_capital") or kv.get("opening_capital") or kv.get("amount_inr")),
                "opening_bank_balance": _dec_to_num(kv.get("opening_bank_balance") or kv.get("bank_balance")),
            }
        )
    elif subtype == "AGRICULTURAL_LAND_RECORD":
        m_ha = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*hectare", full_text, re.IGNORECASE)
        crop_rows = [
            {"season": (r.get("columns") or [""])[0], "crop": (r.get("columns") or ["", ""])[1], "area_hectares": r.get("amount")}
            for r in line_items
            if r.get("columns") and len(r.get("columns") or []) >= 3
        ]
        norm.update(
            {
                "survey_gat_ref": kv_text.get("survey_gat_reference"),
                "recorded_holder": kv_text.get("recorded_holder"),
                "holding_hectares": float(m_ha.group(1)) if m_ha else None,
                "tenure": kv_text.get("tenure"),
                "crop_year": kv_text.get("crop_year"),
                "crops": crop_rows,
            }
        )
    elif subtype == "AGRICULTURAL_SALE_RECEIPT":
        gross_v = kv.get("gross_value_inr") or kv.get("total_buyer_settlement")
        if gross_v is None:
            for r in line_items:
                cols = r.get("columns") or []
                if len(cols) >= 4 and r.get("amount"):
                    cand_v = parse_financial_decimal(str(cols[-1]))
                    if cand_v is not None and cand_v > Decimal("0"):
                        gross_v = cand_v
                        break
        if gross_v is None:
            m_gross = re.search(r"([0-9][0-9,]*(?:\.\d+)?)\s*$", "\n".join(ln for ln in full_text.splitlines() if "Soybean" in ln or "Wheat" in ln), re.MULTILINE)
            if m_gross:
                gross_v = parse_financial_decimal(m_gross.group(1))
        mkt_chg = kv.get("seller_market_commission_charges") or Decimal("0")
        net_pay = kv.get("net_amount_payable_to_farmer") or kv.get("net_amount_payable") or kv.get("net_amount_paid") or ((gross_v - mkt_chg) if gross_v is not None else None)
        if gross_v is None and net_pay is not None:
            gross_v = net_pay + mkt_chg
        norm.update(
            {
                "receipt_reference": kv_text.get("receipt_reference"),
                "sale_date": kv_text.get("date_of_sale"),
                "produce": kv_text.get("produce_and_grade"),
                "gross_sale_value": _dec_to_num(gross_v),
                "market_charges": _dec_to_num(mkt_chg),
                "net_sale_proceeds": _dec_to_num(net_pay),
            }
        )
    elif subtype == "FARM_DECLARATION":
        norm.update(
            {
                "own_cultivation": kv_text.get("own_cultivation"),
                "declared_crop_gross_sales": _dec_to_num(kv.get("crop_gross_sales_declared")),
                "declared_market_charges": _dec_to_num(kv.get("market_charges_declared")),
                "declared_cultivation_expense": _dec_to_num(kv.get("cultivation_expense")),
                "declared_interest": _dec_to_num(kv.get("savings_interest")),
            }
        )
    elif subtype == "INVOICE_SPECIMEN":
        cls_sub = _detect_invoice_direction(full_text)
        norm["document_subtype"] = cls_sub
        taxable_v = kv.get("taxable_amount")
        cgst_v = kv.get("cgst_9") or kv.get("cgst_0") or kv.get("cgst")
        sgst_v = kv.get("sgst_9") or kv.get("sgst_0") or kv.get("sgst")
        tot_v = kv.get("invoice_total")
        tds_v = kv.get("tds_withheld_separately")
        net_v = kv.get("net_settlement_receivable")
        norm.update(
            {
                "invoice_direction_type": cls_sub,
                "invoice_number": kv_text.get("invoice_number"),
                "invoice_date": kv_text.get("invoice_date"),
                "supplier": kv_text.get("supplier"),
                "recipient": kv_text.get("recipient"),
                "taxable_amount": _dec_to_num(taxable_v),
                "cgst": _dec_to_num(cgst_v),
                "sgst": _dec_to_num(sgst_v),
                "invoice_total": _dec_to_num(tot_v),
                "tds_withheld": _dec_to_num(tds_v),
                "net_settlement": _dec_to_num(net_v),
                "bank_reference": kv_text.get("bank_reference"),
            }
        )
    elif subtype == "UNPOSTED_INVOICE":
        norm.update(
            {
                "invoice_reference": kv_text.get("invoice_reference"),
                "invoice_date": kv_text.get("invoice_date"),
                "taxable_amount_excl_gst": _dec_to_num(kv.get("taxable_amount_excluding_gst") or next(iter(kv.values()), None)),
                "payment_status": kv_text.get("payment_status"),
            }
        )
    elif subtype == "FREELANCE_INVOICES":
        data_rows = [r for r in line_items if not r.get("is_subtotal") and r.get("amount") is not None]
        comp_tot = sum((Decimal(str(r["amount"])) for r in data_rows), Decimal("0"))
        stated_tot = kv.get("total")
        if stated_tot is not None and data_rows and comp_tot != stated_tot:
            warnings.append(f"Freelance invoice row sum ({comp_tot}) differs from stated total ({stated_tot}).")
        norm.update(
            {
                "invoice_total": _dec_to_num(stated_tot if stated_tot is not None else comp_tot),
                "computed_invoice_total": _dec_to_num(comp_tot),
                "invoices": data_rows,
            }
        )
    elif subtype == "TAXPAYER_DECLARATION":
        norm.update(
            {
                "declared_gross_rent": _dec_to_num(kv.get("annual_gross_rent") or kv.get("residential_rent_declared")),
                "declared_interest": _dec_to_num(kv.get("savings_bank_interest") or kv.get("bank_interest") or kv.get("declared_savings_interest") or kv.get("savings_interest")),
                "declared_consulting_receipts": _dec_to_num(kv.get("consulting_receipts") or kv.get("declared_gross_fees")),
                "declared_expenses": _dec_to_num(kv.get("professional_expenses")),
            }
        )

    return norm, line_items, citations, warnings


def _compute_ledger_fingerprint(line_items: List[Dict[str, Any]], subtype: str) -> Optional[str]:
    """Produces a format-independent SHA-256 fingerprint over non-subtotal normalized ledger rows (CSV == XLSX)."""
    canonical_rows = []
    for item in line_items:
        if item.get("is_subtotal"):
            continue
        amt = item.get("amount")
        lbl = (item.get("label") or item.get("description") or "").strip().lower()
        if amt is None and not lbl:
            continue
        canonical_rows.append((lbl, f"{Decimal(str(amt)):.2f}" if amt is not None else ""))
    if not canonical_rows:
        return None
    canonical_rows.sort()
    payload = f"{subtype}:" + "|".join(f"{l}={a}" for l, a in canonical_rows)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class StructuredDocumentExtractor:
    """Real multi-format financial extractor across PDF, XLSX, CSV, and OCR image fallback."""

    @classmethod
    def extract_pdf(
        cls,
        file_path: str,
        filename: str,
        passwords: Optional[List[str]] = None,
        manual_document_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        doc = fitz.open(file_path)
        if doc.needs_pass:
            unlocked = any(pwd and doc.authenticate(str(pwd)) for pwd in (passwords or []))
            if not unlocked:
                doc.close()
                raise ValueError("PDF is password-protected; provide client PAN / DOB to unlock.")

        page_count = len(doc)
        pages_text: List[Tuple[int, str]] = []
        all_table_rows: List[Dict[str, Any]] = []
        ocr_used = False

        try:
            for p_idx in range(page_count):
                p_text = doc[p_idx].get_text("text") or ""
                pages_text.append((p_idx + 1, p_text))

            total_chars = sum(len(t.strip()) for _, t in pages_text)
            if total_chars < 15:
                ocr_pages, ocr_ok = _try_ocr_pdf_pages(doc)
                if ocr_ok and sum(len(t.strip()) for _, t in ocr_pages) >= 15:
                    pages_text = ocr_pages
                    ocr_used = True
                else:
                    from .local_ocr import get_ocr_status
                    ocr_st = get_ocr_status()
                    return {
                        "extraction_supported": False,
                        "manual_review_required": True,
                        "page_count": page_count,
                        "extraction_engine": "SCAN_MANUAL_REVIEW_REQUIRED",
                        "extracted_data": {
                            "_extraction_notice": (
                                f"Scanned or image-only PDF ('{filename}') has no extractable text layer"
                                + (
                                    " (no local OCR engine available)."
                                    if not ocr_st["available"]
                                    else f" ({ocr_st['active_engine']} returned insufficient readable text)."
                                )
                                + " Genuine manual CA entry is required."
                            ),
                            "extraction_supported": False,
                            "manual_review_required": True,
                        },
                        "citations": [],
                        "evidence_score": None,
                    }

            if not ocr_used:
                for p_idx in range(page_count):
                    word_rows = _cluster_words_into_table_rows(doc[p_idx])
                    for wr in word_rows:
                        all_table_rows.append(
                            {
                                "cells": wr["texts"],
                                "page_number": p_idx + 1,
                                "bbox": wr["bbox"],
                                "location": f"page {p_idx + 1}",
                            }
                        )
            else:
                for p_num, p_text in pages_text:
                    for l_idx, line in enumerate(p_text.splitlines(), start=1):
                        parts = [s.strip() for s in re.split(r"\s{2,}|\t+", line) if s.strip()]
                        if parts:
                            all_table_rows.append(
                                {
                                    "cells": parts,
                                    "page_number": p_num,
                                    "bbox": [0.0, 0.0, 0.0, 0.0],
                                    "location": f"page {p_num} (OCR line {l_idx})",
                                }
                            )
        finally:
            doc.close()

        full_text = "\n".join(t for _, t in pages_text)
        from .doc_classifier import classify_document_content
        from .bank_payroll_parser import BankAndPayrollExtractor
        from .evidence_builder import build_evidence_from_citations

        cls_info = classify_document_content(full_text, filename=filename, manual_document_type=manual_document_type)
        # Preserve legacy tabular subtypes when content explicitly matches Balance Sheet / P&L / Invoice / Rent / Loan
        legacy_subtype = _detect_doc_subtype(full_text, [], filename)
        if legacy_subtype not in (
            "SUPPORTING_DOCUMENT",
            "SUPPORTING_CERTIFICATE",
            "PAYROLL_TDS_RECONCILIATION_NOTE",
            "BANK_STATEMENT",
            "SALARY_SLIP",
            "GPF_STATEMENT",
            "BANK_INTEREST_CERTIFICATE",
            "FIXED_DEPOSIT_ADVICE",
        ):
            bank_payroll_res = None
        else:
            bank_payroll_res = BankAndPayrollExtractor.extract(
                pdf_path=file_path,
                filename=filename,
                doc_type=cls_info["document_type"],
                passwords=passwords,
            )
        if bank_payroll_res is not None:
            bank_payroll_res["extracted_data"]["classification"] = cls_info
            return bank_payroll_res

        subtype = legacy_subtype
        meta = _extract_identity_metadata(full_text)
        source_kind = "OCR_LOCAL" if ocr_used else "PYMUPDF_PDFPLUMBER_COORDINATES"
        norm, line_items, citations, warnings = _parse_rows_into_structured_financials(
            subtype=subtype,
            table_rows=all_table_rows,
            full_text=full_text,
            filename=filename,
            source_kind=source_kind,
        )
        fingerprint = _compute_ledger_fingerprint(line_items, subtype)
        field_evidence = build_evidence_from_citations(citations, filename=filename, extraction_method=source_kind)

        resolved_subtype = (norm.get("document_subtype") or subtype) if subtype == "INVOICE_SPECIMEN" else subtype
        extracted_data: Dict[str, Any] = {
            "file_name": filename,
            "extraction_supported": True,
            "document_subtype": resolved_subtype,
            "classification": cls_info,
            "identity_metadata": meta,
            "normalized_financials": norm,
            "line_items": line_items,
            "ledger_fingerprint": fingerprint,
            "warnings": warnings,
            "field_evidence": field_evidence,
            **{k: v for k, v in norm.items() if k not in ("document_subtype", "extraction_method") and v is not None},
        }
        if subtype == "FORM_16_PART_B":
            extracted_data["part_b"] = {
                "salary_us_17_1": norm.get("basic_salary") or 0.0,
                "perquisites_us_17_2": 0.0,
                "profits_in_lieu_us_17_3": 0.0,
                "gross_salary": norm.get("gross_salary") or 0.0,
                "hra_us_10_13a": norm.get("hra_received") or 0.0,
                "total_exempt_allowances": norm.get("exempt_allowances") or 0.0,
                "professional_tax_us_16iii": norm.get("professional_tax") or 0.0,
                "standard_deduction_us_16ia": 75000.0,
            }
        elif subtype == "FORM_16_PART_A":
            extracted_data["part_a"] = {
                "employer_tan": meta.get("employer_tan") or "UNKNOWN_TAN",
                "total_tax_deducted": norm.get("total_tds") or 0.0,
                "total_tax_deposited": norm.get("total_tds") or 0.0,
                "total_amount_paid": norm.get("total_amount_paid") or 0.0,
                "quarters": norm.get("quarters") or [],
            }
        elif subtype in ("FORM_26AS", "CORRECTED_FORM_26AS"):
            tot_paid = norm.get("total_amount_paid")
            tot_tds = norm.get("total_tds")
            if tot_paid is not None or tot_tds is not None:
                extracted_data["tds_salary_part_a"] = [
                    {
                        "deductor_name": "Employer / Deductor (Form 26AS)",
                        "deductor_tan": meta.get("employer_tan") or "UNKNOWN",
                        "section": "192",
                        "total_amount_credited": tot_paid if tot_paid is not None else 0.0,
                        "total_tax_deducted": tot_tds if tot_tds is not None else 0.0,
                        "total_tax_deposited": tot_tds if tot_tds is not None else 0.0,
                    }
                ]
                extracted_data["total_tds_credit_claimed"] = tot_tds if tot_tds is not None else 0.0
        elif subtype in ("AIS", "TIS"):
            ais_items = []
            if norm.get("salary") is not None:
                ais_items.append(
                    {
                        "info_code": "TDS-192",
                        "category": "Salary",
                        "description": "Salary income reported in AIS/TIS",
                        "source_reporting_entity": "Employer",
                        "gross_amount": norm["salary"],
                        "taxable_amount": norm["salary"],
                        "tax_deducted": 0.0,
                    }
                )
            if norm.get("savings_interest") is not None:
                ais_items.append(
                    {
                        "info_code": "INT-SAV",
                        "category": "Savings Interest",
                        "description": "Savings bank interest reported in AIS",
                        "source_reporting_entity": "Bank",
                        "gross_amount": norm["savings_interest"],
                        "taxable_amount": norm["savings_interest"],
                        "tax_deducted": 0.0,
                    }
                )
            if norm.get("rental_receipts") is not None:
                ais_items.append(
                    {
                        "info_code": "SFT-RENT",
                        "category": "Rental Receipts",
                        "description": "Rental receipts reported in AIS",
                        "source_reporting_entity": "Tenant/SFT",
                        "gross_amount": norm["rental_receipts"],
                        "taxable_amount": norm["rental_receipts"],
                        "tax_deducted": 0.0,
                    }
                )
            extracted_data["items"] = ais_items

        ev_score = 1.0 if citations else 0.75
        return {
            "extraction_supported": True,
            "manual_review_required": False,
            "page_count": page_count,
            "extraction_engine": "DETERMINISTIC_OCR" if ocr_used else "DETERMINISTIC_PDF",
            "extracted_data": extracted_data,
            "citations": citations,
            "evidence_score": ev_score,
        }

    @classmethod
    def extract_xlsx(cls, file_path: str, filename: str) -> Dict[str, Any]:
        wb_vals = openpyxl.load_workbook(file_path, data_only=True)
        wb_forms = openpyxl.load_workbook(file_path, data_only=False)
        table_rows: List[Dict[str, Any]] = []
        headers: List[str] = []
        warnings: List[str] = []
        sheets_preview: List[Dict[str, Any]] = []

        try:
            for sheet_name in wb_vals.sheetnames:
                ws_v = wb_vals[sheet_name]
                ws_f = wb_forms[sheet_name]
                sheet_headers: List[str] = []
                preview_rows: List[List[str]] = []

                for r_idx in range(1, ws_v.max_row + 1):
                    raw_row_vals = [ws_v.cell(r_idx, c).value for c in range(1, ws_v.max_column + 1)]
                    raw_form_vals = [ws_f.cell(r_idx, c).value for c in range(1, ws_f.max_column + 1)]

                    for c_idx, (v_val, f_val) in enumerate(zip(raw_row_vals, raw_form_vals), start=1):
                        if isinstance(f_val, str) and f_val.startswith("=") and v_val is None:
                            coord = ws_f.cell(r_idx, c_idx).coordinate
                            warnings.append(
                                f"Formula in '{sheet_name}!{coord}' ({f_val}) has no cached value stored in workbook."
                            )

                    str_cells = [str(v).strip() if v is not None else "" for v in raw_row_vals]
                    while str_cells and str_cells[-1] == "":
                        str_cells.pop()
                    if not str_cells or _is_footer_or_note_row(str_cells, len(sheet_headers)):
                        continue

                    if not sheet_headers and len(str_cells) >= 2:
                        sheet_headers = str_cells
                        headers.extend(str_cells)
                        preview_rows.append(str_cells)
                        continue

                    preview_rows.append(str_cells)
                    val_col_coord = ws_v.cell(r_idx, len(str_cells)).coordinate
                    table_rows.append(
                        {
                            "cells": str_cells,
                            "page_number": 1,
                            "bbox": [0.0, 0.0, 0.0, 0.0],
                            "location": f"{sheet_name}!{val_col_coord} (row {r_idx})",
                        }
                    )

                sheets_preview.append({"sheet_name": sheet_name, "headers": sheet_headers, "rows": preview_rows})
        finally:
            wb_vals.close()
            wb_forms.close()

        if not table_rows:
            raise ValueError(f"Excel workbook '{filename}' contains no structured financial rows.")

        preview_text = "\n".join(" ".join(r["cells"]) for r in table_rows)
        subtype = _detect_doc_subtype(preview_text, headers, filename)
        norm, line_items, citations, row_warnings = _parse_rows_into_structured_financials(
            subtype=subtype,
            table_rows=table_rows,
            full_text=preview_text,
            filename=filename,
            source_kind="OPENPYXL_XLSX_CELLS",
            headers=headers,
        )
        warnings.extend(row_warnings)
        fingerprint = _compute_ledger_fingerprint(line_items, subtype)
        structured_invs = [r for r in line_items if r.get("invoice_number") and not r.get("is_subtotal")]
        single_inv_promote: Dict[str, Any] = {}
        if len(structured_invs) == 1:
            si = structured_invs[0]
            single_inv_promote = {
                k: v
                for k, v in {
                    "invoice_number": si.get("invoice_number"),
                    "invoice_date": si.get("invoice_date"),
                    "supplier_gstin": si.get("supplier_gstin"),
                    "buyer_gstin": si.get("customer_gstin"),
                    "taxable_value": si.get("taxable_amount") if si.get("taxable_amount") is not None else si.get("amount"),
                    "cgst_amount": si.get("cgst") or 0.0,
                    "sgst_amount": si.get("sgst") or 0.0,
                    "igst_amount": si.get("igst") or 0.0,
                    "grand_total": si.get("invoice_total") if si.get("invoice_total") is not None else si.get("amount"),
                    "transaction_type": si.get("transaction_type"),
                }.items()
                if v is not None
            }
        elif len(structured_invs) > 1:
            reg_taxable = round(sum(float(r.get("taxable_amount") if r.get("taxable_amount") is not None else (r.get("amount") or 0.0)) for r in structured_invs), 2)
            reg_total = round(sum(float(r.get("invoice_total") if r.get("invoice_total") is not None else (r.get("amount") or 0.0)) for r in structured_invs), 2)
            tx_types = {str(r.get("transaction_type") or "").upper() for r in structured_invs if r.get("transaction_type")}
            single_inv_promote = {
                "taxable_value": reg_taxable,
                "grand_total": reg_total,
                "transaction_type": next(iter(tx_types)) if len(tx_types) == 1 else "MIXED",
                "invoice_count": len(structured_invs),
            }

        return {
            "extraction_supported": True,
            "manual_review_required": False,
            "page_count": len(sheets_preview) or 1,
            "extraction_engine": "DETERMINISTIC_XLSX",
            "extracted_data": {
                "file_name": filename,
                "extraction_supported": True,
                "document_subtype": subtype,
                "normalized_financials": norm,
                "line_items": line_items,
                "sheets": sheets_preview,
                "ledger_fingerprint": fingerprint,
                "warnings": warnings,
                **{k: v for k, v in norm.items() if k not in ("document_subtype", "extraction_method") and v is not None},
                **single_inv_promote,
            },
            "citations": citations,
            "evidence_score": 1.0 if citations else 0.85,
        }

    @classmethod
    def extract_csv(cls, file_path: str, filename: str) -> Dict[str, Any]:
        with open(file_path, "r", encoding="utf-8-sig", errors="strict") as handle:
            rows = list(csv.reader(handle))

        non_empty = [(idx + 1, [c.strip() for c in row]) for idx, row in enumerate(rows) if any(c.strip() for c in row)]
        if len(non_empty) < 2:
            raise ValueError(f"CSV file '{filename}' must contain a header row and at least one data row.")

        _, headers = non_empty[0]
        if len(headers) < 2:
            raise ValueError(f"CSV file '{filename}' has malformed columns (< 2 headers detected).")

        numeric_col_indices = [
            i
            for i, h in enumerate(headers)
            if any(k in h.lower() for k in ("amount", "sales", "credit", "value", "inr", "debit", "balance"))
        ]
        if not numeric_col_indices and len(headers) >= 2:
            numeric_col_indices = [len(headers) - 1]

        table_rows: List[Dict[str, Any]] = []
        for row_num, cells in non_empty[1:]:
            if _is_footer_or_note_row(cells, len(headers)):
                continue
            if len(cells) < len(headers):
                raise ValueError(f"Malformed CSV row {row_num} in '{filename}': expected {len(headers)} columns, got {len(cells)}.")
            for col_i in numeric_col_indices:
                raw_cell = cells[col_i]
                if raw_cell and parse_financial_decimal(raw_cell) is None:
                    raise ValueError(
                        f"Malformed numeric value '{raw_cell}' in column '{headers[col_i]}' at CSV row {row_num}."
                    )
            table_rows.append(
                {
                    "cells": cells[: len(headers)],
                    "page_number": 1,
                    "bbox": [0.0, 0.0, 0.0, 0.0],
                    "location": f"row {row_num}",
                }
            )

        preview_text = "\n".join(" ".join(r["cells"]) for r in table_rows)
        subtype = _detect_doc_subtype(preview_text, headers, filename)
        norm, line_items, citations, warnings = _parse_rows_into_structured_financials(
            subtype=subtype,
            table_rows=table_rows,
            full_text=preview_text,
            filename=filename,
            source_kind="PYTHON_CSV_READER",
            headers=headers,
        )
        fingerprint = _compute_ledger_fingerprint(line_items, subtype)
        structured_invs = [r for r in line_items if r.get("invoice_number") and not r.get("is_subtotal")]
        single_inv_promote = {}
        if len(structured_invs) == 1:
            si = structured_invs[0]
            single_inv_promote = {
                k: v
                for k, v in {
                    "invoice_number": si.get("invoice_number"),
                    "invoice_date": si.get("invoice_date"),
                    "supplier_gstin": si.get("supplier_gstin"),
                    "buyer_gstin": si.get("customer_gstin"),
                    "taxable_value": si.get("taxable_amount") if si.get("taxable_amount") is not None else si.get("amount"),
                    "cgst_amount": si.get("cgst") or 0.0,
                    "sgst_amount": si.get("sgst") or 0.0,
                    "igst_amount": si.get("igst") or 0.0,
                    "grand_total": si.get("invoice_total") if si.get("invoice_total") is not None else si.get("amount"),
                    "transaction_type": si.get("transaction_type"),
                }.items()
                if v is not None
            }
        elif len(structured_invs) > 1:
            reg_taxable = round(sum(float(r.get("taxable_amount") if r.get("taxable_amount") is not None else (r.get("amount") or 0.0)) for r in structured_invs), 2)
            reg_total = round(sum(float(r.get("invoice_total") if r.get("invoice_total") is not None else (r.get("amount") or 0.0)) for r in structured_invs), 2)
            tx_types = {str(r.get("transaction_type") or "").upper() for r in structured_invs if r.get("transaction_type")}
            single_inv_promote = {
                "taxable_value": reg_taxable,
                "grand_total": reg_total,
                "transaction_type": next(iter(tx_types)) if len(tx_types) == 1 else "MIXED",
                "invoice_count": len(structured_invs),
            }

        return {
            "extraction_supported": True,
            "manual_review_required": False,
            "page_count": 1,
            "extraction_engine": "DETERMINISTIC_CSV",
            "extracted_data": {
                "file_name": filename,
                "extraction_supported": True,
                "document_subtype": subtype,
                "headers": headers,
                "rows": [r["cells"] for r in table_rows],
                "normalized_financials": norm,
                "line_items": line_items,
                "ledger_fingerprint": fingerprint,
                "warnings": warnings,
                **{k: v for k, v in norm.items() if k not in ("document_subtype", "extraction_method") and v is not None},
                **single_inv_promote,
            },
            "citations": citations,
            "evidence_score": 1.0 if citations else 0.85,
        }

    @classmethod
    def extract_image(cls, file_path: str, filename: str) -> Dict[str, Any]:
        from .local_ocr import ocr_image_file
        from .doc_classifier import classify_document_content
        from .evidence_builder import build_evidence_from_citations

        ocr_res = ocr_image_file(file_path, check_rotations=True)
        txt = str(ocr_res.get("text") or "")
        if ocr_res.get("ok") and len(txt.strip()) >= 20:
            from .pdf_utils import _reconstruct_rows_from_ocr_lines

            ocr_lines = ocr_res.get("lines") or []
            grouped_rows = _reconstruct_rows_from_ocr_lines(ocr_lines, y_tol=16.0)
            table_rows = [
                {
                    "cells": r,
                    "page_number": 1,
                    "bbox": [0.0, 0.0, 0.0, 0.0],
                    "location": f"OCR row {i}",
                }
                for i, r in enumerate(grouped_rows, start=1)
                if r
            ] or [
                {
                    "cells": [s.strip() for s in re.split(r"\s{2,}|\t+", line) if s.strip()],
                    "page_number": 1,
                    "bbox": [0.0, 0.0, 0.0, 0.0],
                    "location": f"OCR line {i}",
                }
                for i, line in enumerate(txt.splitlines(), start=1)
                if line.strip()
            ]
            row_joined_txt = "\n".join(" | ".join(r["cells"]) for r in table_rows) or txt
            cls_info = classify_document_content(row_joined_txt, filename=filename)
            subtype = _detect_doc_subtype(row_joined_txt, [], filename)
            ocr_engine_tag = str(ocr_res.get("engine") or "LOCAL_OCR")
            norm, line_items, citations, warnings = _parse_rows_into_structured_financials(
                subtype=subtype,
                table_rows=table_rows,
                full_text=row_joined_txt,
                filename=filename,
                source_kind=ocr_engine_tag,
            )
            field_evidence = build_evidence_from_citations(citations, filename=filename, extraction_method=ocr_engine_tag)
            return {
                "extraction_supported": bool(citations or line_items),
                "manual_review_required": not bool(citations or line_items),
                "page_count": 1,
                "extraction_engine": "DETERMINISTIC_OCR" if (citations or line_items) else "SCAN_MANUAL_REVIEW_REQUIRED",
                "extracted_data": {
                    "file_name": filename,
                    "extraction_supported": bool(citations or line_items),
                    "document_subtype": subtype,
                    "classification": cls_info,
                    "ocr_engine": ocr_engine_tag,
                    "ocr_rotation_applied": ocr_res.get("rotation_applied", 0),
                    "raw_ocr_text": txt,
                    "normalized_financials": norm,
                    "line_items": line_items,
                    "warnings": warnings,
                    "field_evidence": field_evidence,
                    **{k: v for k, v in norm.items() if k not in ("document_subtype", "extraction_method") and v is not None},
                },
                "citations": citations,
                "evidence_score": 0.75 if citations else None,
            }

        return {
            "extraction_supported": False,
            "manual_review_required": True,
            "page_count": 1,
            "extraction_engine": "UNSUPPORTED_TYPE",
            "extracted_data": {
                "_extraction_notice": f"Image document '{filename}' requires manual CA review ({ocr_res.get('error') or 'OCR engine unavailable or unreadable'}).",
                "extraction_supported": False,
                "manual_review_required": True,
            },
            "citations": [],
            "evidence_score": None,
        }
