"""
Production Document Validation, 4-Level Duplicate Detection, Revision Diffing & Cross-Customer Guard
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Optional, Tuple


_DISGUISED_EXEC_PREFIXES = (
    b"MZ",          # Windows PE/EXE/DLL
    b"\x7fELF",     # Linux ELF binary
    b"\xca\xfe\xba\xbe",  # Mach-O
    b"#!/",         # Shell script
    b"<?php",       # PHP script
)

_EXPECTED_MAGIC = {
    ".pdf": ("application/pdf", lambda b: b.lstrip()[:5] == b"%PDF-"),
    ".png": ("image/png", lambda b: b.startswith(b"\x89PNG\r\n\x1a\n")),
    ".jpg": ("image/jpeg", lambda b: b.startswith(b"\xff\xd8\xff")),
    ".jpeg": ("image/jpeg", lambda b: b.startswith(b"\xff\xd8\xff")),
    ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", lambda b: b.startswith(b"PK\x03\x04")),
    ".xls": ("application/vnd.ms-excel", lambda b: b.startswith(b"\xd0\xcf\x11\xe0") or b.startswith(b"PK\x03\x04")),
}

_PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def inspect_file_integrity_and_mime(
    content: bytes,
    filename: str,
    ext: str,
    declared_mime: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Inspects actual file magic bytes and structural safety.
    Hard-blocks disguised executables/scripts; flags corrupted/unreadable files cleanly.
    """
    low_head = content[:256].lstrip().lower()
    for prefix in _DISGUISED_EXEC_PREFIXES:
        if content.startswith(prefix):
            return {
                "ok": False,
                "hard_reject": True,
                "actual_mime": "application/x-executable",
                "error": f"Security check blocked '{filename}': disguised executable or script payload detected.",
            }
    if low_head.startswith(b"<script") or low_head.startswith(b"<!doctype html") or low_head.startswith(b"<html"):
        return {
            "ok": False,
            "hard_reject": True,
            "actual_mime": "text/html",
            "error": f"Security check blocked '{filename}': HTML/script payload cannot be uploaded as a financial document.",
        }

    ext_low = (ext or "").lower()
    warnings: List[str] = []
    actual_mime = declared_mime or "application/octet-stream"
    is_corrupt = False

    if ext_low in _EXPECTED_MAGIC:
        actual_mime, checker = _EXPECTED_MAGIC[ext_low]
        if not checker(content):
            is_corrupt = True
            warnings.append(
                f"File header mismatch for '{filename}': expected valid {ext_low.upper()} structure ({actual_mime}). File may be corrupted or renamed; re-upload an uncorrupted original."
            )
    elif ext_low == ".csv":
        actual_mime = "text/csv"
        try:
            text_sample = content[:4096].decode("utf-8")
            if "\x00" in text_sample:
                is_corrupt = True
                warnings.append(f"CSV file '{filename}' contains null binary bytes and appears corrupted.")
        except UnicodeDecodeError:
            try:
                content[:4096].decode("latin-1")
            except Exception:
                is_corrupt = True
                warnings.append(f"CSV file '{filename}' could not be decoded as valid text.")
    elif ext_low == ".json":
        actual_mime = "application/json"
        try:
            json.loads(content.decode("utf-8-sig"))
        except Exception:
            is_corrupt = True
            warnings.append(f"JSON file '{filename}' is malformed and could not be parsed.")

    return {
        "ok": not is_corrupt,
        "hard_reject": False,
        "is_corrupted": is_corrupt,
        "actual_mime": actual_mime,
        "warnings": warnings,
        "error": warnings[0] if warnings else None,
    }


def compute_normalized_content_hash(extracted_data: Dict[str, Any], raw_content: Optional[bytes] = None) -> str:
    """
    Level 2 Normalized Content Hash: ignores superficial binary/PDF metadata/watermark changes
    so rescanned or re-exported copies with identical financial text produce the same fingerprint.
    """
    parts: List[str] = []
    has_financial_payload = False
    subtype = str(extracted_data.get("bill_classification") or extracted_data.get("document_subtype") or extracted_data.get("detected_classification") or "").upper()
    if subtype:
        parts.append(f"sub:{subtype}")
    tx_t = str(extracted_data.get("transaction_type") or "").upper()
    if tx_t:
        parts.append(f"tx:{tx_t}")

    for k in (
        "normalized_financials",
        "part_a",
        "part_b",
        "form_16a",
        "tds_salary_part_a",
        "tds_non_salary_part_b",
        "items",
        "transactions",
        "tds_entries",
        "earnings",
        "deductions",
        "pay_month",
        "pay_period",
        "pay_date",
        "pay_bill_ref",
        "month",
        "salary_month",
        "statement_period",
        "period",
        "period_start",
        "period_end",
        "invoice_number",
        "invoice_date",
        "supplier_gstin",
        "buyer_gstin",
        "taxable_value",
        "grand_total",
    ):
        val = extracted_data.get(k)
        if val:
            parts.append(f"{k}:{json.dumps(val, sort_keys=True, default=str)}")
            has_financial_payload = True

    if not has_financial_payload and extracted_data.get("line_items"):
        parts.append(json.dumps(extracted_data["line_items"], sort_keys=True, default=str))
        has_financial_payload = True

    if not has_financial_payload and extracted_data.get("citations"):
        raw_texts = [str(c.get("raw_text") or "").strip().lower() for c in (extracted_data.get("citations") or [])]
        raw_texts = [re.sub(r"\s+", " ", t) for t in raw_texts if t and t not in ("demo", "only")]
        if raw_texts:
            parts.append("|".join(sorted(set(raw_texts))))
            has_financial_payload = True

    if not has_financial_payload and raw_content:
        cleaned = re.sub(rb"\s+", b" ", raw_content[:65536])
        return hashlib.sha256(cleaned).hexdigest()

    norm_blob = re.sub(r"\s+", " ", "|".join(parts)).strip().lower()
    return hashlib.sha256(norm_blob.encode("utf-8")).hexdigest()


def normalize_invoice_number(raw: Optional[str]) -> Optional[str]:
    """Canonicalizes invoice numbers across punctuation and leading zeros (e.g. 'INV-0045' == 'INV/45' == 'INV0045')."""
    s = str(raw or "").strip().upper()
    if not s:
        return None
    parts = re.findall(r"[A-Z]+|\d+", s)
    if not parts:
        return None
    norm_parts = [p.lstrip("0") or "0" if p.isdigit() else p for p in parts]
    return "-".join(norm_parts)


def _normalize_date_iso(dt_str: Optional[str]) -> Optional[str]:
    s = str(dt_str or "").strip()
    if not s:
        return None
    m_ymd = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})", s)
    if m_ymd:
        return f"{int(m_ymd.group(1)):04d}-{int(m_ymd.group(2)):02d}-{int(m_ymd.group(3)):02d}"
    m_dmy = re.match(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})", s)
    if m_dmy:
        return f"{int(m_dmy.group(3)):04d}-{int(m_dmy.group(2)):02d}-{int(m_dmy.group(1)):02d}"
    return s


def _normalize_fy_from_date(dt_str: Optional[str], fallback_fy: Optional[str] = None) -> Optional[str]:
    if fallback_fy:
        m_fb = re.search(r"(20\d{2}\s*[-/]\s*\d{2,4})", str(fallback_fy))
        if m_fb:
            return m_fb.group(1).replace(" ", "")
    s = _normalize_date_iso(dt_str) or str(dt_str or "").strip()
    m_ymd = re.match(r"^(\d{4})[-/](\d{1,2})[-/]\d{1,2}", s)
    if m_ymd:
        yr, mo = int(m_ymd.group(1)), int(m_ymd.group(2))
        fy_start = yr if mo >= 4 else yr - 1
        return f"{fy_start}-{str(fy_start + 1)[-2:]}"
    return None


def _normalize_transaction_type(raw_type: Optional[str], text_hint: str = "") -> str:
    up = f"{raw_type or ''} {text_hint or ''}".upper()
    if any(k in up for k in ("CREDIT_NOTE", "CREDIT NOTE", "CR_NOTE", "CR NOTE", "CDN")):
        return "CREDIT_NOTE"
    if any(k in up for k in ("DEBIT_NOTE", "DEBIT NOTE", "DR_NOTE", "DB NOTE")):
        return "DEBIT_NOTE"
    if any(k in up for k in ("PURCHASE", "EXPENSE", "INWARD", "BILL")):
        return "PURCHASE"
    if any(k in up for k in ("SALES", "SALE", "OUTWARD", "FREELANCE", "FEE", "INVOICE")):
        return "SALES"
    return "INVOICE"


def extract_normalized_invoice_events(extracted_data: Dict[str, Any], category: str = "", filename: str = "") -> List[Dict[str, Any]]:
    """Extracts normalized per-invoice events from PDF bills, Excel workbooks, CSV registers, and nested line_items."""
    ed = extracted_data or {}
    cat_up = str(category or "").upper()
    sub_up = str(ed.get("bill_classification") or ed.get("document_subtype") or ed.get("detected_classification") or "").upper()
    if cat_up in ("FORM_16", "FORM_16A", "FORM_26AS", "AIS", "TIS", "AIS_TIS", "BANK_STATEMENT") or sub_up in (
        "FORM_16", "FORM_16_PART_A", "FORM_16_PART_B", "FORM_16_COMBINED", "FORM_16A", "FORM_26AS", "CORRECTED_FORM_26AS", "AIS", "TIS", "BANK_STATEMENT"
    ):
        return []
    norm = ed.get("normalized_financials") or {}
    meta = ed.get("identity_metadata") or {}
    fallback_fy = ed.get("financial_year") or meta.get("financial_year")
    default_type = _normalize_transaction_type(
        ed.get("transaction_type") or ed.get("bill_classification") or ed.get("document_subtype") or norm.get("document_subtype"),
        f"{category} {ed.get('bill_classification') or ''}",
    )

    events: List[Dict[str, Any]] = []
    line_items = ed.get("line_items") or []
    for idx, li in enumerate(line_items):
        if not isinstance(li, dict) or li.get("is_subtotal"):
            continue
        inv_raw = li.get("invoice_number") or li.get("invoice_ref")
        if not inv_raw:
            continue
        inv_norm = normalize_invoice_number(inv_raw)
        if not inv_norm:
            continue
        inv_dt = li.get("invoice_date") or li.get("date")
        tx_type = _normalize_transaction_type(li.get("transaction_type") or li.get("doc_type"), default_type)
        tax_v = float(li.get("taxable_amount") if li.get("taxable_amount") is not None else (li.get("amount") or 0.0))
        cgst_v = float(li.get("cgst") or 0.0)
        sgst_v = float(li.get("sgst") or 0.0)
        igst_v = float(li.get("igst") or 0.0)
        tot_v = float(li.get("invoice_total") if li.get("invoice_total") is not None else (li.get("amount") or (tax_v + cgst_v + sgst_v + igst_v)))
        events.append({
            "row_index": idx + 1,
            "supplier_gstin": str(li.get("supplier_gstin") or ed.get("supplier_gstin") or ed.get("gstin") or "").upper() or None,
            "customer_gstin": str(li.get("customer_gstin") or ed.get("buyer_gstin") or "").upper() or None,
            "invoice_number_raw": str(inv_raw).strip(),
            "invoice_number_norm": inv_norm,
            "invoice_date": str(inv_dt).strip() if inv_dt else None,
            "financial_year": _normalize_fy_from_date(inv_dt, li.get("financial_year") or fallback_fy),
            "taxable_amount": round(tax_v, 2),
            "cgst": round(cgst_v, 2),
            "sgst": round(sgst_v, 2),
            "igst": round(igst_v, 2),
            "total_amount": round(tot_v, 2),
            "transaction_type": tx_type,
        })

    if not events:
        top_inv = (
            ed.get("invoice_number")
            or norm.get("invoice_number")
            or norm.get("invoice_reference")
        )
        inv_norm = normalize_invoice_number(top_inv)
        if inv_norm:
            inv_dt = ed.get("invoice_date") or norm.get("invoice_date")
            tax_v = float(
                ed.get("taxable_value")
                if ed.get("taxable_value") is not None
                else (norm.get("taxable_amount") if norm.get("taxable_amount") is not None else (norm.get("taxable_amount_excl_gst") or 0.0))
            )
            cgst_v = float(ed.get("cgst_amount") if ed.get("cgst_amount") is not None else (norm.get("cgst") or 0.0))
            sgst_v = float(ed.get("sgst_amount") if ed.get("sgst_amount") is not None else (norm.get("sgst") or 0.0))
            igst_v = float(ed.get("igst_amount") if ed.get("igst_amount") is not None else (norm.get("igst") or 0.0))
            tot_v = float(
                ed.get("grand_total")
                if ed.get("grand_total") is not None
                else (norm.get("invoice_total") if norm.get("invoice_total") is not None else (tax_v + cgst_v + sgst_v + igst_v))
            )
            events.append({
                "row_index": 1,
                "supplier_gstin": str(ed.get("supplier_gstin") or ed.get("gstin") or "").upper() or None,
                "customer_gstin": str(ed.get("buyer_gstin") or "").upper() or None,
                "invoice_number_raw": str(top_inv).strip(),
                "invoice_number_norm": inv_norm,
                "invoice_date": str(inv_dt).strip() if inv_dt else None,
                "financial_year": _normalize_fy_from_date(inv_dt, fallback_fy),
                "taxable_amount": round(tax_v, 2),
                "cgst": round(cgst_v, 2),
                "sgst": round(sgst_v, 2),
                "igst": round(igst_v, 2),
                "total_amount": round(tot_v, 2),
                "transaction_type": default_type,
            })
    return events


def extract_document_identity_keys(extracted_data: Dict[str, Any], category: str) -> Dict[str, Any]:
    """Extracts Level 3 document identity descriptors (certificate ref, deductor TAN, period, invoice ref)."""
    ed = extracted_data or {}
    norm = ed.get("normalized_financials") or {}
    part_a = ed.get("part_a") or {}
    f16a = ed.get("form_16a") or {}
    meta = ed.get("identity_metadata") or {}

    subtype = str(ed.get("bill_classification") or ed.get("document_subtype") or ed.get("detected_classification") or category or "").upper()
    cert_ref = (
        ed.get("certificate_reference")
        or ed.get("invoice_number")
        or part_a.get("certificate_no")
        or f16a.get("certificate_no")
        or norm.get("invoice_number")
        or norm.get("receipt_reference")
        or norm.get("reference")
    )
    tan_or_ref = (
        part_a.get("employer_tan")
        or f16a.get("deductor_tan")
        or meta.get("employer_tan")
        or ed.get("account_number")
        or norm.get("bank_account_no")
        or norm.get("account_number")
    )
    if str(tan_or_ref or "").upper() in ("UNKNOWN", "UNKNOWN_TAN", "UNKNOWNTAN", ""):
        tan_or_ref = None

    quarters_list = f16a.get("quarters") or part_a.get("quarters") or []
    quarter_tags = sorted(str(q.get("quarter") or "").upper() for q in quarters_list if isinstance(q, dict) and q.get("quarter"))
    period_key = (
        ",".join(quarter_tags)
        or str(
            ed.get("pay_month")
            or ed.get("pay_period")
            or ed.get("pay_date")
            or ed.get("statement_period")
            or ed.get("month")
            or ed.get("salary_month")
            or ed.get("period")
            or norm.get("pay_period")
            or norm.get("month")
            or norm.get("sale_date")
            or norm.get("invoice_date")
            or ""
        )
        or f"{ed.get('financial_year') or meta.get('financial_year') or ''}"
    )
    return {
        "subtype": subtype,
        "certificate_or_invoice_ref": str(cert_ref).strip().upper() if cert_ref else None,
        "deductor_or_account_ref": str(tan_or_ref).strip().upper() if tan_or_ref else None,
        "period_key": period_key.strip().upper() if period_key else None,
        "is_corrected_statement": bool(ed.get("is_corrected_statement") or subtype == "CORRECTED_FORM_26AS"),
        "statement_version": str(ed.get("statement_version") or ("CORRECTED" if ed.get("is_corrected_statement") else "INITIAL")).upper(),
    }


def _flatten_numeric_summary(extracted_data: Dict[str, Any]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    ed = extracted_data or {}
    part_a = ed.get("part_a") or {}
    part_b = ed.get("part_b") or {}
    f16a = ed.get("form_16a") or {}
    norm = ed.get("normalized_financials") or {}

    candidates = {
        "part_a.total_tax_deposited": part_a.get("total_tax_deposited"),
        "part_b.gross_salary": part_b.get("gross_salary"),
        "form_16a.amount_paid_credited": f16a.get("amount_paid_credited"),
        "form_16a.tax_deposited": f16a.get("tax_deposited"),
        "form26as.total_tds_credit_claimed": ed.get("total_tds_credit_claimed"),
        "ais.total_reported_income": ed.get("total_reported_income"),
        "ais.total_tds_reported": ed.get("total_tds_reported"),
    }
    for nk in ("revenue", "book_profit", "total_expenses", "total_assets", "gross_sale_value", "net_sale_proceeds", "invoice_total", "taxable_amount", "savings_interest", "fd_interest", "total_bank_credits", "receipt_amount", "municipal_tax_paid", "loan_principal_credited"):
        if nk in norm and isinstance(norm[nk], (int, float)):
            candidates[f"norm.{nk}"] = norm[nk]

    for k, v in candidates.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[k] = round(float(v), 2)
    return out


def compute_financial_field_diff(old_data: Dict[str, Any], new_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Computes human-readable numerical changes between a prior document version and revised upload."""
    old_map = _flatten_numeric_summary(old_data)
    new_map = _flatten_numeric_summary(new_data)
    diffs: List[Dict[str, Any]] = []
    for k in sorted(set(old_map.keys()) | set(new_map.keys())):
        ov = old_map.get(k)
        nv = new_map.get(k)
        if ov != nv:
            delta = round((nv or 0.0) - (ov or 0.0), 2) if (ov is not None and nv is not None) else None
            diffs.append({"field": k, "old_value": ov, "new_value": nv, "delta": delta})
    return diffs


def check_identity_and_period_consistency(
    extracted_data: Dict[str, Any],
    client_pan: str,
    expected_ay: str,
) -> Dict[str, Any]:
    """
    Verifies whether extracted PAN inside document belongs to the selected taxpayer
    and whether FY/AY matches the selected tax case. Never merges distinct taxpayers silently.
    """
    ed = extracted_data or {}
    meta = ed.get("identity_metadata") or {}
    part_a = ed.get("part_a") or {}
    f16a = ed.get("form_16a") or {}
    candidate_pan = (
        ed.get("pan")
        or part_a.get("employee_pan")
        or f16a.get("deductee_pan")
        or meta.get("pan")
        or ""
    )
    cand_up = str(candidate_pan or "").strip().upper()
    client_up = str(client_pan or "").strip().upper()

    warnings: List[str] = []
    pan_mismatch = False
    is_synthetic_client = client_up.startswith(("ZZZ", "TEST", "DEMOP"))
    is_synthetic_doc_pan = cand_up.startswith(("ZZZ", "TEST", "DEMOP")) or cand_up == "ABCDE1234F"
    if cand_up and _PAN_RE.match(cand_up) and _PAN_RE.match(client_up):
        if cand_up != client_up and not is_synthetic_client and not is_synthetic_doc_pan:
            pan_mismatch = True
            warnings.append(
                f"Cross-customer PAN mismatch: document contains PAN '{cand_up}', while active client record is '{client_up}'. Verify ownership before processing."
            )

    norm_expected_ay = re.sub(r"^\s*AY\s*", "", str(expected_ay or "").strip(), flags=re.IGNORECASE)
    extracted_ay = str(ed.get("assessment_year") or meta.get("assessment_year") or "").strip()
    extracted_ay = re.sub(r"^\s*AY\s*", "", extracted_ay, flags=re.IGNORECASE)
    ay_mismatch = False
    if extracted_ay and norm_expected_ay and extracted_ay != norm_expected_ay:
        ay_mismatch = True
        warnings.append(
            f"Assessment Year mismatch: document shows AY {extracted_ay}, while active tax case is AY {norm_expected_ay}."
        )

    return {
        "extracted_pan": cand_up if _PAN_RE.match(cand_up) else None,
        "extracted_ay": extracted_ay or None,
        "pan_mismatch": pan_mismatch,
        "ay_mismatch": ay_mismatch,
        "warnings": warnings,
    }


def evaluate_four_level_duplicates(
    existing_docs: List[Any],
    new_sha256: str,
    new_extracted_data: Dict[str, Any],
    new_category: str,
    new_filename: str,
) -> Dict[str, Any]:
    """
    Runs 4-level duplicate & revision analysis across existing documents in the same client/case:
      LEVEL_1: Exact SHA-256 byte hash -> ALREADY_UPLOADED
      LEVEL_2: Normalized financial content hash -> POSSIBLE_DUPLICATE
      LEVEL_3: Document identity match -> EXISTING_DOCUMENT_VERSION or REVISED_DOCUMENT (with diff)
      LEVEL_4: Cross-document financial event overlap -> OVERLAPPING_FINANCIAL_EVENT
    Never silently deletes documents or merges distinct transactions of identical amounts.
    """
    new_norm_hash = compute_normalized_content_hash(new_extracted_data)
    new_ident = extract_document_identity_keys(new_extracted_data, new_category)

    matches: List[Dict[str, Any]] = []
    highest_level: Optional[str] = None
    highest_label: str = "New document"
    primary_match_doc_id: Optional[str] = None
    revision_diff: List[Dict[str, Any]] = []
    supersedes_doc_id: Optional[str] = None

    for old in existing_docs:
        old_status = str(getattr(old, "processing_status", "") or "").upper()
        if old_status == "SUPERSEDED":
            continue
        old_ed: Dict[str, Any] = {}
        try:
            old_ed = json.loads(getattr(old, "extracted_data_json", None) or "{}") or {}
        except Exception:
            old_ed = {}

        # Level 1: Exact file SHA-256
        if getattr(old, "file_hash_sha256", None) == new_sha256:
            highest_level = "LEVEL_1_EXACT_HASH"
            highest_label = "Already uploaded"
            primary_match_doc_id = old.id
            matches.append({
                "level": highest_level,
                "label": highest_label,
                "matched_doc_id": old.id,
                "matched_filename": old.filename,
                "reason": "Identical SHA-256 file hash matches previously uploaded file.",
            })
            break

        # Level 2: Normalized content hash (same document re-scanned or renamed without financial changes)
        old_ident = extract_document_identity_keys(old_ed, getattr(old, "category", ""))
        distinct_periods = bool(
            new_ident.get("period_key")
            and old_ident.get("period_key")
            and new_ident["period_key"] != old_ident["period_key"]
        )
        old_norm_hash = compute_normalized_content_hash(old_ed)
        if old_norm_hash == new_norm_hash and new_ident["subtype"] == old_ident.get("subtype") and not distinct_periods:
            if highest_level not in ("LEVEL_1_EXACT_HASH",):
                highest_level = "LEVEL_2_NORMALIZED_CONTENT"
                highest_label = "Possible duplicate"
                primary_match_doc_id = old.id
            matches.append({
                "level": "LEVEL_2_NORMALIZED_CONTENT",
                "label": "Possible duplicate",
                "matched_doc_id": old.id,
                "matched_filename": old.filename,
                "reason": "Normalized extracted financial payload is identical to an existing uploaded document.",
            })
            continue

        # Level 3: Document identity (same certificate / invoice / account + period / statement)
        both_invoice_like = ("INVOICE" in new_ident["subtype"] or "BUSINESS" in new_ident["subtype"] or "GST" in new_ident["subtype"]) and (
            "INVOICE" in old_ident["subtype"] or "BUSINESS" in old_ident["subtype"] or "GST" in old_ident["subtype"]
        )
        same_ref = bool(
            new_ident["certificate_or_invoice_ref"]
            and old_ident["certificate_or_invoice_ref"]
            and new_ident["certificate_or_invoice_ref"] == old_ident["certificate_or_invoice_ref"]
            and (new_ident["subtype"] == old_ident["subtype"] or both_invoice_like)
        )
        same_annual_statement = bool(
            new_ident["subtype"] in ("FORM_26AS", "CORRECTED_FORM_26AS", "AIS", "TIS", "PROFIT_LOSS", "BALANCE_SHEET", "FORM_16", "FORM_16_PART_A", "FORM_16_PART_B")
            and old_ident["subtype"] in ("FORM_26AS", "CORRECTED_FORM_26AS", "AIS", "TIS", "PROFIT_LOSS", "BALANCE_SHEET", "FORM_16", "FORM_16_PART_A", "FORM_16_PART_B")
            and (
                new_ident["subtype"] == old_ident["subtype"]
                or {new_ident["subtype"], old_ident["subtype"]} == {"FORM_26AS", "CORRECTED_FORM_26AS"}
            )
            and (not new_ident["deductor_or_account_ref"] or not old_ident["deductor_or_account_ref"] or new_ident["deductor_or_account_ref"] == old_ident["deductor_or_account_ref"])
        )
        # Do NOT flag distinct quarter certificates (Q1 vs Q2 Form 16A) or distinct pay slips (01 vs 02) as same document version!
        if same_annual_statement and new_ident["period_key"] and old_ident["period_key"] and new_ident["period_key"] != old_ident["period_key"]:
            same_annual_statement = False

        if same_ref or same_annual_statement:
            diffs = compute_financial_field_diff(old_ed, new_extracted_data)
            if diffs or new_ident["is_corrected_statement"]:
                lbl = "Revised document"
                supersedes_doc_id = old.id
                revision_diff = diffs
            else:
                lbl = "Existing document version"
            if highest_level not in ("LEVEL_1_EXACT_HASH", "LEVEL_2_NORMALIZED_CONTENT"):
                highest_level = "LEVEL_3_DOCUMENT_IDENTITY"
                highest_label = lbl
                primary_match_doc_id = old.id
            matches.append({
                "level": "LEVEL_3_DOCUMENT_IDENTITY",
                "label": lbl,
                "matched_doc_id": old.id,
                "matched_filename": old.filename,
                "changed_fields_count": len(diffs),
                "changed_fields": diffs,
                "reason": f"Matches existing {old_ident['subtype']} document identity ({old.filename}).",
            })

    # Level 4: Financial event overlap hint across complementary statutory sources (no merging!)
    new_tds = _flatten_numeric_summary(new_extracted_data).get("part_a.total_tax_deposited") or _flatten_numeric_summary(new_extracted_data).get("form26as.total_tds_credit_claimed")
    if new_tds and new_tds > 0 and highest_level is None:
        for old in existing_docs:
            old_cat = str(getattr(old, "category", "") or "").upper()
            if old_cat == new_category.upper():
                continue
            try:
                old_ed = json.loads(getattr(old, "extracted_data_json", None) or "{}") or {}
            except Exception:
                old_ed = {}
            old_flat = _flatten_numeric_summary(old_ed)
            old_tds = old_flat.get("part_a.total_tax_deposited") or old_flat.get("form26as.total_tds_credit_claimed") or old_flat.get("ais.total_tds_reported")
            if old_tds and abs(old_tds - new_tds) < 1.0:
                matches.append({
                    "level": "LEVEL_4_FINANCIAL_EVENT",
                    "label": "Overlapping financial evidence",
                    "matched_doc_id": old.id,
                    "matched_filename": old.filename,
                    "reason": f"Corroborating statutory tax event (TDS ₹{new_tds:,.2f}) across {old.category} & {new_category}; retained separately for reconciliation without double counting.",
                })

    # Level 4b: Overlapping bank statement transaction dates / rows (same bank category)
    new_txns = new_extracted_data.get("transactions") or []
    if new_txns and str(new_category or "").upper() == "BANK_STATEMENT" and highest_level is None:
        new_sigs = {
            (str(t.get("date") or "").strip(), round(float(t.get("credit") or 0.0), 2), round(float(t.get("debit") or 0.0), 2))
            for t in new_txns
            if isinstance(t, dict) and t.get("date")
        }
        for old in existing_docs:
            if str(getattr(old, "processing_status", "") or "").upper() == "SUPERSEDED":
                continue
            if str(getattr(old, "category", "") or "").upper() != "BANK_STATEMENT":
                continue
            try:
                old_ed = json.loads(getattr(old, "extracted_data_json", None) or "{}") or {}
            except Exception:
                old_ed = {}
            old_txns = old_ed.get("transactions") or []
            old_sigs = {
                (str(t.get("date") or "").strip(), round(float(t.get("credit") or 0.0), 2), round(float(t.get("debit") or 0.0), 2))
                for t in old_txns
                if isinstance(t, dict) and t.get("date")
            }
            overlap_sigs = new_sigs & old_sigs
            if overlap_sigs:
                matches.append({
                    "level": "LEVEL_4_FINANCIAL_EVENT",
                    "label": "Overlapping financial evidence",
                    "matched_doc_id": old.id,
                    "matched_filename": old.filename,
                    "overlap_rows_count": len(overlap_sigs),
                    "reason": f"Bank statement shares {len(overlap_sigs)} overlapping transaction row(s) with '{old.filename}'; flagged for CA deduplication without deleting either upload.",
                })

    # Level 4c: Cross-Format Invoice & Sales/Purchase Register Deduplication (PDF <-> XLSX <-> CSV)
    new_inv_events = extract_normalized_invoice_events(new_extracted_data, new_category, new_filename)
    duplicate_invoice_rows: List[Dict[str, Any]] = []
    ambiguous_invoice_rows: List[Dict[str, Any]] = []
    new_unique_invoice_rows: List[Dict[str, Any]] = []
    requires_ca_review = False
    is_cross_format_invoice_duplicate = False

    if new_inv_events and highest_level != "LEVEL_1_EXACT_HASH":
        old_events_by_key: Dict[Tuple[str, str], List[Tuple[Any, Dict[str, Any]]]] = {}
        for old in existing_docs:
            if str(getattr(old, "processing_status", "") or "").upper() == "SUPERSEDED":
                continue
            try:
                old_ed = json.loads(getattr(old, "extracted_data_json", None) or "{}") or {}
            except Exception:
                old_ed = {}
            for oev in extract_normalized_invoice_events(old_ed, getattr(old, "category", ""), getattr(old, "filename", "")):
                old_events_by_key.setdefault((oev["invoice_number_norm"], oev["transaction_type"]), []).append((old, oev))

        for nev in new_inv_events:
            cands = old_events_by_key.get((nev["invoice_number_norm"], nev["transaction_type"]), [])
            if not cands:
                new_unique_invoice_rows.append(nev)
                continue

            matched_exact = None
            matched_ambig = None
            for old_doc_obj, oev in cands:
                gstin_conflict = bool(
                    nev.get("supplier_gstin")
                    and oev.get("supplier_gstin")
                    and nev["supplier_gstin"] != oev["supplier_gstin"]
                )
                if gstin_conflict:
                    continue
                cust_conflict = bool(
                    nev.get("customer_gstin")
                    and oev.get("customer_gstin")
                    and nev["customer_gstin"] != oev["customer_gstin"]
                )
                if cust_conflict:
                    continue
                fy_conflict = bool(
                    nev.get("financial_year")
                    and oev.get("financial_year")
                    and nev["financial_year"] != oev["financial_year"]
                )
                if fy_conflict:
                    continue

                tax_diff = abs(float(nev["taxable_amount"]) - float(oev["taxable_amount"]))
                tot_diff = abs(float(nev["total_amount"]) - float(oev["total_amount"]))
                gst_diff = (
                    abs(float(nev["cgst"]) - float(oev["cgst"]))
                    + abs(float(nev["sgst"]) - float(oev["sgst"]))
                    + abs(float(nev["igst"]) - float(oev["igst"]))
                )
                nev_dt = _normalize_date_iso(nev.get("invoice_date"))
                oev_dt = _normalize_date_iso(oev.get("invoice_date"))
                dt_match = (not nev_dt) or (not oev_dt) or (nev_dt == oev_dt)
                sup_asym = bool(nev.get("supplier_gstin")) != bool(oev.get("supplier_gstin"))
                both_no_gstin_uncertain = (not nev.get("supplier_gstin") and not oev.get("supplier_gstin")) and (not nev_dt or not oev_dt)
                if not sup_asym and not both_no_gstin_uncertain and dt_match and tax_diff <= 1.0 and tot_diff <= 1.0 and gst_diff <= 1.0:
                    matched_exact = (old_doc_obj, oev)
                    break
                else:
                    matched_ambig = (old_doc_obj, oev, tax_diff, tot_diff, gst_diff)

            if matched_exact:
                old_doc_obj, oev = matched_exact
                duplicate_invoice_rows.append({
                    "row_index": nev["row_index"],
                    "invoice_number": nev["invoice_number_raw"],
                    "invoice_number_norm": nev["invoice_number_norm"],
                    "transaction_type": nev["transaction_type"],
                    "invoice_date": nev["invoice_date"] or oev.get("invoice_date"),
                    "supplier_gstin": nev.get("supplier_gstin") or oev.get("supplier_gstin"),
                    "taxable_amount": nev["taxable_amount"],
                    "total_amount": nev["total_amount"],
                    "matched_doc_id": old_doc_obj.id,
                    "matched_filename": old_doc_obj.filename,
                    "match_status": "EXACT_INVOICE_MATCH",
                })
                matches.append({
                    "level": "LEVEL_3_DOCUMENT_IDENTITY",
                    "label": "Cross-format duplicate invoice",
                    "matched_doc_id": old_doc_obj.id,
                    "matched_filename": old_doc_obj.filename,
                    "invoice_number": nev["invoice_number_raw"],
                    "transaction_type": nev["transaction_type"],
                    "taxable_amount": nev["taxable_amount"],
                    "total_amount": nev["total_amount"],
                    "reason": (
                        f"Invoice {nev['invoice_number_raw']} ({nev['transaction_type']}, ₹{nev['total_amount']:,.2f}) "
                        f"already recorded in '{old_doc_obj.filename}'."
                    ),
                })
            elif matched_ambig:
                old_doc_obj, oev, tax_diff, tot_diff, gst_diff = matched_ambig
                requires_ca_review = True
                ambiguous_invoice_rows.append({
                    "row_index": nev["row_index"],
                    "invoice_number": nev["invoice_number_raw"],
                    "invoice_number_norm": nev["invoice_number_norm"],
                    "transaction_type": nev["transaction_type"],
                    "old_total": oev["total_amount"],
                    "new_total": nev["total_amount"],
                    "matched_doc_id": old_doc_obj.id,
                    "matched_filename": old_doc_obj.filename,
                    "match_status": "AMBIGUOUS_OR_REVISED_INVOICE_CA_REVIEW",
                })
                matches.append({
                    "level": "LEVEL_3_DOCUMENT_IDENTITY",
                    "label": "Revised or ambiguous invoice",
                    "matched_doc_id": old_doc_obj.id,
                    "matched_filename": old_doc_obj.filename,
                    "invoice_number": nev["invoice_number_raw"],
                    "requires_ca_review": True,
                    "reason": (
                        f"Invoice {nev['invoice_number_raw']} matches existing reference in '{old_doc_obj.filename}' "
                        f"but differs in date or amount (₹{oev['total_amount']:,.2f} vs ₹{nev['total_amount']:,.2f}); CA review required."
                    ),
                })
            else:
                new_unique_invoice_rows.append(nev)

        total_ev = len(new_inv_events)
        dup_cnt = len(duplicate_invoice_rows)
        ambig_cnt = len(ambiguous_invoice_rows)
        if dup_cnt == total_ev and dup_cnt > 0 and ambig_cnt == 0:
            is_cross_format_invoice_duplicate = True
            highest_level = highest_level or "LEVEL_3_DOCUMENT_IDENTITY"
            highest_label = "Duplicate invoice across formats"
            primary_match_doc_id = primary_match_doc_id or duplicate_invoice_rows[0]["matched_doc_id"]
        elif dup_cnt > 0 or ambig_cnt > 0:
            requires_ca_review = True
            if highest_level is None:
                highest_level = "LEVEL_4_FINANCIAL_EVENT" if dup_cnt > 0 and new_unique_invoice_rows else "LEVEL_3_DOCUMENT_IDENTITY"
                highest_label = (
                    "Partial register overlap — CA review required"
                    if (dup_cnt > 0 and new_unique_invoice_rows)
                    else "Revised or ambiguous invoice — CA review required"
                )
                first_ref = (duplicate_invoice_rows or ambiguous_invoice_rows)[0]
                primary_match_doc_id = primary_match_doc_id or first_ref["matched_doc_id"]
                if ambig_cnt > 0 and dup_cnt == 0:
                    supersedes_doc_id = supersedes_doc_id or first_ref["matched_doc_id"]

    dedup_totals = {
        "unique_invoice_count": len(new_unique_invoice_rows),
        "duplicate_invoice_count": len(duplicate_invoice_rows),
        "ambiguous_invoice_count": len(ambiguous_invoice_rows),
        "deduplicated_taxable_amount": round(sum(float(r["taxable_amount"]) for r in new_unique_invoice_rows), 2),
        "deduplicated_total_amount": round(sum(float(r["total_amount"]) for r in new_unique_invoice_rows), 2),
        "duplicate_rows": duplicate_invoice_rows,
        "ambiguous_rows": ambiguous_invoice_rows,
        "unique_rows": new_unique_invoice_rows,
    }

    return {
        "normalized_content_hash": new_norm_hash,
        "identity_keys": new_ident,
        "duplicate_level": highest_level,
        "duplicate_label": highest_label,
        "is_duplicate_or_possible": highest_level in ("LEVEL_1_EXACT_HASH", "LEVEL_2_NORMALIZED_CONTENT") or is_cross_format_invoice_duplicate,
        "is_revision": highest_label == "Revised document",
        "requires_ca_review": requires_ca_review,
        "primary_match_doc_id": primary_match_doc_id,
        "supersedes_doc_id": supersedes_doc_id,
        "revision_diff": revision_diff,
        "invoice_deduplication": dedup_totals,
        "matches": matches,
    }
