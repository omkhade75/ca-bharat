"""
Phase 03 — Persistent Structured JSON & Excel Financial Data Service
Reuses Phase 01 local storage, Phase 02 extraction records, canonical tax engine,
and CAWorkpaperExcelGenerator without duplicating parsers or creating competing engines.

Implements:
- Task 1: Pydantic-validated per-document structured JSON in `02_extracted_json/`
          with Decimal / integer paise precision
- Task 2: Strict null semantics (unknown/missing/NA/unsupported/unresolved -> None;
          confirmed zero -> 0.0; explicit field status taxonomy; preserved conflicts)
- Task 3: Individual 6-sheet document Excel workbook in `03_extracted_excel/` with
          genuine Excel numeric/date cells, blank unknown cells, & formula-injection defense
- Task 4: Consolidated per-customer/AY JSON distinguishing raw data, normalized
          canonical financials, income events vs supporting evidence, reviewed values,
          and unresolved conflicts
- Task 6: SQLite artifact version/checksum/review-lock registration preventing silent
          overwrites of reviewed records across restarts
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import io
import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db.models import DBClientProfile, DBGeneratedArtifact, DBTaxCase, DBUploadedDocument
from ..db.repository import TaxpayerRepository
from ..parsers.structured_doc_extractor import sanitize_excel_formula_injection
from ..registry.statutory_versions import normalize_assessment_year
from ..services.document_validation import resolve_client_documents_for_engine
from ..services.storage_service import PrivateStorageService, sanitize_filename

SCHEMA_VERSION = "3.0.0"

_NA_TOKENS = {"", "null", "none", "n/a", "na", "nil", "-", "—", "nan"}
_DATE_FMTS = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d-%b-%Y",
    "%d %b %Y",
    "%d/%m/%y",
    "%d-%m-%y",
)

# Workbook styles (clean neutral styling matching CAWorkpaperExcelGenerator palette)
_HDR_FILL = PatternFill(start_color="0F2B46", end_color="0F2B46", fill_type="solid")
_SEC_FILL = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
_SUB_FILL = PatternFill(start_color="E8EEF5", end_color="E8EEF5", fill_type="solid")
_HDR_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_SEC_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
_BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
_REG_FONT = Font(name="Calibri", size=10, color="1E293B")
_MUTED_FONT = Font(name="Calibri", size=9, italic=True, color="475569")
_THIN_SIDE = Side(border_style="thin", color="CBD5E1")
_CELL_BORDER = Border(left=_THIN_SIDE, right=_THIN_SIDE, top=_THIN_SIDE, bottom=_THIN_SIDE)
_INR_FMT = "₹ #,##0.00"
_DATE_FMT = "yyyy-mm-dd"


# ==============================================================================
# DECIMAL / PAISE PRECISION & STRICT NULL HELPERS
# ==============================================================================


def to_decimal(val: Any) -> Optional[Decimal]:
    """Converts numeric/currency value to exact Decimal without coercing None to 0."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, Decimal):
        return None if (val.is_nan() or val.is_infinite()) else val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if isinstance(val, (int, float)):
        if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
            return None
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    s = str(val).strip()
    if s.lower() in _NA_TOKENS:
        return None
    cleaned = (
        s.replace("₹", "")
        .replace("Rs.", "")
        .replace("Rs", "")
        .replace("INR", "")
        .replace(",", "")
        .replace(" ", "")
        .strip()
    )
    if cleaned.lower() in _NA_TOKENS:
        return None
    if not re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", cleaned):
        return None
    try:
        return Decimal(cleaned).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return None


def to_paise(val: Any) -> Optional[int]:
    """Converts INR amount to exact integer paise; returns None if missing/unknown."""
    dec = to_decimal(val)
    if dec is None:
        return None
    return int((dec * 100).to_integral_value(rounding=ROUND_HALF_UP))


def paise_to_float(paise: Optional[int]) -> Optional[float]:
    if paise is None:
        return None
    dec = (Decimal(int(paise)) / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    val = float(dec)
    return 0.0 if val == 0 else val


def quantize_money(val: Any) -> Optional[float]:
    dec = to_decimal(val)
    if dec is None:
        return None
    out = float(dec)
    return 0.0 if out == 0 else out


def strict_null_clean(obj: Any, *, _key: str = "") -> Any:
    """
    Recursively enforces Task 2 strict null semantics:
    - Unknown / NaN / Inf / empty string / "null" / "N/A" -> None
    - Confirmed numeric 0 / 0.0 -> numeric 0.0 / 0 (never converted to null!)
    - Float values quantized via Decimal to prevent binary representation drift
    """
    if obj is None:
        return None
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, int):
        return obj
    if isinstance(obj, Decimal):
        if obj.is_nan() or obj.is_infinite():
            return None
        return float(obj.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        q = float(Decimal(str(obj)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        return 0.0 if q == 0 else q
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, str):
        stripped = obj.strip()
        if not stripped or stripped.lower() in ("null", "nan", "none"):
            return None
        return obj
    if isinstance(obj, dict):
        return {str(k): strict_null_clean(v, _key=str(k)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [strict_null_clean(v, _key=_key) for v in obj]
    return strict_null_clean(str(obj), _key=_key)


def json_dumps_strict(payload: Any) -> str:
    """Serializes JSON with allow_nan=False guaranteeing zero NaN/Infinity leakage."""
    return json.dumps(strict_null_clean(payload), indent=2, ensure_ascii=False, allow_nan=False, default=str)


def parse_excel_date(raw: Any) -> Optional[date]:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    txt = str(raw).strip()
    if not txt or txt.lower() in _NA_TOKENS:
        return None
    txt_head = txt.split("T", 1)[0].split(" ", 1)[0] if re.match(r"^\d{4}-\d{2}-\d{2}", txt) else txt
    for fmt in _DATE_FMTS:
        try:
            return datetime.strptime(txt_head, fmt).date()
        except ValueError:
            continue
    return None


def safe_excel_text(value: Any) -> Any:
    """Sanitizes untrusted string cells against Excel formula injection; preserves None as blank."""
    if value is None:
        return None
    if hasattr(value, "value"):
        value = value.value
    if isinstance(value, bool):
        return "YES" if value else "NO"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        return value
    if isinstance(value, (date, datetime)):
        return value.date() if isinstance(value, datetime) else value
    txt = str(value).strip()
    if not txt or txt.lower() in ("null", "nan"):
        return None
    return sanitize_excel_formula_injection(str(value))


# ==============================================================================
# VERSIONED PYDANTIC SCHEMAS (TASKS 1, 2, 4)
# ==============================================================================


class FieldStatusRecord(BaseModel):
    field_key: str
    label: str
    section: str
    value_type: str = "text"
    value: Any = None
    value_paise: Optional[int] = None
    status: str  # EXTRACTED | CONFIRMED_ZERO | UNKNOWN | MISSING_REQUIRED | NOT_APPLICABLE | UNSUPPORTED | UNRESOLVED_CONFLICT | CA_REVIEWED
    reason: Optional[str] = None
    candidates: Optional[List[Dict[str, Any]]] = None


class StructuredDocumentJSONSchema(BaseModel):
    schema_version: str = SCHEMA_VERSION
    customer_id: str
    case_id: Optional[str] = None
    assessment_year: str
    document_id: str
    document_type: str
    category: str
    version_number: int = 1
    original_filename: str
    sanitized_filename: str
    file_sha256: str = ""
    parser_version: str = "2.0.0-phase2"
    extraction_engine: str = "DETERMINISTIC_PDF"
    extraction_timestamp: str
    processing_status: str = "PARSED"
    review_status: str = "PENDING_REVIEW"
    extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    field_statuses: Dict[str, FieldStatusRecord] = Field(default_factory=dict)
    missing_fields: List[Dict[str, Any]] = Field(default_factory=list)
    financial_tables: List[Dict[str, Any]] = Field(default_factory=list)
    transactions: List[Dict[str, Any]] = Field(default_factory=list)
    source_evidence: List[Dict[str, Any]] = Field(default_factory=list)
    conflicts: List[Dict[str, Any]] = Field(default_factory=list)
    ca_corrections: Dict[str, Any] = Field(default_factory=dict)
    monetary_totals_paise: Dict[str, int] = Field(default_factory=dict)


class ConsolidatedCustomerJSONSchema(BaseModel):
    schema_version: str = SCHEMA_VERSION
    metadata: Dict[str, Any]
    customer_profile: Dict[str, Any]
    document_index: List[Dict[str, Any]]
    raw_extracted_data: Dict[str, Any]
    income_events_vs_supporting_evidence: Dict[str, Any]
    normalized_financial_information: Dict[str, Any]
    source_evidence: List[Dict[str, Any]]
    reviewed_values: Dict[str, Any]
    unresolved_conflicts: Dict[str, Any]
    monetary_summary_paise: Dict[str, int] = Field(default_factory=dict)


# ==============================================================================
# TASK 1 & TASK 2 — INDIVIDUAL DOCUMENT STRUCTURED PAYLOAD BUILDER
# ==============================================================================


def _resolve_doc_type(doc: DBUploadedDocument, extracted: Dict[str, Any]) -> str:
    cls_obj = extracted.get("classification") if isinstance(extracted.get("classification"), dict) else {}
    return str(
        cls_obj.get("document_type")
        or extracted.get("detected_classification")
        or extracted.get("document_subtype")
        or doc.category
        or "UNCLASSIFIED"
    ).upper()


def _classify_field_status(
    *,
    key: str,
    label: str,
    section: str,
    val: Any,
    vtype: str = "currency",
    required: bool = False,
    not_applicable: bool = False,
    unsupported: bool = False,
    corrected: Optional[Dict[str, Any]] = None,
    missing_reason: Optional[str] = None,
) -> FieldStatusRecord:
    cleaned = strict_null_clean(val)
    if corrected and isinstance(corrected, dict):
        eff = strict_null_clean(corrected.get("corrected_value"))
        paise = to_paise(eff) if vtype == "currency" else None
        return FieldStatusRecord(
            field_key=key,
            label=label,
            section=section,
            value_type=vtype,
            value=eff,
            value_paise=paise,
            status="CA_REVIEWED" if corrected.get("is_corrected") or corrected.get("review_status") == "VERIFIED" else "EXTRACTED",
            reason=corrected.get("correction_reason") or "CA reviewed",
        )
    if unsupported:
        return FieldStatusRecord(
            field_key=key,
            label=label,
            section=section,
            value_type=vtype,
            value=None,
            value_paise=None,
            status="UNSUPPORTED",
            reason=missing_reason or "Not supported by parser or source format",
        )
    if not_applicable:
        return FieldStatusRecord(
            field_key=key,
            label=label,
            section=section,
            value_type=vtype,
            value=None,
            value_paise=None,
            status="NOT_APPLICABLE",
            reason=missing_reason or "Not applicable for this document type",
        )
    if cleaned is None:
        return FieldStatusRecord(
            field_key=key,
            label=label,
            section=section,
            value_type=vtype,
            value=None,
            value_paise=None,
            status="MISSING_REQUIRED" if required else "UNKNOWN",
            reason=missing_reason or ("Required field missing in source document" if required else "Not present or blank in source document"),
        )
    if vtype == "currency":
        paise = to_paise(cleaned)
        if paise == 0:
            return FieldStatusRecord(
                field_key=key,
                label=label,
                section=section,
                value_type=vtype,
                value=0.0,
                value_paise=0,
                status="CONFIRMED_ZERO",
                reason="Explicitly reported as zero in source document",
            )
        return FieldStatusRecord(
            field_key=key,
            label=label,
            section=section,
            value_type=vtype,
            value=paise_to_float(paise),
            value_paise=paise,
            status="EXTRACTED",
        )
    return FieldStatusRecord(
        field_key=key,
        label=label,
        section=section,
        value_type=vtype,
        value=cleaned,
        value_paise=None,
        status="EXTRACTED",
    )


def _extract_tables_and_transactions(
    doc_type: str,
    extracted: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    tables: List[Dict[str, Any]] = []
    txns: List[Dict[str, Any]] = []
    if not isinstance(extracted, dict):
        return tables, txns

    # Form 16 Part A
    pa = extracted.get("part_a") if isinstance(extracted.get("part_a"), dict) else None
    if pa:
        if pa.get("quarters"):
            tables.append({"table_name": "form16_part_a_quarters", "rows": strict_null_clean(pa["quarters"])})
        if pa.get("bin_records"):
            tables.append({"table_name": "form16_part_a_bin_records", "rows": strict_null_clean(pa["bin_records"])})
            for idx, b in enumerate(pa["bin_records"], 1):
                txns.append({
                    "row_number": b.get("sl_no") or idx,
                    "date": b.get("transfer_voucher_date"),
                    "description": f"Form 24G Book Adjustment ({b.get('form_24g_receipt') or ''})",
                    "reference": b.get("ddo_serial") or b.get("form_24g_receipt"),
                    "debit": None,
                    "credit": quantize_money(b.get("tax_deposited")),
                    "amount": quantize_money(b.get("tax_deposited")),
                    "balance": None,
                    "page_number": b.get("page_number"),
                    "table_row": b.get("table_row"),
                    "status": b.get("matching_status") or "EXTRACTED",
                })
        if pa.get("cin_records"):
            tables.append({"table_name": "form16_part_a_cin_records", "rows": strict_null_clean(pa["cin_records"])})

    # Form 16 Part B
    pb = extracted.get("part_b") if isinstance(extracted.get("part_b"), dict) else None
    if pb:
        if pb.get("chapter_via_schedule"):
            tables.append({"table_name": "form16_part_b_chapter_via_schedule", "rows": strict_null_clean(pb["chapter_via_schedule"])})
        if pb.get("employer_reported_tax_computation"):
            tables.append({
                "table_name": "form16_employer_reported_tax_computation",
                "rows": [strict_null_clean(pb["employer_reported_tax_computation"])],
            })

    # Form 16A (Non-Salary TDS)
    f16a = extracted.get("form_16a") if isinstance(extracted.get("form_16a"), dict) else None
    if f16a:
        if f16a.get("quarters"):
            tables.append({"table_name": "form16a_quarters", "rows": strict_null_clean(f16a["quarters"])})
        if f16a.get("payment_transactions"):
            tables.append({"table_name": "form16a_payment_transactions", "rows": strict_null_clean(f16a["payment_transactions"])})
            for idx, pt in enumerate(f16a["payment_transactions"], 1):
                txns.append({
                    "row_number": pt.get("sl_no") or idx,
                    "date": pt.get("payment_date"),
                    "description": pt.get("nature_of_payment") or f"Section {pt.get('section') or '194A'} Payment",
                    "reference": pt.get("deductee_reference") or pt.get("section"),
                    "debit": None,
                    "credit": quantize_money(pt.get("amount_paid_credited")),
                    "amount": quantize_money(pt.get("amount_paid_credited")),
                    "balance": None,
                    "page_number": pt.get("page_number"),
                    "table_row": pt.get("table_row"),
                    "status": "NON_SALARY_TDS",
                })
        if f16a.get("cin_challans"):
            tables.append({"table_name": "form16a_cin_challans", "rows": strict_null_clean(f16a["cin_challans"])})

    # Form 26AS
    if extracted.get("tds_salary_part_a"):
        tables.append({"table_name": "form26as_part_i_salary", "rows": strict_null_clean(extracted["tds_salary_part_a"])})
    if extracted.get("tds_non_salary_part_b"):
        tables.append({"table_name": "form26as_part_ii_non_salary", "rows": strict_null_clean(extracted["tds_non_salary_part_b"])})
    if extracted.get("transactions") and "FORM_26AS" in doc_type:
        tables.append({"table_name": "form26as_transactions", "rows": strict_null_clean(extracted["transactions"])})
        for idx, tr in enumerate(extracted["transactions"], 1):
            txns.append({
                "row_number": idx,
                "date": tr.get("transaction_date") or tr.get("booking_date"),
                "description": f"{tr.get('deductor_name') or ''} (Sec {tr.get('section') or ''})".strip(),
                "reference": f"{tr.get('deductor_tan') or ''} | {tr.get('booking_status') or ''}".strip(" |"),
                "debit": None,
                "credit": quantize_money(tr.get("amount_paid_credited")),
                "amount": quantize_money(tr.get("tds_deposited") if tr.get("tds_deposited") is not None else tr.get("tax_deducted")),
                "balance": None,
                "page_number": tr.get("page_number"),
                "table_row": tr.get("table_row"),
                "status": tr.get("booking_status") or "EXTRACTED",
            })

    # AIS / TIS
    if extracted.get("tds_tcs_entries"):
        tables.append({"table_name": "ais_part_b1_tds_tcs", "rows": strict_null_clean(extracted["tds_tcs_entries"])})
    if extracted.get("sft_entries"):
        tables.append({"table_name": "ais_part_b2_sft", "rows": strict_null_clean(extracted["sft_entries"])})
    if extracted.get("tis_source_wise_summary"):
        tables.append({"table_name": "tis_source_wise_summary", "rows": strict_null_clean(extracted["tis_source_wise_summary"])})
    if extracted.get("items") and not extracted.get("tds_tcs_entries") and not extracted.get("tis_source_wise_summary"):
        tables.append({"table_name": "ais_tis_items", "rows": strict_null_clean(extracted["items"])})

    # Bank Statement
    if doc_type == "BANK_STATEMENT" and extracted.get("transactions"):
        tables.append({"table_name": "bank_statement_transactions", "rows": strict_null_clean(extracted["transactions"])})
        for idx, tr in enumerate(extracted["transactions"], 1):
            deb = quantize_money(tr.get("debit"))
            crd = quantize_money(tr.get("credit"))
            bal = quantize_money(tr.get("balance"))
            txns.append({
                "row_number": tr.get("row_number") or idx,
                "date": tr.get("date"),
                "description": tr.get("narration"),
                "reference": tr.get("reference"),
                "debit": deb,
                "credit": crd,
                "amount": crd if crd is not None else deb,
                "balance": bal,
                "page_number": tr.get("page_number"),
                "table_row": tr.get("table_row"),
                "status": "RECONCILED" if extracted.get("running_balance_reconciled") else "EXTRACTED",
            })

    # Interest Certificate & FD Advice
    if extracted.get("term_deposit_interest"):
        tables.append({"table_name": "term_deposit_interest", "rows": strict_null_clean(extracted["term_deposit_interest"])})
    if extracted.get("savings_interest_credits"):
        tables.append({"table_name": "savings_interest_credits", "rows": strict_null_clean(extracted["savings_interest_credits"])})
        for idx, sc in enumerate(extracted["savings_interest_credits"], 1):
            txns.append({
                "row_number": idx,
                "date": sc.get("credit_date"),
                "description": "Quarterly Savings Bank Interest Credit",
                "reference": extracted.get("account_number"),
                "debit": None,
                "credit": quantize_money(sc.get("amount")),
                "amount": quantize_money(sc.get("amount")),
                "balance": None,
                "page_number": 1,
                "table_row": sc.get("table_row"),
                "status": "EXTRACTED",
            })

    # Salary Slip
    if isinstance(extracted.get("earnings"), dict) or isinstance(extracted.get("deductions"), dict):
        earn_rows = [{"component": k, "type": "EARNING", "amount": quantize_money(v)} for k, v in (extracted.get("earnings") or {}).items()]
        ded_rows = [{"component": k, "type": "DEDUCTION", "amount": quantize_money(v)} for k, v in (extracted.get("deductions") or {}).items()]
        tables.append({"table_name": "salary_slip_breakup", "rows": earn_rows + ded_rows})

    # GPF Statement
    if extracted.get("monthly_contributions"):
        tables.append({"table_name": "gpf_monthly_contributions", "rows": strict_null_clean(extracted["monthly_contributions"])})
        for idx, mc in enumerate(extracted["monthly_contributions"], 1):
            txns.append({
                "row_number": idx,
                "date": mc.get("pay_month"),
                "description": "GPF Monthly Subscription",
                "reference": extracted.get("gpf_reference"),
                "debit": None,
                "credit": quantize_money(mc.get("subscription")),
                "amount": quantize_money(mc.get("subscription")),
                "balance": None,
                "page_number": 1,
                "table_row": mc.get("table_row"),
                "status": "EXTRACTED",
            })

    # Supporting reconciliation note items / Spreadsheets / Line items
    if extracted.get("items") and "NOTE" in str(extracted.get("document_subtype") or "") or extracted.get("difference_to_resolve") is not None:
        if extracted.get("items"):
            tables.append({"table_name": "reconciliation_note_items", "rows": strict_null_clean(extracted["items"])})
    if extracted.get("line_items") and not tables:
        tables.append({"table_name": "extracted_line_items", "rows": strict_null_clean(extracted["line_items"])})
        for idx, li in enumerate(extracted["line_items"], 1):
            txns.append({
                "row_number": idx,
                "date": li.get("date"),
                "description": li.get("description") or li.get("label") or li.get("category"),
                "reference": li.get("location") or li.get("worksheet_cell"),
                "debit": None,
                "credit": quantize_money(li.get("amount")),
                "amount": quantize_money(li.get("amount")),
                "balance": None,
                "page_number": li.get("page_number"),
                "table_row": li.get("table_row"),
                "status": "EXTRACTED",
            })
    elif extracted.get("rows") and extracted.get("headers") and not tables:
        headers = [str(h) for h in extracted["headers"]]
        dict_rows = []
        for r in extracted["rows"]:
            if isinstance(r, list):
                dict_rows.append({headers[i] if i < len(headers) else f"col_{i+1}": strict_null_clean(v) for i, v in enumerate(r)})
            elif isinstance(r, dict):
                dict_rows.append(strict_null_clean(r))
        if dict_rows:
            tables.append({"table_name": "spreadsheet_rows", "rows": dict_rows})

    return tables, txns


def _collect_field_statuses(
    *,
    doc: DBUploadedDocument,
    doc_type: str,
    extracted: Dict[str, Any],
    corrections: Dict[str, Any],
) -> Tuple[Dict[str, FieldStatusRecord], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, int]]:
    statuses: Dict[str, FieldStatusRecord] = {}
    missing_fields: List[Dict[str, Any]] = []
    conflicts: List[Dict[str, Any]] = []
    paise_totals: Dict[str, int] = {}

    is_failed = (doc.processing_status or "").upper() in ("PARSING_FAILED", "UNSUPPORTED_TYPE", "MANUAL_REVIEW_REQUIRED")

    def add_field(
        key: str,
        label: str,
        section: str,
        val: Any,
        *,
        vtype: str = "currency",
        required: bool = False,
        na: bool = False,
        unsup: bool = False,
        reason: Optional[str] = None,
    ) -> None:
        corr = corrections.get(key) or corrections.get(key.split(".")[-1])
        rec = _classify_field_status(
            key=key,
            label=label,
            section=section,
            val=val,
            vtype=vtype,
            required=required,
            not_applicable=na,
            unsupported=unsup or (is_failed and val is None),
            corrected=corr,
            missing_reason=reason,
        )
        statuses[key] = rec
        if rec.value_paise is not None:
            paise_totals[key] = rec.value_paise
        if rec.status in ("MISSING_REQUIRED", "UNKNOWN", "UNSUPPORTED"):
            missing_fields.append({
                "field_key": key,
                "label": label,
                "section": section,
                "status": rec.status,
                "reason": rec.reason,
            })

    if doc_type in ("FORM_16_PART_A", "COMBINED_FORM_16") or (isinstance(extracted.get("part_a"), dict) and extracted.get("part_a")):
        pa = extracted.get("part_a") or {}
        ann = pa.get("reported_annual_totals") or {}
        add_field("part_a.certificate_no", "Certificate Number", "Part A", pa.get("certificate_no"), vtype="text", required=True)
        add_field("part_a.employer_name", "Employer Name", "Part A", pa.get("employer_name"), vtype="text", required=True)
        add_field("part_a.employer_tan", "Employer TAN", "Part A", pa.get("employer_tan"), vtype="text", required=True)
        add_field("part_a.employee_name", "Employee Name", "Part A", pa.get("employee_name"), vtype="text", required=True)
        add_field("part_a.employee_pan", "Employee PAN", "Part A", pa.get("employee_pan"), vtype="text", required=True)
        add_field("part_a.period_from", "Employment Period From", "Part A", pa.get("period_from"), vtype="date")
        add_field("part_a.period_to", "Employment Period To", "Part A", pa.get("period_to"), vtype="date")
        add_field("part_a.reported_annual_totals.amount_paid_credited", "Annual Amount Paid / Credited", "Part A", ann.get("amount_paid_credited"), vtype="currency")
        add_field("part_a.total_tax_deducted", "Total Salary TDS Deducted", "Part A", pa.get("total_tax_deducted"), vtype="currency", required=True)
        add_field("part_a.total_tax_deposited", "Total Salary TDS Deposited", "Part A", pa.get("total_tax_deposited"), vtype="currency", required=True)

    if doc_type in ("FORM_16_PART_B", "COMBINED_FORM_16") or (isinstance(extracted.get("part_b"), dict) and extracted.get("part_b")):
        pb = extracted.get("part_b") or {}
        sal_opt = pb.get("salary_components_optional") or {}
        emp_tax = pb.get("employer_reported_tax_computation") or {}
        add_field("part_b.salary_us_17_1", "Salary u/s 17(1)", "Part B", pb.get("salary_us_17_1"), vtype="currency", required=True)
        add_field("part_b.perquisites_us_17_2", "Perquisites u/s 17(2)", "Part B", pb.get("perquisites_us_17_2"), vtype="currency")
        add_field("part_b.profits_in_lieu_us_17_3", "Profits in Lieu u/s 17(3)", "Part B", pb.get("profits_in_lieu_us_17_3"), vtype="currency")
        add_field("part_b.gross_salary", "Gross Salary", "Part B", pb.get("gross_salary"), vtype="currency", required=True)
        add_field("part_b.standard_deduction_us_16ia", "Standard Deduction u/s 16(ia)", "Part B", pb.get("standard_deduction_us_16ia"), vtype="currency")
        add_field("part_b.professional_tax_us_16iii", "Professional Tax u/s 16(iii)", "Part B", pb.get("professional_tax_us_16iii"), vtype="currency")
        add_field("part_b.income_chargeable_under_salaries", "Income Chargeable Under Salaries", "Part B", pb.get("income_chargeable_under_salaries"), vtype="currency", required=True)
        add_field("part_b.total_chapter_via", "Total Chapter VI-A Deductions", "Part B", pb.get("total_chapter_via"), vtype="currency")
        add_field("part_b.total_taxable_income", "Employer Reported Taxable Income", "Part B", pb.get("total_taxable_income"), vtype="currency")
        add_field("part_b.net_tax_payable", "Employer Reported Net Tax Payable", "Part B", emp_tax.get("net_tax_payable") if emp_tax else pb.get("net_tax_payable"), vtype="currency")
        add_field("part_b.salary_components_optional.basic_pay", "Basic Pay (Optional Breakup in Form 16 Part B)", "Part B Optional", sal_opt.get("basic_pay"), vtype="currency", reason="Not itemized separately in statutory Form 16 Part B")
        add_field("part_b.salary_components_optional.dearness_allowance", "Dearness Allowance (Optional Breakup)", "Part B Optional", sal_opt.get("dearness_allowance"), vtype="currency", reason="Not itemized separately in statutory Form 16 Part B")

    if doc_type == "FORM_16A" or isinstance(extracted.get("form_16a"), dict):
        f16a = extracted.get("form_16a") or {}
        add_field("form_16a.certificate_reference", "Form 16A Certificate Reference", "Form 16A", extracted.get("certificate_reference") or f16a.get("certificate_reference"), vtype="text", required=True)
        add_field("form_16a.deductor_name", "Deductor Name", "Form 16A", f16a.get("deductor_name"), vtype="text", required=True)
        add_field("form_16a.deductor_tan", "Deductor TAN", "Form 16A", f16a.get("deductor_tan"), vtype="text", required=True)
        add_field("form_16a.section", "TDS Section (Non-Salary)", "Form 16A", f16a.get("section"), vtype="text", required=True)
        add_field("form_16a.amount_paid_credited", "Gross Amount Paid / Credited", "Form 16A", f16a.get("amount_paid_credited"), vtype="currency", required=True)
        add_field("form_16a.tax_deducted", "Non-Salary TDS Deducted", "Form 16A", f16a.get("tax_deducted"), vtype="currency", required=True)
        add_field("form_16a.tax_deposited", "Non-Salary TDS Deposited", "Form 16A", f16a.get("tax_deposited"), vtype="currency", required=True)

    if doc_type == "FORM_26AS" or "tds_salary_part_a" in extracted or "statement_version" in extracted:
        add_field("form26as.pan", "Assessee PAN", "Form 26AS", extracted.get("pan"), vtype="text", required=True)
        add_field("form26as.taxpayer_name", "Taxpayer Name", "Form 26AS", extracted.get("taxpayer_name"), vtype="text")
        add_field("form26as.statement_version", "Statement Version", "Form 26AS", extracted.get("statement_version"), vtype="text")
        add_field("form26as.statement_as_on", "Statement As On Date", "Form 26AS", extracted.get("statement_as_on"), vtype="date")
        add_field("form26as.total_tax_deducted", "Total TDS Deducted", "Form 26AS", extracted.get("total_tax_deducted"), vtype="currency")
        add_field("form26as.total_tax_deposited", "Total TDS Deposited", "Form 26AS", extracted.get("total_tax_deposited"), vtype="currency")
        add_field("form26as.total_tds_credit_claimed", "Effective TDS Credit Claimed", "Form 26AS", extracted.get("total_tds_credit_claimed"), vtype="currency", required=True)

    if doc_type in ("AIS", "TIS") or extracted.get("source_type") in ("AIS", "TIS"):
        add_field("ais_tis.source_type", "Source Statement Type", "AIS/TIS", extracted.get("source_type"), vtype="text", required=True)
        add_field("ais_tis.pan", "Assessee PAN", "AIS/TIS", extracted.get("pan"), vtype="text", required=True)
        add_field("ais_tis.total_reported_income", "Non-Overlapping Total Reported Income", "AIS/TIS", extracted.get("total_reported_income"), vtype="currency", required=True)
        add_field("ais_tis.total_tds_reported", "Total TDS Reported", "AIS/TIS", extracted.get("total_tds_reported"), vtype="currency")
        for sft in extracted.get("sft_entries") or []:
            if sft.get("overlaps_with"):
                conflicts.append({
                    "conflict_type": "OVERLAPPING_EVIDENCE_LINE",
                    "primary_code": sft.get("overlaps_with"),
                    "secondary_code": sft.get("info_code"),
                    "amount": quantize_money(sft.get("reported_value")),
                    "note": f"SFT entry {sft.get('info_code')} overlaps with {sft.get('overlaps_with')} — excluded from additive sum.",
                })

    if doc_type == "BANK_STATEMENT" or "opening_balance" in extracted:
        add_field("bank.account_holder", "Account Holder", "Bank Statement", extracted.get("account_holder"), vtype="text", required=True)
        add_field("bank.account_number", "Account Number", "Bank Statement", extracted.get("account_number"), vtype="text", required=True)
        add_field("bank.opening_balance", "Opening Balance", "Bank Statement", extracted.get("opening_balance"), vtype="currency", required=True)
        add_field("bank.closing_balance", "Closing Balance", "Bank Statement", extracted.get("closing_balance"), vtype="currency", required=True)
        add_field("bank.total_credits", "Total Credits", "Bank Statement", extracted.get("total_credits"), vtype="currency")
        add_field("bank.total_debits", "Total Debits", "Bank Statement", extracted.get("total_debits"), vtype="currency")
        add_field("bank.salary_credits_identified", "Salary Credits Identified", "Bank Statement", extracted.get("salary_credits_identified"), vtype="currency")
        add_field("bank.savings_interest_credits_identified", "Savings Interest Credits Identified", "Bank Statement", extracted.get("savings_interest_credits_identified"), vtype="currency")
        add_field("bank.non_income_fd_principal_transfers", "Non-Income FD Principal Transfers", "Bank Statement", extracted.get("non_income_fd_principal_transfers"), vtype="currency")

    if doc_type == "BANK_INTEREST_CERTIFICATE" or "fd_gross_interest" in extracted:
        add_field("interest_cert.customer_name", "Customer Name", "Interest Certificate", extracted.get("customer_name"), vtype="text")
        add_field("interest_cert.fd_gross_interest", "FD Gross Interest", "Interest Certificate", extracted.get("fd_gross_interest"), vtype="currency")
        add_field("interest_cert.savings_interest_total", "Savings Bank Interest Total", "Interest Certificate", extracted.get("savings_interest_total"), vtype="currency")
        add_field("interest_cert.total_gross_interest", "Total Gross Interest", "Interest Certificate", extracted.get("total_gross_interest"), vtype="currency", required=True)
        add_field("interest_cert.total_tds", "Total TDS Deducted", "Interest Certificate", extracted.get("total_tds"), vtype="currency")
        add_field("interest_cert.net_interest_credited", "Net Interest Credited", "Interest Certificate", extracted.get("net_interest_credited"), vtype="currency")

    if doc_type == "FIXED_DEPOSIT_ADVICE" or "deposit_reference" in extracted:
        add_field("fd.deposit_reference", "Deposit Reference", "Fixed Deposit Advice", extracted.get("deposit_reference"), vtype="text", required=True)
        add_field("fd.deposit_date", "Deposit Date", "Fixed Deposit Advice", extracted.get("deposit_date"), vtype="date")
        add_field("fd.maturity_date", "Maturity Date", "Fixed Deposit Advice", extracted.get("maturity_date"), vtype="date")
        add_field("fd.principal_amount", "FD Principal Amount (Non-Income)", "Fixed Deposit Advice", extracted.get("principal_amount"), vtype="currency", required=True)
        add_field("fd.fy_gross_interest", "FY Gross FD Interest", "Fixed Deposit Advice", extracted.get("fy_gross_interest"), vtype="currency")
        add_field("fd.tds_on_annual_payout", "TDS on Annual Payout", "Fixed Deposit Advice", extracted.get("tds_on_annual_payout"), vtype="currency")

    if doc_type == "SALARY_SLIP" or isinstance(extracted.get("earnings"), dict):
        earn = extracted.get("earnings") or {}
        ded = extracted.get("deductions") or {}
        add_field("salary_slip.pay_month", "Pay Month", "Salary Slip", extracted.get("pay_month"), vtype="text", required=True)
        add_field("salary_slip.pay_date", "Pay Date", "Salary Slip", extracted.get("pay_date"), vtype="date")
        add_field("salary_slip.basic_pay", "Basic Pay", "Salary Slip", earn.get("basic_pay"), vtype="currency")
        add_field("salary_slip.dearness_allowance", "Dearness Allowance", "Salary Slip", earn.get("dearness_allowance"), vtype="currency")
        add_field("salary_slip.hra", "HRA", "Salary Slip", earn.get("hra"), vtype="currency")
        add_field("salary_slip.other_taxable_allowance", "Other Taxable Allowance", "Salary Slip", earn.get("other_taxable_allowance"), vtype="currency")
        add_field("salary_slip.gross_salary", "Gross Salary", "Salary Slip", extracted.get("gross_salary") or earn.get("gross_earnings"), vtype="currency", required=True)
        add_field("salary_slip.gpf_subscription", "GPF Subscription", "Salary Slip", extracted.get("gpf_subscription") or ded.get("gpf_subscription"), vtype="currency")
        add_field("salary_slip.professional_tax", "Professional Tax", "Salary Slip", extracted.get("professional_tax") or ded.get("professional_tax"), vtype="currency")
        add_field("salary_slip.tds_deducted", "TDS Deducted", "Salary Slip", extracted.get("tds_deducted") or ded.get("income_tax_tds"), vtype="currency")
        add_field("salary_slip.net_pay_credited", "Net Pay Credited", "Salary Slip", extracted.get("net_pay_credited"), vtype="currency", required=True)

    if doc_type == "GPF_STATEMENT" or "total_subscription" in extracted:
        add_field("gpf.gpf_reference", "GPF Account Reference", "GPF Statement", extracted.get("gpf_reference"), vtype="text", required=True)
        add_field("gpf.total_subscription", "Total Annual GPF Subscription", "GPF Statement", extracted.get("total_subscription"), vtype="currency", required=True)

    if "difference_to_resolve" in extracted:
        add_field("reconciliation_note.march_tds_initial", "March TDS (Initial 26AS)", "Correction Note", extracted.get("march_tds_initial"), vtype="currency")
        add_field("reconciliation_note.march_tds_corrected", "March TDS (Corrected 26AS)", "Correction Note", extracted.get("march_tds_corrected"), vtype="currency")
        add_field("reconciliation_note.difference_to_resolve", "TDS Difference to Resolve", "Correction Note", extracted.get("difference_to_resolve"), vtype="currency")

    # Generic line-item totals for GST / Business / Financial statements / Spreadsheets if not covered above
    if not statuses and isinstance(extracted.get("normalized_financials"), dict):
        for k, v in extracted["normalized_financials"].items():
            add_field(f"normalized.{k}", k.replace("_", " ").title(), "Normalized Financials", v, vtype="currency" if isinstance(v, (int, float)) or v is None else "text")

    if not statuses and is_failed:
        add_field(
            "document.extraction_status",
            "Document Extraction Error",
            "Processing",
            None,
            vtype="text",
            required=True,
            unsup=True,
            reason=str(extracted.get("error") or extracted.get("message") or f"Document failed parsing ({doc.processing_status})"),
        )

    return statuses, missing_fields, conflicts, paise_totals


def build_structured_document_payload(
    *,
    doc: DBUploadedDocument,
    assessment_year: str,
) -> StructuredDocumentJSONSchema:
    extracted = {}
    if doc.extracted_data_json:
        try:
            extracted = json.loads(doc.extracted_data_json) or {}
        except Exception:
            extracted = {}
    citations = []
    if doc.citations_json:
        try:
            citations = json.loads(doc.citations_json) or []
        except Exception:
            citations = []
    corrections = {}
    if doc.corrected_fields_json:
        try:
            corrections = json.loads(doc.corrected_fields_json) or {}
        except Exception:
            corrections = {}

    doc_type = _resolve_doc_type(doc, extracted)
    statuses, missing_fields, conflicts, paise_totals = _collect_field_statuses(
        doc=doc,
        doc_type=doc_type,
        extracted=extracted,
        corrections=corrections,
    )
    tables, txns = _extract_tables_and_transactions(doc_type, extracted)
    evidence = strict_null_clean(extracted.get("field_evidence") or [])
    if not evidence and citations:
        evidence = strict_null_clean(citations)
    for ev in evidence:
        if isinstance(ev, dict) and not ev.get("document_id"):
            ev["document_id"] = doc.id

    cleaned_extracted = strict_null_clean(
        {
            k: v
            for k, v in extracted.items()
            if k not in ("field_evidence",)
        }
    )

    ts = (
        doc.uploaded_at.isoformat()
        if getattr(doc, "uploaded_at", None)
        else datetime.now(timezone.utc).isoformat()
    )
    return StructuredDocumentJSONSchema(
        schema_version=SCHEMA_VERSION,
        customer_id=doc.client_id or doc.client_pan,
        case_id=doc.case_id,
        assessment_year=normalize_assessment_year(assessment_year or doc.assessment_year or "2026-27"),
        document_id=doc.id,
        document_type=doc_type,
        category=str(doc.category or "OTHER_PROOF"),
        version_number=int(doc.version_number or 1),
        original_filename=doc.original_filename or doc.filename,
        sanitized_filename=doc.filename,
        file_sha256=doc.file_hash_sha256 or "",
        parser_version=str(extracted.get("parser_version") or "2.0.0-phase2"),
        extraction_engine=str(doc.extraction_engine or "DETERMINISTIC_PDF"),
        extraction_timestamp=ts,
        processing_status=str(doc.processing_status or "PARSED"),
        review_status=str(doc.ca_review_status or "PENDING_REVIEW"),
        extracted_fields=cleaned_extracted if isinstance(cleaned_extracted, dict) else {},
        field_statuses=statuses,
        missing_fields=missing_fields,
        financial_tables=tables,
        transactions=txns,
        source_evidence=evidence if isinstance(evidence, list) else [],
        conflicts=conflicts,
        ca_corrections=strict_null_clean(corrections) or {},
        monetary_totals_paise=paise_totals,
    )


# ==============================================================================
# TASK 3 — INDIVIDUAL DOCUMENT EXCEL GENERATOR (6 SHEETS)
# ==============================================================================


def _style_doc_banner(ws, title: str, col_count: int, subtitle: str) -> int:
    last_col = get_column_letter(max(2, col_count))
    ws.views.sheetView[0].showGridLines = True
    ws.merge_cells(f"A1:{last_col}1")
    ws["A1"] = safe_excel_text(title)
    ws["A1"].font = _HDR_FONT
    ws["A1"].fill = _HDR_FILL
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 24
    ws.merge_cells(f"A2:{last_col}2")
    ws["A2"] = safe_excel_text(subtitle)
    ws["A2"].font = _MUTED_FONT
    ws["A2"].fill = _SUB_FILL
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 18
    return 4


def _write_doc_headers(ws, row: int, headers: List[str], right_cols: Optional[set] = None) -> None:
    rc = right_cols or set()
    ws.row_dimensions[row].height = 22
    for idx, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=idx, value=safe_excel_text(h))
        c.font = _SEC_FONT
        c.fill = _SEC_FILL
        c.border = _CELL_BORDER
        c.alignment = Alignment(horizontal="right" if idx in rc else "left", vertical="center", wrap_text=True)
    ws.freeze_panes = f"A{row + 1}"


def _autosize_sheet(ws, col_count: int) -> None:
    for c_idx in range(1, col_count + 1):
        col_letter = get_column_letter(c_idx)
        max_len = 12
        for cell in ws[col_letter]:
            if cell.row in (1, 2):
                continue
            txt = str(cell.value or "")
            max_len = max(max_len, min(len(txt) + 3, 46))
        ws.column_dimensions[col_letter].width = max_len


def _write_typed_cell(ws, row: int, col: int, raw_val: Any, vtype: str = "text") -> None:
    """Writes genuine Excel numeric or date cells cleanly; None stays BLANK; strings are injection-sanitized."""
    c = ws.cell(row=row, column=col)
    c.border = _CELL_BORDER
    c.font = _REG_FONT
    if raw_val is None:
        c.value = None
        return
    if vtype == "date":
        dt = parse_excel_date(raw_val)
        if dt is not None:
            c.value = dt
            c.number_format = _DATE_FMT
            c.alignment = Alignment(horizontal="center", vertical="center")
            return
    if vtype == "currency":
        num = quantize_money(raw_val)
        if num is not None:
            c.value = num
            c.number_format = _INR_FMT
            c.alignment = Alignment(horizontal="right", vertical="center")
            return
        c.value = None
        return
    if isinstance(raw_val, (int, float)) and not isinstance(raw_val, bool):
        if isinstance(raw_val, float) and (math.isnan(raw_val) or math.isinf(raw_val)):
            c.value = None
        else:
            c.value = raw_val
            c.alignment = Alignment(horizontal="right", vertical="center")
        return
    c.value = safe_excel_text(raw_val)
    c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)


def build_individual_document_excel_bytes(payload: StructuredDocumentJSONSchema) -> bytes:
    """Creates a clean 6-sheet openpyxl workbook for one extracted document."""
    wb = Workbook()
    wb.remove(wb.active)
    sub = f"Customer: {payload.customer_id} | AY {payload.assessment_year} | Doc: {payload.document_id} | Type: {payload.document_type}"

    # 1. Document Metadata
    ws_meta = wb.create_sheet(title="Document Metadata")
    r = _style_doc_banner(ws_meta, f"DOCUMENT METADATA — {payload.original_filename}", 3, sub)
    _write_doc_headers(ws_meta, r, ["Attribute", "Value", "Notes"])
    r += 1
    meta_rows = [
        ("Customer ID", payload.customer_id, "text", "Tenant-isolated customer identifier"),
        ("Case ID", payload.case_id, "text", "Tax assessment case ID"),
        ("Assessment Year", payload.assessment_year, "text", "Statutory AY"),
        ("Document ID", payload.document_id, "text", "Unique uploaded document ID"),
        ("Document Type", payload.document_type, "text", "Content-first classified type"),
        ("Category", payload.category, "text", "Storage/Checklist category"),
        ("Version Number", payload.version_number, "int", "Immutable upload version"),
        ("Original Filename", payload.original_filename, "text", "Uploaded filename"),
        ("File SHA-256", payload.file_sha256, "text", "Cryptographic content digest"),
        ("Parser Version", payload.parser_version, "text", "Deterministic parser release"),
        ("Extraction Engine", payload.extraction_engine, "text", "Local offline extractor"),
        ("Extraction Timestamp", payload.extraction_timestamp, "text", "UTC ISO timestamp"),
        ("Processing Status", payload.processing_status, "text", "PARSED / PARSING_FAILED / UNSUPPORTED"),
        ("Review Status", payload.review_status, "text", "CA review state"),
    ]
    for k, v, vt, note in meta_rows:
        _write_typed_cell(ws_meta, r, 1, k, "text")
        ws_meta.cell(row=r, column=1).font = _BOLD_FONT
        _write_typed_cell(ws_meta, r, 2, v, vt if vt in ("text", "date", "currency") else "text")
        _write_typed_cell(ws_meta, r, 3, note, "text")
        r += 1
    _autosize_sheet(ws_meta, 3)

    # 2. Extracted Fields
    ws_flds = wb.create_sheet(title="Extracted Fields")
    r = _style_doc_banner(ws_flds, "EXTRACTED FIELDS (STRICT NULL & NUMERIC TYPING)", 6, sub)
    _write_doc_headers(ws_flds, r, ["Field Key", "Section", "Label", "Value", "Status", "Reason / Notes"], right_cols={4})
    r += 1
    if not payload.field_statuses:
        _write_typed_cell(ws_flds, r, 1, "NONE", "text")
        _write_typed_cell(ws_flds, r, 2, "-", "text")
        _write_typed_cell(ws_flds, r, 3, "No structured scalar fields populated", "text")
        _write_typed_cell(ws_flds, r, 4, None, "currency")
        _write_typed_cell(ws_flds, r, 5, payload.processing_status, "text")
        _write_typed_cell(ws_flds, r, 6, "See Financial Tables or Extraction Issues", "text")
        r += 1
    else:
        for fs in payload.field_statuses.values():
            _write_typed_cell(ws_flds, r, 1, fs.field_key, "text")
            _write_typed_cell(ws_flds, r, 2, fs.section, "text")
            _write_typed_cell(ws_flds, r, 3, fs.label, "text")
            _write_typed_cell(ws_flds, r, 4, fs.value, fs.value_type)
            _write_typed_cell(ws_flds, r, 5, fs.status, "text")
            _write_typed_cell(ws_flds, r, 6, fs.reason, "text")
            r += 1
    _autosize_sheet(ws_flds, 6)

    # 3. Financial Tables
    ws_tbl = wb.create_sheet(title="Financial Tables")
    r = _style_doc_banner(ws_tbl, "EXTRACTED FINANCIAL TABLES", 7, sub)
    _write_doc_headers(ws_tbl, r, ["Table Name", "Row #", "Item / Code", "Date", "Numeric Amount (₹)", "TDS / Secondary (₹)", "Row Details"], right_cols={2, 5, 6})
    r += 1
    if not payload.financial_tables:
        _write_typed_cell(ws_tbl, r, 1, "NONE", "text")
        _write_typed_cell(ws_tbl, r, 2, None, "text")
        _write_typed_cell(ws_tbl, r, 3, "No structured tables extracted", "text")
        _write_typed_cell(ws_tbl, r, 4, None, "text")
        _write_typed_cell(ws_tbl, r, 5, None, "currency")
        _write_typed_cell(ws_tbl, r, 6, None, "currency")
        _write_typed_cell(ws_tbl, r, 7, None, "text")
        r += 1
    else:
        for tbl in payload.financial_tables:
            tname = tbl.get("table_name", "table")
            for idx, row_obj in enumerate(tbl.get("rows") or [], 1):
                if not isinstance(row_obj, dict):
                    continue
                item_lbl = (
                    row_obj.get("quarter")
                    or row_obj.get("section")
                    or row_obj.get("info_code")
                    or row_obj.get("component")
                    or row_obj.get("pay_month")
                    or row_obj.get("item")
                    or row_obj.get("deposit_reference")
                    or row_obj.get("narration")
                    or row_obj.get("Category")
                    or row_obj.get("Expense Category")
                    or f"Row {idx}"
                )
                dt_raw = (
                    row_obj.get("date")
                    or row_obj.get("transfer_voucher_date")
                    or row_obj.get("payment_date")
                    or row_obj.get("date_of_deposit")
                    or row_obj.get("transaction_date")
                    or row_obj.get("credit_date")
                )
                amt_raw = next(
                    (
                        row_obj[k]
                        for k in (
                            "amount",
                            "amount_paid_credited",
                            "gross_amount",
                            "reported_value",
                            "gross_interest",
                            "subscription",
                            "taxable_amount",
                            "total_amount_credited",
                            "credit",
                            "debit",
                            "principal",
                            "net_tax_payable",
                            "Amount (INR)",
                        )
                        if k in row_obj and row_obj[k] is not None
                    ),
                    None,
                )
                sec_raw = next(
                    (
                        row_obj[k]
                        for k in (
                            "tax_deposited",
                            "tds_deposited",
                            "tax_deducted",
                            "tds",
                            "deductible_amount",
                            "total_tax_deposited",
                            "balance",
                            "corrected_statement",
                        )
                        if k in row_obj and row_obj[k] is not None
                    ),
                    None,
                )
                _write_typed_cell(ws_tbl, r, 1, tname, "text")
                _write_typed_cell(ws_tbl, r, 2, idx, "text")
                _write_typed_cell(ws_tbl, r, 3, item_lbl, "text")
                _write_typed_cell(ws_tbl, r, 4, dt_raw, "date")
                _write_typed_cell(ws_tbl, r, 5, amt_raw, "currency")
                _write_typed_cell(ws_tbl, r, 6, sec_raw, "currency")
                _write_typed_cell(ws_tbl, r, 7, json.dumps(row_obj, ensure_ascii=False, default=str)[:240], "text")
                r += 1
    _autosize_sheet(ws_tbl, 7)

    # 4. Transaction Records
    ws_tx = wb.create_sheet(title="Transaction Records")
    r = _style_doc_banner(ws_tx, "INDIVIDUAL TRANSACTION & VOUCHER RECORDS", 9, sub)
    _write_doc_headers(ws_tx, r, ["Row #", "Date", "Description / Narration", "Reference", "Debit (₹)", "Credit (₹)", "Amount (₹)", "Balance (₹)", "Status"], right_cols={1, 5, 6, 7, 8})
    r += 1
    if not payload.transactions:
        _write_typed_cell(ws_tx, r, 1, None, "text")
        _write_typed_cell(ws_tx, r, 2, None, "text")
        _write_typed_cell(ws_tx, r, 3, "No transaction rows present in this document", "text")
        _write_typed_cell(ws_tx, r, 4, None, "text")
        _write_typed_cell(ws_tx, r, 5, None, "currency")
        _write_typed_cell(ws_tx, r, 6, None, "currency")
        _write_typed_cell(ws_tx, r, 7, None, "currency")
        _write_typed_cell(ws_tx, r, 8, None, "currency")
        _write_typed_cell(ws_tx, r, 9, "NOT_APPLICABLE", "text")
        r += 1
    else:
        for tx in payload.transactions:
            _write_typed_cell(ws_tx, r, 1, tx.get("row_number"), "text")
            _write_typed_cell(ws_tx, r, 2, tx.get("date"), "date")
            _write_typed_cell(ws_tx, r, 3, tx.get("description"), "text")
            _write_typed_cell(ws_tx, r, 4, tx.get("reference"), "text")
            _write_typed_cell(ws_tx, r, 5, tx.get("debit"), "currency")
            _write_typed_cell(ws_tx, r, 6, tx.get("credit"), "currency")
            _write_typed_cell(ws_tx, r, 7, tx.get("amount"), "currency")
            _write_typed_cell(ws_tx, r, 8, tx.get("balance"), "currency")
            _write_typed_cell(ws_tx, r, 9, tx.get("status") or "EXTRACTED", "text")
            r += 1
    _autosize_sheet(ws_tx, 9)

    # 5. Source Evidence
    ws_ev = wb.create_sheet(title="Source Evidence")
    r = _style_doc_banner(ws_ev, "PER-FIELD SOURCE EVIDENCE & PROVENANCE", 8, sub)
    _write_doc_headers(ws_ev, r, ["Field Key", "Raw Label", "Raw Source Text", "Page #", "Bounding Box", "Row / Cell", "Method", "Status"], right_cols={4})
    r += 1
    if not payload.source_evidence:
        _write_typed_cell(ws_ev, r, 1, "-", "text")
        _write_typed_cell(ws_ev, r, 2, "No source citations captured", "text")
        _write_typed_cell(ws_ev, r, 8, payload.processing_status, "text")
        r += 1
    else:
        for ev in payload.source_evidence:
            if not isinstance(ev, dict):
                continue
            loc_cell = ev.get("worksheet_cell") or (f"row {ev['table_row']}" if ev.get("table_row") is not None else None)
            _write_typed_cell(ws_ev, r, 1, ev.get("field_key") or ev.get("field_name"), "text")
            _write_typed_cell(ws_ev, r, 2, ev.get("raw_label") or ev.get("field_name"), "text")
            _write_typed_cell(ws_ev, r, 3, ev.get("raw_source_text") or ev.get("raw_text"), "text")
            _write_typed_cell(ws_ev, r, 4, ev.get("page_number"), "text")
            _write_typed_cell(ws_ev, r, 5, str(ev.get("bounding_box")) if ev.get("bounding_box") else None, "text")
            _write_typed_cell(ws_ev, r, 6, loc_cell, "text")
            _write_typed_cell(ws_ev, r, 7, ev.get("extraction_method") or ev.get("evidence_status"), "text")
            _write_typed_cell(ws_ev, r, 8, ev.get("processing_status") or "EXTRACTED", "text")
            r += 1
    _autosize_sheet(ws_ev, 8)

    # 6. Extraction Issues
    ws_iss = wb.create_sheet(title="Extraction Issues")
    r = _style_doc_banner(ws_iss, "MISSING FIELDS, CONFLICTS & EXTRACTION ISSUES", 5, sub)
    _write_doc_headers(ws_iss, r, ["Issue Type", "Field Key / Code", "Section", "Status", "Reason / Explanation"])
    r += 1
    issue_rows: List[Tuple[str, Optional[str], Optional[str], str, Optional[str]]] = []
    for mf in payload.missing_fields:
        issue_rows.append(("MISSING_FIELD", mf.get("field_key"), mf.get("section"), str(mf.get("status") or "UNKNOWN"), mf.get("reason")))
    for cf in payload.conflicts:
        issue_rows.append(("CONFLICT", cf.get("secondary_code") or cf.get("conflict_type"), "AIS/TIS", "UNRESOLVED_CONFLICT", cf.get("note")))
    for w in (payload.extracted_fields.get("warnings") or []):
        issue_rows.append(("WARNING", "PARSER_WARNING", "Document", "NEEDS_REVIEW", str(w)))
    if not issue_rows:
        _write_typed_cell(ws_iss, r, 1, "NONE", "text")
        _write_typed_cell(ws_iss, r, 2, "-", "text")
        _write_typed_cell(ws_iss, r, 3, "-", "text")
        _write_typed_cell(ws_iss, r, 4, "CLEAN", "text")
        _write_typed_cell(ws_iss, r, 5, "No extraction errors or missing required fields reported.", "text")
        r += 1
    else:
        for itype, fkey, sec, st, msg in issue_rows:
            _write_typed_cell(ws_iss, r, 1, itype, "text")
            _write_typed_cell(ws_iss, r, 2, fkey, "text")
            _write_typed_cell(ws_iss, r, 3, sec, "text")
            _write_typed_cell(ws_iss, r, 4, st, "text")
            _write_typed_cell(ws_iss, r, 5, msg, "text")
            r += 1
    _autosize_sheet(ws_iss, 5)

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


# ==============================================================================
# TASK 4 — CONSOLIDATED CUSTOMER JSON BUILDER
# ==============================================================================


def build_consolidated_customer_json_payload(
    *,
    db: Session,
    firm_id: str,
    client_id: str,
    case_id: Optional[str] = None,
    actor_name: str = "Phase 03 Persistence Engine",
) -> ConsolidatedCustomerJSONSchema:
    from ..services.canonical_service import CanonicalTaxCaseService
    from ..api.routes_reconcile import _reconstruct_matrix_from_db

    canon = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=firm_id,
        client_id=client_id,
        case_id=case_id,
        actor_name=actor_name,
        force_refresh_sources=True,
    )
    eff_case_id = canon.case_id
    canon_payload = json.loads(canon.canonical_payload_json or "{}")
    wb_view = CanonicalTaxCaseService.compile_workbench_view(
        db=db,
        firm_id=firm_id,
        client_id=client_id,
        case_id=eff_case_id,
    )
    wb_dict = wb_view.model_dump()
    repo = TaxpayerRepository(db)
    client_row = db.query(DBClientProfile).filter(DBClientProfile.id == client_id, DBClientProfile.firm_id == firm_id).first()
    db_docs = repo.get_documents_by_client_id(client_id, case_id=eff_case_id)
    bundle = resolve_client_documents_for_engine(
        db=db,
        client_id=client_id,
        client_pan=canon.client_pan,
        case_id=eff_case_id,
    )
    recon = _reconstruct_matrix_from_db(
        db=db,
        client_id=client_id,
        client_pan=canon.client_pan,
        client_name=client_row.name if client_row else canon.client_pan,
        case_id=eff_case_id,
        assessment_year=canon.tax_year,
        firm_id=firm_id,
    )

    doc_index: List[Dict[str, Any]] = []
    raw_by_doc: Dict[str, Any] = {}
    all_evidence: List[Dict[str, Any]] = []
    missing_items: List[Dict[str, Any]] = []

    salary_evidence_ids: List[str] = []
    salary_slip_ids: List[str] = []
    fd_evidence_ids: List[str] = []
    sav_evidence_ids: List[str] = []
    gpf_evidence_ids: List[str] = []
    non_income_transfer_evidence_ids: List[str] = []

    for d in sorted(db_docs, key=lambda x: str(x.uploaded_at or "")):
        struct_doc = build_structured_document_payload(doc=d, assessment_year=canon.tax_year)
        doc_index.append({
            "document_id": d.id,
            "filename": d.filename,
            "original_filename": d.original_filename or d.filename,
            "document_type": struct_doc.document_type,
            "category": d.category,
            "version_number": d.version_number,
            "is_latest_version": bool(d.is_latest_version),
            "is_duplicate": bool(d.is_duplicate),
            "sha256": d.file_hash_sha256,
            "processing_status": d.processing_status,
            "review_status": d.ca_review_status,
            "storage_path": d.storage_path,
            "extracted_json_path": d.extracted_json_path,
        })
        raw_by_doc[d.id] = {
            "document_type": struct_doc.document_type,
            "filename": struct_doc.original_filename,
            "version_number": struct_doc.version_number,
            "is_duplicate": bool(d.is_duplicate),
            "extracted_fields": struct_doc.extracted_fields,
            "financial_tables": struct_doc.financial_tables,
            "transactions_count": len(struct_doc.transactions),
        }
        all_evidence.extend(struct_doc.source_evidence)
        for mf in struct_doc.missing_fields:
            missing_items.append({"document_id": d.id, "filename": d.filename, **mf})

        dt = struct_doc.document_type
        if dt in ("FORM_16_PART_A", "FORM_16_PART_B", "COMBINED_FORM_16"):
            salary_evidence_ids.append(d.id)
        elif dt == "SALARY_SLIP":
            salary_slip_ids.append(d.id)
        elif dt == "FORM_16A":
            fd_evidence_ids.append(d.id)
        elif dt == "BANK_INTEREST_CERTIFICATE":
            fd_evidence_ids.append(d.id)
            sav_evidence_ids.append(d.id)
        elif dt == "FIXED_DEPOSIT_ADVICE":
            fd_evidence_ids.append(d.id)
            non_income_transfer_evidence_ids.append(d.id)
        elif dt == "BANK_STATEMENT":
            sav_evidence_ids.append(d.id)
            non_income_transfer_evidence_ids.append(d.id)
        elif dt == "GPF_STATEMENT":
            gpf_evidence_ids.append(d.id)
        elif dt in ("FORM_26AS", "AIS", "TIS"):
            salary_evidence_ids.append(d.id)
            fd_evidence_ids.append(d.id)
            if dt in ("AIS", "TIS"):
                sav_evidence_ids.append(d.id)

    inc = canon_payload.get("income_summary") or {}
    non_rev = canon_payload.get("classified_non_revenue_items") or {}
    ded = canon_payload.get("deductions_summary") or {}
    tp = canon_payload.get("taxes_paid") or {}

    income_events = {
        "distinct_income_events": [
            {
                "event_id": "INC-EVT-SALARY",
                "head": "Salaries",
                "taxable_base_amount": quantize_money(inc.get("income_salaries")),
                "net_head_income": quantize_money(inc.get("net_salary")),
                "supporting_evidence_document_ids": sorted(set(salary_evidence_ids)),
                "corroborating_payslip_document_ids": salary_slip_ids,
                "anti_double_count_rule": "Form 16 Part A/B, 12 monthly payslips, Form 26AS Sec 192, AIS TDS-192, and TIS Salary corroborate ONE annual salary stream.",
            },
            {
                "event_id": "INC-EVT-FD-INTEREST",
                "head": "Income from Other Sources",
                "taxable_base_amount": quantize_money(inc.get("fd_interest")),
                "supporting_evidence_document_ids": sorted(set(fd_evidence_ids)),
                "anti_double_count_rule": "Interest Cert FD interest, Form 16A Sec 194A, AIS TDS-194A, AIS SFT, and TIS Deposit Interest describe ONE FD interest stream.",
            },
            {
                "event_id": "INC-EVT-SAVINGS-INTEREST",
                "head": "Income from Other Sources",
                "taxable_base_amount": quantize_money(inc.get("savings_interest")),
                "supporting_evidence_document_ids": sorted(set(sav_evidence_ids)),
                "anti_double_count_rule": "Bank Interest Cert quarterly savings credits, Bank Statement interest credits, AIS INT-SAV, and TIS Savings Interest describe ONE savings interest stream.",
            },
        ],
        "non_income_transfers_and_deductions": [
            {
                "event_id": "NON-INC-FD-PRINCIPAL",
                "classification": "CAPITAL_PRINCIPAL_TRANSFER_EXCLUDED",
                "amount": quantize_money(non_rev.get("fd_principal_transfer_non_income")),
                "supporting_evidence_document_ids": sorted(set(non_income_transfer_evidence_ids)),
                "note": "Own-funds Fixed Deposit principal transfer is excluded from taxable income.",
            },
            {
                "event_id": "DED-GPF-80C",
                "classification": "CONTRIBUTION_EVIDENCE_ONLY",
                "gross_amount": quantize_money(ded.get("sec_80c")),
                "supporting_evidence_document_ids": sorted(set(gpf_evidence_ids)),
                "note": "Under Sec 115BAC New Tax Regime, Sec 80C GPF deduction allowable amount is 0.0.",
            },
        ],
        "form_26as_version_isolation": {
            "note": "Initial and Corrected Form 26AS statements are retained separately and NEVER summed.",
            "versions": [
                {
                    "document_id": d["document_id"],
                    "filename": d["original_filename"],
                    "statement_version": (raw_by_doc.get(d["document_id"], {}).get("extracted_fields") or {}).get("statement_version"),
                    "total_tds_deposited": quantize_money((raw_by_doc.get(d["document_id"], {}).get("extracted_fields") or {}).get("total_tax_deposited")),
                }
                for d in doc_index
                if d["document_type"] == "FORM_26AS"
            ],
        },
    }

    reviewed_fields: Dict[str, Any] = {}
    for sched in wb_dict.get("schedules") or []:
        for fld in sched.get("fields") or []:
            st = str(fld.get("field_status") or "")
            if st in ("CA_CORRECTED", "CLIENT_CONFIRMED") or fld.get("corrected_value") is not None:
                reviewed_fields[fld["field_path"]] = {
                    "label": fld.get("field_label"),
                    "original_value": strict_null_clean(fld.get("original_value")),
                    "corrected_value": strict_null_clean(fld.get("corrected_value")),
                    "effective_value": strict_null_clean(fld.get("effective_value")),
                    "status": st,
                    "actor": fld.get("corrected_by") or fld.get("client_confirmed_by") or fld.get("verified_by"),
                    "reason": fld.get("correction_reason"),
                    "timestamp": fld.get("corrected_at") or fld.get("verified_at"),
                }

    recon_dicts = [r.model_dump() for r in recon.rows] if recon else []
    unresolved_recon = [
        r for r in recon_dicts
        if not (r.get("is_resolved") if r.get("is_resolved") is not None else r.get("is_accepted"))
    ]
    val_findings = [
        vf for vf in ((canon_payload.get("financial_validation") or {}).get("findings") or [])
        if str(vf.get("status", "")).upper() != "PASSED"
    ]

    normalized_info = strict_null_clean({
        "assessment_year": canon.tax_year,
        "statutory_version_id": canon.statutory_version_id,
        "selected_itr_form": canon.selected_itr_form,
        "recommended_regime": canon.recommended_regime,
        "income_summary": inc,
        "deductions_summary": ded,
        "taxes_paid": tp,
        "business_financials": canon_payload.get("business_financials") or {},
        "balance_sheet_financials": canon_payload.get("balance_sheet_financials") or {},
        "house_property_details": canon_payload.get("house_property_details") or {},
        "classified_non_revenue_items": non_rev,
        "tax_computation": canon_payload.get("tax_computation") or {},
        "itr_eligibility": canon_payload.get("itr_eligibility") or {},
    })

    monetary_paise: Dict[str, int] = {}
    for sec_name, sec_dict in (("income", inc), ("deductions", ded), ("taxes_paid", tp)):
        if isinstance(sec_dict, dict):
            for k, v in sec_dict.items():
                p = to_paise(v)
                if p is not None:
                    monetary_paise[f"{sec_name}.{k}"] = p

    return ConsolidatedCustomerJSONSchema(
        schema_version=SCHEMA_VERSION,
        metadata={
            "customer_id": client_id,
            "case_id": eff_case_id,
            "assessment_year": canon.tax_year,
            "snapshot_version": canon.snapshot_version,
            "snapshot_hash": canon.snapshot_hash,
            "ca_review_status": (canon_payload.get("tax_computation") or {}).get("ca_review_status") or wb_dict.get("ca_review_status"),
            "is_ca_approved": bool(wb_dict.get("is_ca_approved")),
            "filing_status": canon.filing_status or wb_dict.get("filing_status"),
            "generated_by": actor_name,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
        customer_profile=strict_null_clean({
            "client_id": client_id,
            "pan": canon.client_pan,
            "name": client_row.name if client_row else canon.client_pan,
            "legal_type": client_row.legal_type if client_row else "INDIVIDUAL",
            "occupation_profile": client_row.occupation_profile if client_row else None,
            "personal_info": canon_payload.get("personal_info") or {},
            "residential_status": canon_payload.get("residential_status") or {},
            "bank_details": canon_payload.get("bank_details") or {},
        }),
        document_index=doc_index,
        raw_extracted_data={
            "documents_by_id": raw_by_doc,
            "resolved_bundle_summary": strict_null_clean(bundle.get("validation_summary") or {}),
        },
        income_events_vs_supporting_evidence=income_events,
        normalized_financial_information=normalized_info,
        source_evidence=all_evidence,
        reviewed_values={
            "canonical_reviewed_fields": reviewed_fields,
            "recent_audit_events": [a.model_dump() for a in (wb_view.recent_field_audits or [])],
            "document_corrections": bundle.get("applied_corrections") or [],
        },
        unresolved_conflicts={
            "unresolved_reconciliation_items": strict_null_clean(unresolved_recon),
            "validation_findings": strict_null_clean(val_findings),
            "duplicate_sha_docs": strict_null_clean(bundle.get("duplicate_sha_docs") or []),
            "duplicate_ledger_pairs": strict_null_clean(bundle.get("duplicate_ledger_pairs") or []),
            "missing_document_fields": missing_items,
        },
        monetary_summary_paise=monetary_paise,
    )


# ==============================================================================
# TASK 6 — PERMANENT STAGE ARTIFACT WRITERS & VERSION REGISTRY
# ==============================================================================


def _next_artifact_version(
    repo: TaxpayerRepository,
    *,
    firm_id: str,
    client_id: str,
    case_id: Optional[str],
    artifact_type: str,
    source_document_id: Optional[str] = None,
) -> int:
    latest = repo.get_latest_generated_artifact(
        firm_id=firm_id,
        client_id=client_id,
        artifact_type=artifact_type,
        case_id=case_id,
        source_document_id=source_document_id,
    )
    return (int(latest.version_number or 1) + 1) if latest else 1


def persist_document_json_and_excel(
    *,
    db: Session,
    doc: DBUploadedDocument,
    actor_label: str = "System Extraction Engine",
    customer_name: Optional[str] = None,
    allow_new_reviewed_version: bool = True,
) -> Dict[str, Any]:
    """
    Generates and atomically stores BOTH:
    - Structured Document JSON in `02_extracted_json/`
    - Individual 6-Sheet Document Excel in `03_extracted_excel/`
    and records both in SQLite (`DBGeneratedArtifact`) without overwriting reviewed snapshots.
    """
    repo = TaxpayerRepository(db)
    firm_id = doc.firm_id or "firm-sharma-01"
    client_id = doc.client_id or doc.client_pan
    case_id = doc.case_id
    ay = normalize_assessment_year(doc.assessment_year or "2026-27")
    if not customer_name and doc.client_id:
        cli = repo.get_client_by_id(doc.client_id)
        if cli:
            customer_name = cli.name

    payload = build_structured_document_payload(doc=doc, assessment_year=ay)
    json_bytes = json_dumps_strict(payload.model_dump()).encode("utf-8")
    xlsx_bytes = build_individual_document_excel_bytes(payload)

    is_reviewed = (doc.ca_review_status or "").upper() in ("VERIFIED", "APPROVED") or bool(payload.ca_corrections)
    base_stem = sanitize_filename(os.path.splitext(doc.filename or doc.id)[0])[:80]
    prefix = f"{doc.id}_{base_stem}"

    # 1. Check idempotency or version bump for JSON
    import hashlib
    json_sha = hashlib.sha256(json_bytes).hexdigest()
    existing_json = repo.get_latest_generated_artifact(
        firm_id=firm_id, client_id=client_id, artifact_type="EXTRACTED_JSON", case_id=case_id, source_document_id=doc.id
    )
    if existing_json and existing_json.sha256 == json_sha and os.path.exists(existing_json.storage_path):
        json_art = existing_json
    else:
        if existing_json and existing_json.review_locked and not allow_new_reviewed_version:
            raise ValueError(f"Reviewed JSON artifact '{existing_json.id}' is locked against overwrite.")
        j_ver = _next_artifact_version(repo, firm_id=firm_id, client_id=client_id, case_id=case_id, artifact_type="EXTRACTED_JSON", source_document_id=doc.id)
        j_info = PrivateStorageService.save_stage_artifact(
            data=json_bytes,
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            stage_folder="02_extracted_json",
            filename=f"{prefix}_v{j_ver}.extracted.json",
            assessment_year=ay,
            customer_name=customer_name,
            db=db,
        )
        json_art = repo.register_generated_artifact(
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            source_document_id=doc.id,
            artifact_type="EXTRACTED_JSON",
            stage_folder=j_info["stage_folder"],
            filename=j_info["filename"],
            storage_path=j_info["storage_path"],
            sha256=j_info["sha256"],
            size_bytes=j_info["size_bytes"],
            created_by=actor_label,
            is_reviewed_snapshot=is_reviewed,
            review_locked=is_reviewed,
            allow_new_reviewed_version=allow_new_reviewed_version,
        )

    doc.extracted_json_path = json_art.storage_path
    db.commit()

    # 2. Check idempotency or version bump for Individual Excel
    xlsx_sha = hashlib.sha256(xlsx_bytes).hexdigest()
    existing_xl = repo.get_latest_generated_artifact(
        firm_id=firm_id, client_id=client_id, artifact_type="DOCUMENT_EXTRACTED_EXCEL", case_id=case_id, source_document_id=doc.id
    )
    if existing_xl and existing_xl.sha256 == xlsx_sha and os.path.exists(existing_xl.storage_path):
        xl_art = existing_xl
    else:
        if existing_xl and existing_xl.review_locked and not allow_new_reviewed_version:
            raise ValueError(f"Reviewed Excel artifact '{existing_xl.id}' is locked against overwrite.")
        x_ver = _next_artifact_version(repo, firm_id=firm_id, client_id=client_id, case_id=case_id, artifact_type="DOCUMENT_EXTRACTED_EXCEL", source_document_id=doc.id)
        x_info = PrivateStorageService.save_stage_artifact(
            data=xlsx_bytes,
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            stage_folder="03_extracted_excel",
            filename=f"{prefix}_v{x_ver}.extracted.xlsx",
            assessment_year=ay,
            customer_name=customer_name,
            db=db,
        )
        xl_art = repo.register_generated_artifact(
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            source_document_id=doc.id,
            artifact_type="DOCUMENT_EXTRACTED_EXCEL",
            stage_folder=x_info["stage_folder"],
            filename=x_info["filename"],
            storage_path=x_info["storage_path"],
            sha256=x_info["sha256"],
            size_bytes=x_info["size_bytes"],
            created_by=actor_label,
            is_reviewed_snapshot=is_reviewed,
            review_locked=is_reviewed,
            allow_new_reviewed_version=allow_new_reviewed_version,
        )

    return {
        "document_id": doc.id,
        "json_artifact": json_art,
        "excel_artifact": xl_art,
        "structured_payload": payload,
    }


def persist_consolidated_json_and_excel(
    *,
    db: Session,
    firm_id: str,
    client_id: str,
    case_id: Optional[str] = None,
    actor_label: str = "CA Export Engine",
    allow_new_reviewed_version: bool = True,
) -> Dict[str, Any]:
    """
    Generates & permanently saves BOTH:
    - Consolidated Customer JSON (`02_extracted_json/consolidated_<client_id>_AY_<ay>_v<ver>.json`)
    - Consolidated Multi-Sheet Excel Workpaper (`03_extracted_excel/consolidated_<client_id>_AY_<ay>_v<ver>.xlsx`)
    via CAWorkpaperExcelGenerator, recording versioned SHA-256 artifacts in SQLite.
    """
    import hashlib
    from ..services.canonical_service import CanonicalTaxCaseService
    from ..services.excel_generator import CAWorkpaperExcelGenerator
    from ..api.routes_reconcile import _reconstruct_matrix_from_db

    repo = TaxpayerRepository(db)
    client_row = db.query(DBClientProfile).filter(DBClientProfile.id == client_id, DBClientProfile.firm_id == firm_id).first()
    if not client_row:
        raise ValueError(f"Client '{client_id}' not found in firm '{firm_id}'.")

    consolidated = build_consolidated_customer_json_payload(
        db=db,
        firm_id=firm_id,
        client_id=client_id,
        case_id=case_id,
        actor_name=actor_label,
    )
    eff_case_id = consolidated.metadata.get("case_id")
    ay = normalize_assessment_year(consolidated.metadata.get("assessment_year") or "2026-27")
    snap_ver = int(consolidated.metadata.get("snapshot_version") or 1)
    snap_hash = str(consolidated.metadata.get("snapshot_hash") or "")
    is_reviewed = bool(
        consolidated.metadata.get("is_ca_approved")
        or str(consolidated.metadata.get("ca_review_status") or "").upper() in ("APPROVED", "CA_PARTNER_APPROVED")
        or bool((consolidated.reviewed_values or {}).get("canonical_reviewed_fields"))
    )

    json_bytes = json_dumps_strict(consolidated.model_dump()).encode("utf-8")
    json_sha = hashlib.sha256(json_bytes).hexdigest()
    ay_slug = ay.replace("-", "_")

    existing_json = repo.get_latest_generated_artifact(
        firm_id=firm_id, client_id=client_id, artifact_type="CONSOLIDATED_CUSTOMER_JSON", case_id=eff_case_id
    )
    if existing_json and existing_json.sha256 == json_sha and os.path.exists(existing_json.storage_path):
        json_art = existing_json
    else:
        if existing_json and existing_json.review_locked and not allow_new_reviewed_version:
            raise ValueError(f"Reviewed consolidated JSON '{existing_json.id}' is locked against silent overwrite.")
        j_ver = _next_artifact_version(repo, firm_id=firm_id, client_id=client_id, case_id=eff_case_id, artifact_type="CONSOLIDATED_CUSTOMER_JSON")
        j_info = PrivateStorageService.save_stage_artifact(
            data=json_bytes,
            firm_id=firm_id,
            client_id=client_id,
            case_id=eff_case_id,
            stage_folder="02_extracted_json",
            filename=f"consolidated_{client_id}_AY_{ay_slug}_v{j_ver}.json",
            assessment_year=ay,
            customer_name=client_row.name,
            db=db,
        )
        json_art = repo.register_generated_artifact(
            firm_id=firm_id,
            client_id=client_id,
            case_id=eff_case_id,
            artifact_type="CONSOLIDATED_CUSTOMER_JSON",
            stage_folder=j_info["stage_folder"],
            filename=j_info["filename"],
            storage_path=j_info["storage_path"],
            sha256=j_info["sha256"],
            size_bytes=j_info["size_bytes"],
            created_by=actor_label,
            is_reviewed_snapshot=is_reviewed,
            review_locked=is_reviewed,
            canonical_snapshot_version=snap_ver,
            canonical_snapshot_hash=snap_hash,
            allow_new_reviewed_version=allow_new_reviewed_version,
        )

    # Compile consolidated Excel using the enhanced CAWorkpaperExcelGenerator
    canon = CanonicalTaxCaseService.resolve_tax_case(db=db, firm_id=firm_id, client_id=client_id, case_id=eff_case_id)
    wb_view = CanonicalTaxCaseService.compile_workbench_view(db=db, firm_id=firm_id, client_id=client_id, case_id=eff_case_id)
    wb_dict = wb_view.model_dump()
    canon_obj = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db, firm_id=firm_id, client_id=client_id, case_id=eff_case_id, force_refresh_sources=False
    )
    canon_payload = json.loads(canon_obj.canonical_payload_json or "{}")
    bundle = resolve_client_documents_for_engine(db=db, client_id=client_id, client_pan=client_row.pan, case_id=eff_case_id)
    recon = _reconstruct_matrix_from_db(
        db=db,
        client_id=client_id,
        client_pan=client_row.pan,
        client_name=client_row.name,
        case_id=eff_case_id,
        assessment_year=ay,
        firm_id=firm_id,
    )
    calc_dict = {
        **(canon_payload.get("tax_computation") or {}),
        "assessment_year": ay,
        "recommended_regime": canon_obj.recommended_regime,
        "selected_itr_form": canon_obj.selected_itr_form,
        "income_summary": canon_payload.get("income_summary") or {},
        "deductions_summary": canon_payload.get("deductions_summary") or {},
        "taxes_paid": canon_payload.get("taxes_paid") or {},
        "canonical_snapshot_version": snap_ver,
        "canonical_snapshot_hash": snap_hash,
    }
    client_merged = {
        "id": client_row.id,
        "name": client_row.name,
        "pan": client_row.pan,
        "legal_type": client_row.legal_type,
        "occupation_profile": client_row.occupation_profile,
        "email": client_row.email,
        "mobile": client_row.mobile,
        "is_synthetic_demo": getattr(client_row, "is_synthetic_demo", False),
        **(canon_payload.get("personal_info") or {}),
        "bank_details": canon_payload.get("bank_details") or {
            "bank_name": client_row.bank_name,
            "ifsc_code": client_row.bank_ifsc,
            "account_number": client_row.bank_account_no,
            "account_type": client_row.bank_account_type,
        },
    }
    db_logs = repo.get_all_audit_logs(limit=25, firm_id=firm_id)
    relevant_logs = [
        {
            "id": l.id,
            "timestamp": str(l.timestamp or ""),
            "actor": l.actor,
            "action": l.action,
            "details": l.details,
            "snapshot_ref": f"v{snap_ver}",
        }
        for l in db_logs
        if (l.case_id == eff_case_id) or (l.pan and l.pan.upper() == client_row.pan.upper())
    ]

    x_ver = _next_artifact_version(repo, firm_id=firm_id, client_id=client_id, case_id=eff_case_id, artifact_type="CONSOLIDATED_WORKPAPER_EXCEL")
    x_filename = f"consolidated_{client_id}_AY_{ay_slug}_v{x_ver}.xlsx"
    existing_xl = repo.get_latest_generated_artifact(
        firm_id=firm_id, client_id=client_id, artifact_type="CONSOLIDATED_WORKPAPER_EXCEL", case_id=eff_case_id
    )
    if existing_xl and existing_xl.review_locked and not allow_new_reviewed_version:
        raise ValueError(f"Reviewed consolidated workpaper '{existing_xl.id}' is locked against silent overwrite.")

    dest_xlsx_path = PrivateStorageService.resolve_confined_dest(
        firm_id=firm_id,
        client_id=client_id,
        case_id=eff_case_id,
        bucket="03_extracted_excel",
        prefixed_filename=x_filename,
        assessment_year=ay,
        customer_name=client_row.name,
        db=db,
    )
    # Write workbook directly into an in-memory buffer first so we can check content hash vs previous version before creating a new disk file
    tmp_buf = io.BytesIO()
    CAWorkpaperExcelGenerator.generate_workpaper(
        client=client_merged,
        f16_data=bundle.get("f16_data"),
        f26as_data=bundle.get("f26as_data"),
        ais_data=bundle.get("ais_data"),
        reconciliation=recon.model_dump() if recon else None,
        tax_comp=calc_dict,
        output_path=tmp_buf,
        audit_events=relevant_logs,
        canon_payload=canon_payload,
        documents=bundle.get("source_documents") or canon_payload.get("source_documents") or [],
        extracted_line_items=bundle.get("line_items") or [],
        validation_findings=(canon_payload.get("financial_validation") or {}).get("findings") or [],
        workbench_view=wb_dict,
        ca_corrections=[ev.model_dump() for ev in (wb_view.recent_field_audits or [])],
        document_bundle=bundle,
    )
    xlsx_bytes = tmp_buf.getvalue()
    xlsx_sha = hashlib.sha256(xlsx_bytes).hexdigest()

    # Check if latest persisted workpaper already holds exact identical canonical snapshot & checksum -> reuse without churn!
    if (
        existing_xl
        and existing_xl.canonical_snapshot_hash == snap_hash
        and existing_xl.canonical_snapshot_version == snap_ver
        and os.path.exists(existing_xl.storage_path)
    ):
        xl_art = existing_xl
    else:
        x_info = PrivateStorageService.save_stage_artifact(
            data=xlsx_bytes,
            firm_id=firm_id,
            client_id=client_id,
            case_id=eff_case_id,
            stage_folder="03_extracted_excel",
            filename=x_filename,
            assessment_year=ay,
            customer_name=client_row.name,
            db=db,
        )
        xl_art = repo.register_generated_artifact(
            firm_id=firm_id,
            client_id=client_id,
            case_id=eff_case_id,
            artifact_type="CONSOLIDATED_WORKPAPER_EXCEL",
            stage_folder=x_info["stage_folder"],
            filename=x_info["filename"],
            storage_path=x_info["storage_path"],
            sha256=xlsx_sha,
            size_bytes=len(xlsx_bytes),
            created_by=actor_label,
            is_reviewed_snapshot=is_reviewed,
            review_locked=is_reviewed,
            canonical_snapshot_version=snap_ver,
            canonical_snapshot_hash=snap_hash,
            allow_new_reviewed_version=allow_new_reviewed_version,
        )

    return {
        "client_id": client_id,
        "case_id": eff_case_id,
        "assessment_year": ay,
        "consolidated_json": consolidated,
        "json_artifact": json_art,
        "excel_artifact": xl_art,
    }


def _persist_json_stage_artifact(
    *,
    db: Session,
    firm_id: str,
    client_id: str,
    case_id: Optional[str],
    assessment_year: str,
    stage_folder: str,
    artifact_type: str,
    filename_prefix: str,
    payload: Dict[str, Any],
    actor_label: str,
) -> Optional[DBGeneratedArtifact]:
    """Saves a deterministic SHA-deduplicated stage JSON artifact and registers it in SQLite."""
    import hashlib

    repo = TaxpayerRepository(db)
    client_row = db.query(DBClientProfile).filter(
        DBClientProfile.id == client_id,
        DBClientProfile.firm_id == firm_id,
    ).first()
    if not client_row:
        return None

    ay = normalize_assessment_year(assessment_year or "2026-27")
    ay_slug = ay.replace("-", "_")
    json_bytes = json_dumps_strict(payload).encode("utf-8")
    sha = hashlib.sha256(json_bytes).hexdigest()

    existing = repo.get_latest_generated_artifact(
        firm_id=firm_id,
        client_id=client_id,
        artifact_type=artifact_type,
        case_id=case_id,
    )
    if existing and existing.sha256 == sha and os.path.exists(existing.storage_path):
        return existing

    ver = _next_artifact_version(
        repo,
        firm_id=firm_id,
        client_id=client_id,
        case_id=case_id,
        artifact_type=artifact_type,
    )
    filename = f"{filename_prefix}_{client_id}_AY_{ay_slug}_v{ver}.json"
    info = PrivateStorageService.save_stage_artifact(
        data=json_bytes,
        firm_id=firm_id,
        client_id=client_id,
        case_id=case_id,
        stage_folder=stage_folder,
        filename=filename,
        assessment_year=ay,
        customer_name=client_row.name,
        db=db,
    )
    return repo.register_generated_artifact(
        firm_id=firm_id,
        client_id=client_id,
        case_id=case_id,
        artifact_type=artifact_type,
        stage_folder=info["stage_folder"],
        filename=info["filename"],
        storage_path=info["storage_path"],
        sha256=info["sha256"],
        size_bytes=info["size_bytes"],
        created_by=actor_label,
        allow_new_reviewed_version=True,
    )


def persist_validation_stage_artifact(
    *,
    db: Session,
    firm_id: str,
    client_id: str,
    case_id: Optional[str],
    assessment_year: str,
    financial_validation: Dict[str, Any],
    validation_gate: Optional[Dict[str, Any]] = None,
    validation_status: Optional[str] = None,
    actor_label: str = "Financial Validation Engine",
) -> Optional[DBGeneratedArtifact]:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "client_id": client_id,
        "case_id": case_id,
        "assessment_year": normalize_assessment_year(assessment_year or "2026-27"),
        "validation_status": validation_status,
        "validation_gate": validation_gate or {},
        "financial_validation": financial_validation or {},
    }
    return _persist_json_stage_artifact(
        db=db,
        firm_id=firm_id,
        client_id=client_id,
        case_id=case_id,
        assessment_year=assessment_year,
        stage_folder="04_validation",
        artifact_type="VALIDATION_REPORT_JSON",
        filename_prefix="validation",
        payload=payload,
        actor_label=actor_label,
    )


def persist_reconciliation_stage_artifact(
    *,
    db: Session,
    firm_id: str,
    client_id: str,
    case_id: Optional[str],
    assessment_year: str,
    matrix_payload: Dict[str, Any],
    actor_label: str = "Reconciliation Engine",
) -> Optional[DBGeneratedArtifact]:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "client_id": client_id,
        "case_id": case_id,
        "assessment_year": normalize_assessment_year(assessment_year or "2026-27"),
        "reconciliation": matrix_payload or {},
    }
    return _persist_json_stage_artifact(
        db=db,
        firm_id=firm_id,
        client_id=client_id,
        case_id=case_id,
        assessment_year=assessment_year,
        stage_folder="05_reconciliation",
        artifact_type="RECONCILIATION_MATRIX_JSON",
        filename_prefix="reconciliation",
        payload=payload,
        actor_label=actor_label,
    )


def persist_tax_computation_stage_artifact(
    *,
    db: Session,
    firm_id: str,
    client_id: str,
    case_id: Optional[str],
    assessment_year: str,
    computation_payload: Dict[str, Any],
    actor_label: str = "Tax Computation Engine",
) -> Optional[DBGeneratedArtifact]:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "client_id": client_id,
        "case_id": case_id,
        "assessment_year": normalize_assessment_year(assessment_year or "2026-27"),
        "tax_computation": computation_payload or {},
    }
    return _persist_json_stage_artifact(
        db=db,
        firm_id=firm_id,
        client_id=client_id,
        case_id=case_id,
        assessment_year=assessment_year,
        stage_folder="06_tax_computation",
        artifact_type="TAX_COMPUTATION_JSON",
        filename_prefix="tax_computation",
        payload=payload,
        actor_label=actor_label,
    )
