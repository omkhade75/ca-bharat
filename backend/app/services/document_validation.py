"""
Validated Document Extraction -> Reconciliation & Tax Engine Resolver
Reads immutable extracted data, source citations, and CA field corrections directly
from the relational DB (uploaded_documents + reconciliation_items), normalizes seeded
and parser schemas, and guarantees that downstream reconciliation and tax computations
consume backend-validated records rather than hardcoded/unverified frontend values.
"""

from typing import Dict, Any, List, Optional, Tuple
import copy
import json
from sqlalchemy.orm import Session

from ..db.models import DBUploadedDocument, DBReconciliationItem
from ..db.repository import TaxpayerRepository
from ..models.tax_models import IncomeHeadDetails, DeductionsDetail


CORE_RECONCILIATION_CATEGORIES = {
    "FORM_16",
    "FORM_26AS",
    "AIS",
    "TIS",
    "AIS_TIS",
    "BUSINESS_RECORD",
    "GST_RETURN",
    "BANK_STATEMENT",
    "CAPITAL_GAINS_STATEMENT",
}


def canonical_doc_category(category: str) -> str:
    upper = (category or "").strip().upper()
    if upper in ("FORM_16", "FORM 16"):
        return "FORM_16"
    if upper in ("FORM_26AS", "FORM 26AS"):
        return "FORM_26AS"
    if upper in ("AIS", "TIS", "AIS_TIS", "AIS / TIS"):
        return "AIS_TIS"
    return upper or "OTHER_PROOF"


def _to_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace("₹", "").replace("Rs.", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return default
    return default


def _normalize_citations(raw_cit: Any, filename: str) -> List[Dict[str, Any]]:
    if isinstance(raw_cit, list):
        out = []
        for c in raw_cit:
            if isinstance(c, dict):
                entry = dict(c)
                if "evidence_score" not in entry and "confidence" in entry:
                    entry["evidence_score"] = entry.pop("confidence")
                entry.setdefault("document_name", filename)
                entry.setdefault("page_number", 1)
                entry.setdefault("bounding_box", [0.0, 0.0, 0.0, 0.0])
                entry.setdefault(
                    "evidence_status",
                    "COORDINATE_VERIFIED"
                    if entry.get("bounding_box", [0, 0, 0, 0]) != [0.0, 0.0, 0.0, 0.0]
                    else "TEXT_MATCH_ONLY",
                )
                out.append(entry)
        return out
    if isinstance(raw_cit, dict):
        return [
            {
                "field_name": k,
                "page_number": v.get("page", 1) if isinstance(v, dict) else 1,
                "bounding_box": v.get("box", [0.0, 0.0, 0.0, 0.0])
                if isinstance(v, dict)
                else [0.0, 0.0, 0.0, 0.0],
                "raw_text": str(v.get("raw_text", "")) if isinstance(v, dict) else "",
                "evidence_score": float(v.get("evidence_score", v.get("confidence", 1.0)))
                if isinstance(v, dict)
                else 1.0,
                "evidence_status": "COORDINATE_VERIFIED",
                "document_name": filename,
            }
            for k, v in raw_cit.items()
        ]
    return []


def _apply_field_override(target: Dict[str, Any], field_key: str, value: Any) -> None:
    if field_key in target:
        target[field_key] = value
        return
    if "." in field_key:
        parts = field_key.split(".")
        curr: Any = target
        for part in parts[:-1]:
            if isinstance(curr, dict):
                if part not in curr or not isinstance(curr[part], dict):
                    curr[part] = {}
                curr = curr[part]
            else:
                curr = None
                break
        if isinstance(curr, dict):
            curr[parts[-1]] = value
            return
    for section in ("part_b", "part_a"):
        if isinstance(target.get(section), dict) and field_key in target[section]:
            target[section][field_key] = value
            return
    target[field_key] = value


def _build_effective_doc_payload(
    doc: DBUploadedDocument,
) -> Tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], int]:
    """Returns (effective_data, original_data, citations, applied_corrections, unverified_field_count)."""
    original_data: Dict[str, Any] = {}
    if doc.extracted_data_json:
        try:
            original_data = json.loads(doc.extracted_data_json)
        except Exception:
            original_data = {}

    raw_citations: Any = []
    if doc.citations_json:
        try:
            raw_citations = json.loads(doc.citations_json)
        except Exception:
            raw_citations = []
    citations = _normalize_citations(raw_citations, doc.filename)

    corrected_fields: Dict[str, Any] = {}
    if doc.corrected_fields_json:
        try:
            corrected_fields = json.loads(doc.corrected_fields_json)
        except Exception:
            corrected_fields = {}

    effective_data = copy.deepcopy(original_data)
    applied_corrections: List[Dict[str, Any]] = []
    unverified_corrections = 0

    for fkey, c_entry in corrected_fields.items():
        if not isinstance(c_entry, dict):
            continue
        review_st = c_entry.get("review_status", "UNVERIFIED")
        if c_entry.get("is_corrected"):
            c_val = c_entry.get("corrected_value")
            _apply_field_override(effective_data, fkey, c_val)
            applied_corrections.append(
                {
                    "document_id": doc.id,
                    "document_name": doc.filename,
                    "category": doc.category,
                    "field_key": fkey,
                    "original_value": c_entry.get("original_value"),
                    "corrected_value": c_val,
                    "corrected_by": c_entry.get("corrected_by"),
                    "correction_reason": c_entry.get("correction_reason"),
                    "corrected_at": c_entry.get("corrected_at"),
                    "review_status": review_st,
                    "original_citation": c_entry.get("original_citation"),
                    "correction_history": c_entry.get("correction_history", []),
                }
            )
            if review_st not in ("VERIFIED", "CORRECTED"):
                unverified_corrections += 1

    return effective_data, original_data, citations, applied_corrections, unverified_corrections


def normalize_form16_payload(
    raw: Dict[str, Any], corrected_keys: Optional[set] = None
) -> Dict[str, Any]:
    """Converts either Form16Parser dict or seeded flat dict into canonical Form 16 schema."""
    if not raw:
        return {}
    corrected_keys = corrected_keys or set()

    if "part_a" in raw or "part_b" in raw:
        part_a = copy.deepcopy(raw.get("part_a") or {})
        part_b = copy.deepcopy(raw.get("part_b") or {})

        # Propagate top-level flat override keys if CA edited them
        if "gross_salary" in raw and "part_b.gross_salary" not in corrected_keys:
            part_b["gross_salary"] = _to_float(raw["gross_salary"])
        elif (
            "part_b.salary_us_17_1" in corrected_keys or "salary_us_17_1" in corrected_keys
        ) and "part_b.gross_salary" not in corrected_keys:
            part_b["gross_salary"] = (
                _to_float(part_b.get("salary_us_17_1"))
                + _to_float(part_b.get("perquisites_us_17_2"))
                + _to_float(part_b.get("profits_in_lieu_us_17_3"))
            )

        if "total_tds" in raw and "part_a.total_tax_deposited" not in corrected_keys:
            part_a["total_tax_deposited"] = _to_float(raw["total_tds"])
        elif (
            "part_a.total_tax_deducted" in corrected_keys
            or "total_tax_deducted" in corrected_keys
        ) and "part_a.total_tax_deposited" not in corrected_keys:
            part_a["total_tax_deposited"] = _to_float(part_a.get("total_tax_deducted"))

        return {"part_a": part_a, "part_b": part_b}

    gross_sal = _to_float(raw.get("gross_salary"))
    exemptions = _to_float(raw.get("exemptions_us_10"))
    std_ded = _to_float(raw.get("standard_deduction"), 75000.0 if gross_sal > 0 else 0.0)
    prof_tax = _to_float(raw.get("professional_tax"))
    total_tds = _to_float(raw.get("total_tds", raw.get("tds_194j", 0.0)))

    chap_items = []
    if _to_float(raw.get("deductions_80c")) > 0:
        chap_items.append({"section": "80C", "gross_amount": _to_float(raw.get("deductions_80c")), "deductible_amount": min(_to_float(raw.get("deductions_80c")), 150000.0)})
    if _to_float(raw.get("deductions_80ccd_1b")) > 0:
        chap_items.append({"section": "80CCD(1B)", "gross_amount": _to_float(raw.get("deductions_80ccd_1b")), "deductible_amount": min(_to_float(raw.get("deductions_80ccd_1b")), 50000.0)})
    if _to_float(raw.get("deductions_80d")) > 0:
        chap_items.append({"section": "80D", "gross_amount": _to_float(raw.get("deductions_80d")), "deductible_amount": min(_to_float(raw.get("deductions_80d")), 75000.0)})

    return {
        "part_a": {
            "employer_name": raw.get("employer_name", "Employer"),
            "employer_tan": raw.get("employer_tan", ""),
            "total_tax_deducted": total_tds,
            "total_tax_deposited": total_tds,
            "section": raw.get("section", "192" if gross_sal > 0 else "194J"),
        },
        "part_b": {
            "salary_us_17_1": gross_sal,
            "gross_salary": gross_sal,
            "total_exempt_allowances": exemptions,
            "standard_deduction_us_16ia": std_ded,
            "professional_tax_us_16iii": prof_tax,
            "total_deductions_us_16": std_ded + prof_tax,
            "income_chargeable_under_salaries": max(0.0, gross_sal - exemptions - std_ded - prof_tax),
            "chapter_via_deductions": chap_items,
            "deductions_80c": _to_float(raw.get("deductions_80c")),
            "deductions_80ccd_1b": _to_float(raw.get("deductions_80ccd_1b")),
            "deductions_80d": _to_float(raw.get("deductions_80d")),
        },
    }


def normalize_form26as_payload(
    raw: Dict[str, Any], corrected_keys: Optional[set] = None
) -> Dict[str, Any]:
    """Converts either Form26ASParser dict or seeded flat dict into canonical Form 26AS schema."""
    if not raw:
        return {}
    corrected_keys = corrected_keys or set()

    if "tds_salary_part_a" in raw or "tds_non_salary_part_b" in raw:
        out = copy.deepcopy(raw)
        sal_items = out.get("tds_salary_part_a") or []
        non_sal_items = out.get("tds_non_salary_part_b") or []

        # Recompute or propagate explicit CA overrides on total_tds_credit_claimed
        base_sal_tds = sum(_to_float(i.get("total_tax_deposited")) for i in sal_items)
        base_non_sal_tds = sum(_to_float(i.get("total_tax_deposited")) for i in non_sal_items)
        computed_sum = base_sal_tds + base_non_sal_tds

        if "total_tds_credit_claimed" in corrected_keys:
            explicit_total = _to_float(out.get("total_tds_credit_claimed"))
            if sal_items and len(sal_items) == 1 and not non_sal_items:
                sal_items[0]["total_tax_deposited"] = explicit_total
                sal_items[0]["total_tax_deducted"] = explicit_total
            out["effective_total_tds_credit"] = explicit_total
        else:
            out["effective_total_tds_credit"] = (
                computed_sum if computed_sum > 0 else _to_float(out.get("total_tds_credit_claimed"))
            )
        return out

    tds_sal = _to_float(raw.get("total_tds_salary"))
    tds_non_sal = _to_float(raw.get("total_tds_non_salary"))
    adv = _to_float(raw.get("total_advance_tax"))
    explicit_credit = _to_float(raw.get("total_tax_credit"))
    if "total_tax_credit" in corrected_keys or "total_tds_credit_claimed" in corrected_keys:
        explicit_credit = _to_float(
            raw.get("total_tds_credit_claimed", raw.get("total_tax_credit")), explicit_credit
        )
        if tds_non_sal == 0.0:
            tds_sal = explicit_credit
    elif tds_sal == 0.0 and explicit_credit > 0 and tds_non_sal == 0.0:
        tds_sal = explicit_credit

    sal_rows = []
    if tds_sal > 0 or _to_float(raw.get("salary_credited")) > 0:
        sal_rows.append(
            {
                "deductor_name": raw.get("deductor_name", "Employer"),
                "deductor_tan": raw.get("deductor_tan", ""),
                "section": "192",
                "total_amount_credited": _to_float(raw.get("salary_credited")),
                "total_tax_deducted": tds_sal,
                "total_tax_deposited": tds_sal,
                "booking_status": "MATCHED",
            }
        )

    non_sal_rows = []
    if tds_non_sal > 0:
        non_sal_rows.append(
            {
                "deductor_name": raw.get("non_salary_deductor", "Deductor"),
                "section": raw.get("non_salary_section", "194J"),
                "total_amount_credited": _to_float(raw.get("non_salary_credited")),
                "total_tax_deducted": tds_non_sal,
                "total_tax_deposited": tds_non_sal,
                "booking_status": "MATCHED",
            }
        )

    return {
        "tds_salary_part_a": sal_rows,
        "tds_non_salary_part_b": non_sal_rows,
        "advance_tax_challans_part_d": [{"tax_paid": adv}] if adv > 0 else [],
        "total_tds_credit_claimed": explicit_credit or (tds_sal + tds_non_sal),
        "total_advance_tax_paid": adv,
        "effective_total_tds_credit": explicit_credit or (tds_sal + tds_non_sal),
    }


def normalize_ais_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Converts either AISTISParser dict or seeded flat dict into canonical AIS schema."""
    if not raw:
        return {}
    if "items" in raw:
        return copy.deepcopy(raw)

    items = []
    sav = _to_float(raw.get("savings_interest"))
    div = _to_float(raw.get("dividend_income"))
    sal = _to_float(raw.get("salary_income"))
    tds_rep = _to_float(raw.get("tds_reported"))
    prof = _to_float(raw.get("professional_receipts"))

    if sal > 0 or tds_rep > 0:
        items.append(
            {
                "info_code": "TDS-192",
                "category": "Salary",
                "gross_amount": sal,
                "taxable_amount": sal,
                "tax_deducted": tds_rep,
            }
        )
    if prof > 0:
        items.append(
            {
                "info_code": "TDS-194J",
                "category": "Professional Receipts",
                "gross_amount": prof,
                "taxable_amount": prof,
                "tax_deducted": _to_float(raw.get("tds_194j")),
            }
        )
    if sav > 0:
        items.append(
            {
                "info_code": "INT-SAV",
                "category": "Savings Bank Interest",
                "gross_amount": sav,
                "taxable_amount": sav,
                "tax_deducted": 0.0,
            }
        )
    if div > 0:
        items.append(
            {
                "info_code": "DIV-001",
                "category": "Dividend",
                "gross_amount": div,
                "taxable_amount": div,
                "tax_deducted": _to_float(raw.get("dividend_tds")),
            }
        )

    return {
        "items": items,
        "total_reported_income": sum(_to_float(i.get("taxable_amount")) for i in items),
        "total_tds_reported": sum(_to_float(i.get("tax_deducted")) for i in items),
    }


def resolve_client_documents_for_engine(
    db: Session,
    client_id: Optional[str],
    client_pan: str,
    case_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Loads authoritative documents from DB by client_id / case_id (or PAN fallback),
    applies verified/CA corrections over immutable originals, preserves citations &
    correction history, and returns a normalized bundle ready for ReconciliationEngine.
    """
    repo = TaxpayerRepository(db)
    docs: List[DBUploadedDocument] = []
    if client_id:
        docs = repo.get_documents_by_client_id(client_id, case_id=case_id)
    if not docs and client_pan:
        docs = repo.get_documents_by_pan(client_pan, case_id=case_id)

    active_docs = sorted(
        [d for d in docs if (d.ca_review_status or "").upper() != "REJECTED"],
        key=lambda d: str(d.uploaded_at or ""),
    )

    f16_norm: Optional[Dict[str, Any]] = None
    f16_orig: Optional[Dict[str, Any]] = None
    f26as_norm: Optional[Dict[str, Any]] = None
    f26as_orig: Optional[Dict[str, Any]] = None
    f26as_followup: Optional[Dict[str, Any]] = None
    ais_norm: Optional[Dict[str, Any]] = None
    tis_norm: Optional[Dict[str, Any]] = None
    form_16a_docs: List[Dict[str, Any]] = []
    business_data: Optional[Dict[str, Any]] = None
    gst_data: Optional[Dict[str, Any]] = None
    bank_data: Optional[Dict[str, Any]] = None
    cg_data: Optional[Dict[str, Any]] = None
    property_data: Optional[Dict[str, Any]] = None
    investment_data: Optional[Dict[str, Any]] = None
    originals: Dict[str, Any] = {}
    all_citations: List[Dict[str, Any]] = []
    applied_corrections: List[Dict[str, Any]] = []
    source_documents: List[Dict[str, Any]] = []
    parsed_by_subtype: Dict[str, List[Dict[str, Any]]] = {}
    duplicate_ledger_pairs: List[Dict[str, Any]] = []
    duplicate_sha_docs: List[Dict[str, Any]] = []
    seen_sha: Dict[str, DBUploadedDocument] = {}
    seen_fingerprints: Dict[str, Dict[str, str]] = {}

    parsed_count = 0
    verified_count = 0
    pending_review_count = 0
    unverified_correction_fields = 0

    for d in active_docs:
        cat_canon = canonical_doc_category(d.category)
        proc_status = (d.processing_status or "UPLOADED").upper()
        rev_status = (d.ca_review_status or "PENDING_REVIEW").upper()

        has_parsed_payload = False
        eff_raw, orig_raw, doc_cits, doc_corrs, unverified_corr = _build_effective_doc_payload(d)
        if proc_status == "PARSED" and isinstance(eff_raw, dict) and len(eff_raw) > 0:
            has_parsed_payload = True
            parsed_count += 1

        if rev_status == "VERIFIED":
            verified_count += 1
        elif rev_status == "PENDING_REVIEW":
            pending_review_count += 1

        unverified_correction_fields += unverified_corr
        all_citations.extend(doc_cits)
        applied_corrections.extend(doc_corrs)
        corr_keys = {c["field_key"] for c in doc_corrs}

        # Detect SHA-256 duplicates, cross-format duplicate invoices & CSV/XLSX equivalent ledger duplicates
        dup_meta = eff_raw.get("_phase8_duplicate_analysis") or {} if isinstance(eff_raw, dict) else {}
        is_dup_doc = bool(getattr(d, "is_duplicate", False)) or bool(dup_meta.get("is_duplicate_or_possible", False))
        if d.file_hash_sha256:
            if d.file_hash_sha256 in seen_sha:
                is_dup_doc = True
                orig_d = seen_sha[d.file_hash_sha256]
                duplicate_sha_docs.append(
                    {
                        "doc_id": d.id,
                        "filename": d.filename,
                        "original_doc_id": orig_d.id,
                        "original_filename": orig_d.filename,
                        "sha256": d.file_hash_sha256,
                    }
                )
            else:
                seen_sha[d.file_hash_sha256] = d

        eff_nf = dict(eff_raw.get("normalized_financials") or {}) if isinstance(eff_raw, dict) else {}
        inv_dedup = dup_meta.get("invoice_deduplication") or {}
        if inv_dedup.get("duplicate_invoice_count", 0) > 0 and inv_dedup.get("unique_invoice_count", 0) > 0:
            # Partial register overlap: retain only unique non-duplicate invoice rows for revenue/turnover
            if "sales_turnover" in eff_nf:
                eff_nf["sales_turnover"] = inv_dedup.get("deduplicated_taxable_amount")
            if "invoice_total" in eff_nf:
                eff_nf["invoice_total"] = inv_dedup.get("deduplicated_total_amount")
        subtype = str(eff_nf.get("document_subtype") or eff_raw.get("document_subtype") or "") if isinstance(eff_raw, dict) else ""
        norm_fin = eff_nf
        fp = eff_raw.get("ledger_fingerprint") if isinstance(eff_raw, dict) else None
        if fp and subtype in ("SALES_REGISTER", "EXPENSE_LEDGER", "INVOICE_REGISTER", "BANK_TRANSACTIONS"):
            fp_key = f"{subtype}:{fp}"
            if fp_key in seen_fingerprints:
                is_dup_doc = True
                primary_meta = seen_fingerprints[fp_key]
                duplicate_ledger_pairs.append(
                    {
                        "subtype": subtype,
                        "fingerprint": fp,
                        "primary_doc_id": primary_meta["id"],
                        "primary_filename": primary_meta["filename"],
                        "duplicate_doc_id": d.id,
                        "duplicate_filename": d.filename,
                    }
                )
            else:
                seen_fingerprints[fp_key] = {"id": d.id, "filename": d.filename}

        has_neg_disallowed = False
        if norm_fin:
            for rk in ("revenue", "sales_turnover", "gross_salary", "invoice_total", "gst_taxable_supplies"):
                val_chk = norm_fin.get(rk)
                if isinstance(val_chk, (int, float)) and val_chk < 0:
                    has_neg_disallowed = True

        source_documents.append(
            {
                "id": d.id,
                "filename": d.filename,
                "category": cat_canon,
                "raw_category": d.category,
                "document_subtype": subtype,
                "processing_status": proc_status,
                "ca_review_status": rev_status,
                "extraction_engine": d.extraction_engine or "DETERMINISTIC_PDF",
                "evidence_score": d.evidence_score,
                "corrections_count": len(doc_corrs),
                "has_extracted_data": has_parsed_payload,
                "is_duplicate_ledger": is_dup_doc,
                "warnings": eff_raw.get("warnings") or [],
                "identity_metadata": eff_raw.get("identity_metadata") or {},
                "has_negative_disallowed": has_neg_disallowed,
            }
        )

        if not has_parsed_payload:
            continue

        if subtype:
            parsed_by_subtype.setdefault(subtype, []).append(
                {
                    "id": d.id,
                    "filename": d.filename,
                    "ca_review_status": rev_status,
                    "is_duplicate_ledger": is_dup_doc,
                    "normalized": norm_fin,
                    "effective": eff_raw,
                    "original": orig_raw,
                    "line_items": eff_raw.get("line_items") or [],
                    "warnings": eff_raw.get("warnings") or [],
                    "identity_metadata": eff_raw.get("identity_metadata") or {},
                }
            )

        if is_dup_doc:
            continue

        # Merge Form 16 Part A + Part B cleanly without overwriting one with the other
        # Never classify Form 16A non-salary certificates as salary TDS
        if subtype == "FORM_16A" or (isinstance(eff_raw, dict) and eff_raw.get("tds_classification") == "NON_SALARY"):
            if isinstance(eff_raw.get("form_16a"), dict):
                form_16a_docs.append({"doc_id": d.id, "filename": d.filename, **eff_raw["form_16a"]})
            originals.setdefault("FORM_16A", []).append(orig_raw) if isinstance(originals.get("FORM_16A"), list) else originals.__setitem__("FORM_16A", [orig_raw])
        elif cat_canon == "FORM_16" or subtype in ("FORM_16_PART_A", "FORM_16_PART_B"):
            cand_norm = normalize_form16_payload(eff_raw, corr_keys)
            cand_orig = normalize_form16_payload(orig_raw)
            if f16_norm is None:
                f16_norm = cand_norm
                f16_orig = cand_orig
            else:
                if _to_float((cand_norm.get("part_b") or {}).get("gross_salary")) > 0 and _to_float((f16_norm.get("part_b") or {}).get("gross_salary")) == 0.0:
                    f16_norm["part_b"] = cand_norm["part_b"]
                    f16_orig["part_b"] = cand_orig.get("part_b") or {}
                if _to_float((cand_norm.get("part_a") or {}).get("total_tax_deposited")) > 0 and _to_float((f16_norm.get("part_a") or {}).get("total_tax_deposited")) == 0.0:
                    f16_norm["part_a"] = cand_norm["part_a"]
                    f16_orig["part_a"] = cand_orig.get("part_a") or {}
            originals["FORM_16"] = f16_orig
        elif cat_canon == "FORM_26AS" or subtype in ("FORM_26AS", "CORRECTED_FORM_26AS"):
            cand_norm = normalize_form26as_payload(eff_raw, corr_keys)
            cand_orig = normalize_form26as_payload(orig_raw)
            if subtype == "CORRECTED_FORM_26AS" or bool(eff_raw.get("is_corrected_statement")) or f26as_norm is not None:
                f26as_followup = {
                    "doc_id": d.id,
                    "filename": d.filename,
                    "ca_review_status": rev_status,
                    "normalized": cand_norm,
                    "original": cand_orig,
                }
                if f26as_norm is None or rev_status == "VERIFIED":
                    f26as_norm = cand_norm
                    if f26as_orig is None:
                        f26as_orig = cand_orig
            else:
                f26as_norm = cand_norm
                f26as_orig = cand_orig
            originals["FORM_26AS"] = f26as_orig
        elif subtype == "TIS" or (cat_canon == "AIS_TIS" and (d.category or "").upper() == "TIS"):
            tis_norm = normalize_ais_payload(eff_raw)
            if ais_norm is None:
                # Keep AIS and TIS distinct when both exist; only fall back to TIS if no AIS exists
                originals["TIS"] = normalize_ais_payload(orig_raw)
        elif cat_canon == "AIS_TIS" or subtype == "AIS":
            if ais_norm is None:
                ais_norm = normalize_ais_payload(eff_raw)
                originals["AIS_TIS"] = normalize_ais_payload(orig_raw)
        elif subtype in ("PROFIT_LOSS", "SALES_REGISTER", "EXPENSE_LEDGER", "INVOICE_REGISTER", "BALANCE_SHEET", "FREELANCE_INVOICES") or (
            cat_canon == "BUSINESS_RECORD"
            and subtype not in (
                "AGRICULTURAL_SALE_RECEIPT",
                "FARM_EXPENSE_BILL",
                "FARM_DECLARATION",
                "AGRICULTURAL_LAND_RECORD",
                "PURCHASE_INVOICE",
                "EXPENSE_BILL",
            )
        ):
            if business_data is None:
                business_data = dict(eff_raw)
                originals["BUSINESS_RECORD"] = orig_raw
            else:
                # Enrich aggregate business view without losing specific subtype docs in parsed_by_subtype
                for k, v in eff_raw.items():
                    if k in ("revenue", "sales_turnover", "total_expenses", "book_profit", "invoice_total", "total_assets", "total_liabilities_and_equity", "receivables", "current_year_pbt") and v is not None:
                        business_data.setdefault(k, v)
        elif subtype in ("GST_SUMMARY", "GSTR_1_OUTWARD", "GSTR_3B_SUMMARY") or (
            cat_canon == "GST_RETURN" and subtype not in ("PURCHASE_INVOICE", "GST_PURCHASE_BILL", "GST_PAYMENT_RECEIPT", "FARM_EXPENSE_BILL")
        ):
            if gst_data is None or subtype in ("GST_SUMMARY", "GSTR_1_OUTWARD", "GSTR_3B_SUMMARY"):
                gst_data = eff_raw
                originals["GST_RETURN"] = orig_raw
        elif cat_canon == "BANK_STATEMENT" or subtype in ("BANK_RECEIPTS_SUMMARY", "BANK_TRANSACTIONS", "BANK_STATEMENT"):
            if bank_data is None:
                bank_data = dict(eff_raw)
                originals["BANK_STATEMENT"] = orig_raw
            else:
                for k, v in eff_raw.items():
                    if v is not None and k not in ("document_subtype", "line_items", "citations"):
                        bank_data.setdefault(k, v)
        elif cat_canon == "CAPITAL_GAINS_STATEMENT":
            if cg_data is None:
                cg_data = dict(eff_raw)
                originals["CAPITAL_GAINS_STATEMENT"] = orig_raw
            else:
                for num_k in ("stcg_111a", "stcg_slab", "ltcg_112a", "ltcg_112", "total_capital_gains", "ltcg_112a_sale_consideration", "ltcg_112a_cost"):
                    cg_data[num_k] = round(_to_float(cg_data.get(num_k)) + _to_float(eff_raw.get(num_k)), 2)
                for list_k in ("trades", "schedule_112a_rows"):
                    if eff_raw.get(list_k):
                        cg_data[list_k] = list(cg_data.get(list_k) or []) + list(eff_raw.get(list_k) or [])
        elif cat_canon == "PROPERTY_DOCUMENT" or subtype in ("RENT_STATEMENT", "MUNICIPAL_TAX_RECEIPT"):
            if property_data is None:
                property_data = dict(eff_raw)
                originals["PROPERTY_DOCUMENT"] = orig_raw
            else:
                for k, v in eff_raw.items():
                    if v is not None:
                        property_data[k] = v
        elif cat_canon == "INVESTMENT_PROOF":
            investment_data = eff_raw
            originals["INVESTMENT_PROOF"] = orig_raw

    core_parsed_docs = [
        sd
        for sd in source_documents
        if sd["has_extracted_data"]
        and (sd["category"] in CORE_RECONCILIATION_CATEGORIES or sd.get("document_subtype"))
    ]

    # Build clean flattened extracted line items across all non-duplicate parsed documents
    # Choosing at most one detailed ledger subtype for REVENUE and EXPENSE avoids double-counting P&L summaries.
    detailed_rev_subtype = next(
        (sub for sub in ("INVOICE_REGISTER", "SALES_REGISTER", "FREELANCE_INVOICES") if parsed_by_subtype.get(sub)),
        None,
    )
    detailed_exp_subtype = next(
        (sub for sub in ("EXPENSE_LEDGER",) if parsed_by_subtype.get(sub)),
        None,
    )
    normalized_line_items: List[Dict[str, Any]] = []
    for subtype_key, doc_entries in parsed_by_subtype.items():
        for entry in doc_entries:
            if entry.get("is_duplicate_ledger"):
                continue
            doc_id = entry.get("id", "")
            fname = entry.get("filename", "")
            raw_items = entry.get("line_items") or []
            for li in raw_items:
                if li.get("is_subtotal"):
                    continue
                amt = li.get("amount")
                if amt is None and li.get("tds") is not None:
                    amt = li.get("tds")
                if amt is None:
                    continue
                if subtype_key == detailed_rev_subtype:
                    cat_tag = "SALES" if subtype_key == "SALES_REGISTER" else ("INVOICE" if subtype_key == "INVOICE_REGISTER" else "PROFESSIONAL_RECEIPT")
                elif subtype_key == detailed_exp_subtype:
                    cat_tag = "EXPENSE"
                elif subtype_key == "BALANCE_SHEET":
                    cat_tag = f"BALANCE_SHEET_{str(li.get('side') or 'ITEM').upper()}"
                else:
                    cat_tag = subtype_key
                desc = li.get("description") or li.get("label") or li.get("quarter") or subtype_key
                if li.get("date"):
                    desc = f"{li.get('date')} — {desc}"
                if li.get("quarter") and li.get("tds") is not None:
                    desc = f"{li.get('quarter')} Paid ₹{float(li.get('amount_paid') or 0):,.0f} | TDS"
                normalized_line_items.append(
                    {
                        "document_id": doc_id,
                        "filename": fname,
                        "document_type": subtype_key,
                        "location": li.get("location") or f"page {li.get('page_number', 1)}",
                        "category": cat_tag,
                        "description": str(desc),
                        "amount": float(amt),
                        "citation": f"{fname} ({li.get('location') or 'page ' + str(li.get('page_number', 1))})",
                    }
                )

    return {
        "f16_data": f16_norm,
        "f16a_data": form_16a_docs,
        "f26as_data": f26as_norm,
        "f26as_followup": f26as_followup,
        "ais_data": ais_norm,
        "tis_data": tis_norm,
        "business_data": business_data,
        "gst_data": gst_data,
        "bank_data": bank_data,
        "cg_data": cg_data,
        "property_data": property_data,
        "investment_data": investment_data,
        "parsed_by_subtype": parsed_by_subtype,
        "line_items": normalized_line_items,
        "duplicate_ledger_pairs": duplicate_ledger_pairs,
        "duplicate_sha_docs": duplicate_sha_docs,
        "originals": originals,
        "citations": all_citations,
        "applied_corrections": applied_corrections,
        "source_documents": source_documents,
        "validation_summary": {
            "total_docs": len(source_documents),
            "parsed_docs": parsed_count,
            "core_parsed_docs": len(core_parsed_docs),
            "verified_docs": verified_count,
            "pending_review_docs": pending_review_count,
            "applied_corrections_count": len(applied_corrections),
            "unverified_correction_fields": unverified_correction_fields,
            "has_validated_data": parsed_count > 0 or len(core_parsed_docs) > 0,
            "duplicate_count": len(duplicate_ledger_pairs) + len(duplicate_sha_docs),
        },
    }


def derive_validated_tax_inputs_from_db(
    db: Session,
    client_id: Optional[str],
    client_pan: str,
    case_id: Optional[str] = None,
    assessment_year: str = "2025-26",
    occupation_profile: Optional[str] = None,
    reconciled_rows: Optional[List[Any]] = None,
    client_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Derives deterministic IncomeHeadDetails, DeductionsDetail, prepaid tax credits,
    business/balance-sheet summaries, and FinancialValidationEngine findings
    strictly from validated backend extracted documents, CA corrections, and
    reconciliation resolution outputs.
    """
    from .financial_validator import FinancialValidationEngine

    bundle = resolve_client_documents_for_engine(
        db=db, client_id=client_id, client_pan=client_pan, case_id=case_id
    )
    f16 = bundle.get("f16_data") or {}
    f26as = bundle.get("f26as_data") or {}
    f26as_followup = bundle.get("f26as_followup") or {}
    ais = bundle.get("ais_data") or {}
    by_sub = bundle.get("parsed_by_subtype") or {}
    val_summary = bundle["validation_summary"]

    # Index resolved/persisted reconciliation rows by canonical row_key
    row_map: Dict[str, Dict[str, Any]] = {}
    if reconciled_rows:
        for r in reconciled_rows:
            if hasattr(r, "row_key"):
                rk = r.row_key or r.id
                row_map[rk] = {
                    "is_resolved": bool(r.is_accepted),
                    "resolved_value": _to_float(r.resolved_value) if r.resolved_value is not None else None,
                    "amount_a": r.amount_a,
                    "amount_b": r.amount_b,
                    "ais_value": r.ais_value,
                    "status": r.status,
                }
            elif isinstance(r, dict):
                rk = r.get("id") or r.get("row_key")
                if rk:
                    rv = r.get("resolved_value")
                    row_map[rk] = {
                        "is_resolved": bool(r.get("is_resolved")),
                        "resolved_value": _to_float(rv) if rv is not None else None,
                        "amount_a": r.get("form_16_value"),
                        "amount_b": r.get("form_26as_value"),
                        "ais_value": r.get("ais_value"),
                    }

    # Resolve follow-up document confirmations cleanly
    latest_f26as_nf = (f26as_followup.get("normalized") or {}) if f26as_followup else {}
    tds_recon = row_map.get("row-tds-192")
    if tds_recon and tds_recon["is_resolved"] and tds_recon["resolved_value"] is not None:
        pass
    elif f26as_followup and (f26as_followup.get("ca_review_status") == "VERIFIED") and latest_f26as_nf:
        f26as = latest_f26as_nf

    # 1. Head 1: Salaries
    part_b = f16.get("part_b") or {}
    part_a = f16.get("part_a") or {}
    raw_gross_sal = _to_float(part_b.get("gross_salary"))
    exemptions_10 = _to_float(part_b.get("total_exempt_allowances"))
    std_ded = _to_float(
        part_b.get("standard_deduction_us_16ia"),
        75000.0 if raw_gross_sal > 0 else 0.0,
    )
    prof_tax = _to_float(part_b.get("professional_tax_us_16iii"))

    sal_recon = row_map.get("row-salary-gross")
    if sal_recon and sal_recon["is_resolved"] and sal_recon["resolved_value"] > 0:
        effective_gross_salary = sal_recon["resolved_value"]
    elif raw_gross_sal > 0:
        effective_gross_salary = raw_gross_sal
    else:
        effective_gross_salary = sum(
            _to_float(i.get("total_amount_credited"))
            for i in (f26as.get("tds_salary_part_a") or [])
        )

    # TaxCalculator.compute_* expects gross salary before std_ded/prof_tax because TaxCalculator subtracts std_ded + prof_tax itself
    income_salaries = max(0.0, effective_gross_salary - exemptions_10)

    # 2. Head 3: Business/Profession, Retail/Proprietorship P&L, Corporate Financials & Freelance Receipts
    prof_receipts = 0.0
    for item in f26as.get("tds_non_salary_part_b") or []:
        if str(item.get("section", "")).upper() == "194J":
            prof_receipts += _to_float(item.get("total_amount_credited"))
    if prof_receipts == 0.0:
        for item in ais.get("items") or []:
            if item.get("info_code") == "TDS-194J":
                prof_receipts += _to_float(item.get("taxable_amount"))

    biz_doc = bundle.get("business_data") or {}
    gst_doc = bundle.get("gst_data") or {}
    bank_doc = bundle.get("bank_data") or {}
    cg_doc = bundle.get("cg_data") or {}
    prop_doc = bundle.get("property_data") or {}
    inv_doc = bundle.get("investment_data") or {}

    pnl_entry = (by_sub.get("PROFIT_LOSS") or [None])[-1]
    sales_entry = (by_sub.get("SALES_REGISTER") or [None])[-1]
    exp_entry = (by_sub.get("EXPENSE_LEDGER") or [None])[-1]
    bs_entry = (by_sub.get("BALANCE_SHEET") or [None])[-1]
    inv_reg_entry = (by_sub.get("INVOICE_REGISTER") or [None])[-1]
    unposted_inv_entry = (by_sub.get("UNPOSTED_INVOICE") or [None])[-1]
    gst_entry = (by_sub.get("GST_SUMMARY") or [None])[-1]
    freelance_entry = (by_sub.get("FREELANCE_INVOICES") or [None])[-1]
    decl_entry = (by_sub.get("TAXPAYER_DECLARATION") or [None])[-1]
    rent_entry = (by_sub.get("RENT_STATEMENT") or [None])[-1]
    muni_entry = (by_sub.get("MUNICIPAL_TAX_RECEIPT") or [None])[-1]
    int_cert_entry = (by_sub.get("INTEREST_CERTIFICATE") or by_sub.get("BANK_INTEREST_CERTIFICATE") or [None])[-1]
    fd_advice_entry = (by_sub.get("FIXED_DEPOSIT_ADVICE") or [None])[-1]
    gpf_entry = (by_sub.get("GPF_STATEMENT") or [None])[-1]
    loan_entry = (by_sub.get("LOAN_CONFIRMATION") or [None])[-1]
    fam_entry = (by_sub.get("FAMILY_TRANSFER_CONFIRMATION") or [None])[-1]
    bank_tx_entry = (by_sub.get("BANK_TRANSACTIONS") or by_sub.get("BANK_STATEMENT") or [None])[-1]
    bank_sum_entry = (by_sub.get("BANK_RECEIPTS_SUMMARY") or [None])[-1]

    # Business / Corporate P&L financials
    base_rev = _to_float(
        (pnl_entry["normalized"].get("revenue") if pnl_entry else None)
        or (sales_entry["normalized"].get("sales_turnover") if sales_entry else None)
        or biz_doc.get("gross_turnover")
    )
    base_exp = _to_float(
        (pnl_entry["normalized"].get("total_expenses") if pnl_entry else None)
        or (exp_entry["normalized"].get("total_expenses") if exp_entry else None)
    )
    expense_breakdown = (
        (pnl_entry["normalized"].get("expense_breakdown") if pnl_entry else None)
        or (exp_entry["normalized"].get("expense_breakdown") if exp_entry else None)
        or {}
    )
    base_profit = (
        (pnl_entry["normalized"].get("book_profit") if pnl_entry else None)
        if pnl_entry and pnl_entry["normalized"].get("book_profit") is not None
        else (round(base_rev - base_exp, 2) if base_rev > 0 and base_exp > 0 else None)
    )
    unposted_amt = (
        _to_float(unposted_inv_entry["normalized"].get("taxable_amount_excl_gst"))
        if unposted_inv_entry
        else (
            _to_float(inv_reg_entry["normalized"].get("unposted_invoice_total"))
            if inv_reg_entry
            else 0.0
        )
    )

    co_rev_recon = row_map.get("row-company-revenue")
    revenue_adj = 0.0
    effective_rev = base_rev
    if co_rev_recon and co_rev_recon["is_resolved"] and co_rev_recon["resolved_value"] is not None:
        effective_rev = co_rev_recon["resolved_value"]
        revenue_adj = round(max(0.0, effective_rev - base_rev), 2)
    elif unposted_inv_entry and unposted_inv_entry.get("ca_review_status") == "VERIFIED" and unposted_amt > 0:
        revenue_adj = unposted_amt
        effective_rev = round(base_rev + revenue_adj, 2)

    effective_book_profit = (
        round(effective_rev - base_exp, 2)
        if (effective_rev > 0 and base_exp > 0)
        else (float(base_profit) if base_profit is not None else 0.0)
    )

    # Balance Sheet financials (never co-mingled with P&L unless BS exists)
    bs_nf = bs_entry["normalized"] if bs_entry else {}
    bs_receivables = _to_float(bs_nf.get("receivables")) + revenue_adj if bs_entry else None
    bs_assets = _to_float(bs_nf.get("total_assets")) + revenue_adj if bs_entry else None
    bs_liab_eq = _to_float(bs_nf.get("total_liabilities_and_equity")) + revenue_adj if bs_entry else None
    bs_current_pbt = effective_book_profit if (bs_entry and effective_book_profit is not None) else bs_nf.get("current_year_pbt")

    # Aggregate V3 individual invoice/expense/receipt/farm documents cleanly without double counting
    def _unique_by_ref(entries: List[Dict[str, Any]], ref_keys: Tuple[str, ...]) -> List[Dict[str, Any]]:
        seen: Dict[str, Dict[str, Any]] = {}
        fallback: List[Dict[str, Any]] = []
        for ent in entries:
            nf = ent.get("normalized") or {}
            ref_val = next((str(nf.get(k)).strip().upper() for k in ref_keys if nf.get(k)), None)
            if ref_val:
                seen[ref_val] = ent
            else:
                fallback.append(ent)
        return list(seen.values()) + fallback

    fee_inv_entries = _unique_by_ref(by_sub.get("PROFESSIONAL_FEE_INVOICE") or [], ("invoice_number",))
    fee_inv_total = round(
        sum(_to_float((e.get("normalized") or {}).get("taxable_amount") or (e.get("normalized") or {}).get("invoice_total")) for e in fee_inv_entries),
        2,
    )
    exp_inv_entries = _unique_by_ref(
        (by_sub.get("EXPENSE_BILL") or []) + (by_sub.get("PURCHASE_INVOICE") or []),
        ("invoice_number",),
    )
    prof_expense_bills_total = round(
        sum(_to_float((e.get("normalized") or {}).get("taxable_amount") or (e.get("normalized") or {}).get("invoice_total")) for e in exp_inv_entries),
        2,
    )
    sales_inv_entries = _unique_by_ref(by_sub.get("SALES_INVOICE") or [], ("invoice_number",))
    sales_inv_total = round(
        sum(_to_float((e.get("normalized") or {}).get("taxable_amount") or (e.get("normalized") or {}).get("invoice_total")) for e in sales_inv_entries),
        2,
    )

    f16a_list = bundle.get("f16a_data") or []
    f16a_194j_paid = round(
        sum(_to_float(c.get("amount_paid_credited")) for c in f16a_list if "194J" in str(c.get("section") or "").upper()),
        2,
    )
    f16a_194j_tds = round(
        sum(_to_float(c.get("tax_deposited") or c.get("tax_deducted")) for c in f16a_list if "194J" in str(c.get("section") or "").upper()),
        2,
    )

    stu_rec_recon = row_map.get("row-student-receipts")
    freelance_total = _to_float(freelance_entry["normalized"].get("invoice_total")) if freelance_entry else 0.0
    if freelance_total == 0.0 and fee_inv_total > 0 and not pnl_entry:
        freelance_total = fee_inv_total
    declared_consulting = _to_float(decl_entry["normalized"].get("declared_consulting_receipts")) if decl_entry else 0.0
    if prof_receipts == 0.0:
        if stu_rec_recon and stu_rec_recon["is_resolved"] and stu_rec_recon["resolved_value"] is not None:
            prof_receipts = stu_rec_recon["resolved_value"]
        elif freelance_total > 0 and (
            not declared_consulting
            or (freelance_entry and freelance_entry.get("ca_review_status") == "VERIFIED")
            or bool(fee_inv_entries)
        ):
            prof_receipts = freelance_total
        elif f16a_194j_paid > 0:
            prof_receipts = f16a_194j_paid
        elif declared_consulting > 0:
            prof_receipts = declared_consulting

    discovery = (client_profile or {}).get("intake_discovery") or {}
    biz_disc = discovery.get("businessProfession") or {}
    pres_election = str(biz_disc.get("presumptiveElection") or "").upper()
    ca_pres_validated = bool(biz_disc.get("caPresumptiveValidated"))
    has_actual_prof_expenses = prof_expense_bills_total > 0 and pres_election != "44ADA" and not ca_pres_validated
    is_44ada_active = bool(
        not has_actual_prof_expenses
        and (
            (prof_receipts > 0 and any(str(i.get("section", "")).upper() == "194J" for i in (f26as.get("tds_non_salary_part_b") or [])))
            or (prof_receipts > 0 and pres_election == "44ADA" and ca_pres_validated)
        )
    )

    biz_pgbp_profit = 0.0
    if pnl_entry and effective_book_profit is not None:
        biz_pgbp_profit = float(effective_book_profit)
    elif biz_doc and (
        biz_doc.get("presumptive_income_44ad") or biz_doc.get("net_profit") or biz_doc.get("min_44ad_presumptive_income") or biz_doc.get("gross_turnover")
    ):
        biz_pgbp_profit = _to_float(
            biz_doc.get("presumptive_income_44ad")
            or biz_doc.get("net_profit")
            or biz_doc.get("min_44ad_presumptive_income")
        )
        if biz_pgbp_profit == 0.0 and _to_float(biz_doc.get("gross_turnover")) > 0:
            dig = _to_float(biz_doc.get("digital_upi_receipts"))
            cash = _to_float(biz_doc.get("cash_receipts"))
            if dig > 0 or cash > 0:
                biz_pgbp_profit = round(dig * 0.06 + cash * 0.08, 2)
            else:
                biz_pgbp_profit = round(_to_float(biz_doc.get("gross_turnover")) * 0.08, 2)
    elif gst_doc and _to_float(gst_doc.get("taxable_turnover")) > 0:
        biz_pgbp_profit = round(_to_float(gst_doc.get("taxable_turnover")) * 0.08, 2)
    elif (occupation_profile in ("SHOPKEEPER_RETAIL", "BUSINESS_OWNER")) and _to_float(bank_doc.get("total_credits")) > 0:
        upi_c = _to_float(bank_doc.get("upi_digital_credits"))
        tot_c = _to_float(bank_doc.get("total_credits"))
        cash_c = max(0.0, tot_c - upi_c)
        biz_pgbp_profit = round(upi_c * 0.06 + cash_c * 0.08, 2)

    if "row-44ad-profit" in row_map and row_map["row-44ad-profit"]["is_resolved"] and row_map["row-44ad-profit"]["resolved_value"] is not None:
        biz_pgbp_profit = row_map["row-44ad-profit"]["resolved_value"]

    if (occupation_profile or "").upper() == "FARMER":
        income_pgbp = 0.0
    elif prof_receipts > 0 and not pnl_entry:
        if is_44ada_active:
            income_pgbp = round(prof_receipts * 0.50, 2)
        elif has_actual_prof_expenses:
            income_pgbp = round(max(0.0, prof_receipts - prof_expense_bills_total), 2)
        else:
            income_pgbp = round(prof_receipts, 2)
    else:
        income_pgbp = round(biz_pgbp_profit, 2)

    # 3. Head 5: Other Sources (Savings Interest + FD Interest + Dividend; strictly exclude FD principals, loans & separate family gifts)
    bank_int = _to_float(
        (bank_sum_entry["normalized"].get("savings_interest") if bank_sum_entry else None)
        or (bank_tx_entry["normalized"].get("savings_interest") if bank_tx_entry else None)
        or (bank_tx_entry["effective"].get("savings_interest_credits_identified") if bank_tx_entry else None)
        or bank_doc.get("savings_interest_credited")
        or bank_doc.get("savings_interest_credits_identified")
    )
    farm_decl_entry = (by_sub.get("FARM_DECLARATION") or [None])[-1]
    decl_int = _to_float(
        (decl_entry["normalized"].get("declared_interest") if decl_entry else None)
        or (farm_decl_entry["normalized"].get("declared_interest") if farm_decl_entry else None)
    )
    cert_sav = _to_float(
        (int_cert_entry["normalized"].get("savings_interest") if int_cert_entry else None)
        or (int_cert_entry["effective"].get("savings_interest_total") if int_cert_entry else None)
    )
    cert_fd = _to_float(
        (int_cert_entry["effective"].get("fd_gross_interest") if int_cert_entry else None)
        or (fd_advice_entry["effective"].get("fy_gross_interest") if fd_advice_entry else None)
    )
    savings_interest = cert_sav if cert_sav > 0 else (bank_int or decl_int)
    fd_interest = _to_float(bank_doc.get("fd_interest_credited")) or cert_fd
    dividend_income = _to_float(cg_doc.get("dividend_income"))
    ais_sav = 0.0
    ais_fd = 0.0
    ais_div = 0.0
    for item in ais.get("items") or []:
        code = str(item.get("info_code", "") or "").upper()
        cat = str(item.get("category", "") or "")
        cat_low = cat.lower()
        # Avoid double counting AIS SFT rows that explicitly overlap with TDS-194A / INT-TD
        if "sft" in code.lower() and (item.get("overlaps_with") or "deposit" in cat_low or "term" in cat_low):
            continue
        ais_val = _to_float(
            item.get("taxable_amount")
            if item.get("taxable_amount") is not None
            else (item.get("processed_amount") if item.get("processed_amount") is not None else item.get("gross_amount"))
        )
        if code in ("TDS-194A", "INT-TD") or "term deposit" in cat_low or "fixed deposit" in cat_low or "194a" in cat_low:
            ais_fd += ais_val
        elif code == "INT-SAV" or "saving" in cat_low or ("interest" in cat_low and not code.startswith("TDS-194")):
            ais_sav += ais_val
        elif code == "DIV-001" or "dividend" in cat_low:
            ais_div += ais_val
    if ais_sav > 0 and not (decl_int > 0 and savings_interest == decl_int):
        savings_interest = ais_sav
    if ais_fd > 0 and fd_interest == 0.0:
        fd_interest = ais_fd
    if ais_div > 0:
        dividend_income = ais_div

    for rk_int in ("row-shop-interest", "row-ais-savings-interest"):
        if rk_int in row_map and row_map[rk_int]["is_resolved"] and row_map[rk_int]["resolved_value"] is not None:
            savings_interest = row_map[rk_int]["resolved_value"]
    if "row-fd-interest" in row_map and row_map["row-fd-interest"]["is_resolved"] and row_map["row-fd-interest"]["resolved_value"] is not None:
        fd_interest = row_map["row-fd-interest"]["resolved_value"]
    if "row-ais-dividend" in row_map and row_map["row-ais-dividend"]["is_resolved"] and row_map["row-ais-dividend"]["resolved_value"] is not None:
        dividend_income = row_map["row-ais-dividend"]["resolved_value"]

    loan_excluded = _to_float(
        (loan_entry["normalized"].get("loan_principal_credited") if loan_entry else None)
        or (bank_sum_entry["normalized"].get("loan_receipts") if bank_sum_entry else None)
        or (bank_tx_entry["normalized"].get("loan_receipts") if bank_tx_entry else None)
        or (bank_tx_entry["effective"].get("loan_credits_identified") if bank_tx_entry else None)
    )
    family_transfer_separate = _to_float(
        (fam_entry["normalized"].get("family_transfer_amount") if fam_entry else None)
        or (bank_sum_entry["normalized"].get("family_support_transfer") if bank_sum_entry else None)
        or (bank_tx_entry["normalized"].get("family_support_transfer") if bank_tx_entry else None)
        or (bank_tx_entry["effective"].get("family_gift_credits_identified") if bank_tx_entry else None)
    )
    fd_principal_excluded = _to_float(
        (fd_advice_entry["effective"].get("principal_amount") if fd_advice_entry else None)
        or bank_doc.get("non_income_fd_principal_transfers")
    )

    # Agricultural Land, Produce Receipts & Cultivation Cost Separation (Customer 5 / Sec 10(1))
    agri_sale_entries = _unique_by_ref(by_sub.get("AGRICULTURAL_SALE_RECEIPT") or [], ("receipt_reference",))
    agri_exp_entries = _unique_by_ref(by_sub.get("FARM_EXPENSE_BILL") or [], ("invoice_number",))
    land_entries = by_sub.get("AGRICULTURAL_LAND_RECORD") or []
    agri_gross = round(sum(_to_float((e.get("normalized") or {}).get("gross_sale_value")) for e in agri_sale_entries), 2)
    agri_mkt = round(sum(_to_float((e.get("normalized") or {}).get("market_charges")) for e in agri_sale_entries), 2)
    agri_cult = round(
        sum(_to_float((e.get("normalized") or {}).get("taxable_amount") or (e.get("normalized") or {}).get("invoice_total")) for e in agri_exp_entries),
        2,
    )
    if agri_gross == 0.0 and farm_decl_entry:
        agri_gross = _to_float(farm_decl_entry["normalized"].get("declared_crop_gross_sales"))
        agri_mkt = _to_float(farm_decl_entry["normalized"].get("declared_market_charges"))
        agri_cult = _to_float(farm_decl_entry["normalized"].get("declared_cultivation_expense"))
    net_agri_income = round(max(0.0, agri_gross - agri_mkt - agri_cult), 2) if agri_gross > 0 else 0.0

    # 4. Head 4: Capital Gains & Head 2: House Property
    stcg_111a = _to_float(cg_doc.get("stcg_111a"))
    stcg_slab = _to_float(cg_doc.get("stcg_slab"))
    ltcg_112a = _to_float(cg_doc.get("ltcg_112a"))
    ltcg_112 = _to_float(cg_doc.get("ltcg_112"))
    for item in ais.get("items") or []:
        if item.get("info_code") == "SFT-017":
            stcg_111a = max(stcg_111a, _to_float(item.get("taxable_amount")))
    if "row-ais-capital-gains" in row_map and row_map["row-ais-capital-gains"]["is_resolved"] and row_map["row-ais-capital-gains"]["resolved_value"] is not None:
        stcg_111a = row_map["row-ais-capital-gains"]["resolved_value"]

    rent_receipt_entries = _unique_by_ref(by_sub.get("RENT_RECEIPT") or [], ("reference",))
    rent_receipts_total = round(
        sum(_to_float((e.get("normalized") or {}).get("receipt_amount")) for e in rent_receipt_entries),
        2,
    )
    rent_agmt_entry = (by_sub.get("RENT_AGREEMENT") or [None])[-1]
    hp_income = 0.0
    hp_gross_rent = _to_float(
        (rent_entry["normalized"].get("annual_gross_rent") if rent_entry else None)
        or (rent_receipts_total if rent_receipts_total > 0 else None)
        or (rent_agmt_entry["normalized"].get("annual_gross_rent") if rent_agmt_entry else None)
        or (decl_entry["normalized"].get("declared_gross_rent") if decl_entry else None)
        or prop_doc.get("annual_rent_received")
    )
    if hp_gross_rent == 0.0:
        hp_gross_rent = sum(
            _to_float(i.get("gross_amount"))
            for i in (ais.get("items") or [])
            if "rent" in str(i.get("category", "")).lower()
        )
    hp_muni_paid: Optional[float] = None
    muni_recon = row_map.get("row-shop-municipal-tax")
    if muni_recon and muni_recon["is_resolved"] and muni_recon["resolved_value"] is not None:
        hp_muni_paid = muni_recon["resolved_value"]
    elif muni_entry and muni_entry.get("ca_review_status") == "VERIFIED" and muni_entry["normalized"].get("municipal_tax_paid") is not None:
        hp_muni_paid = float(muni_entry["normalized"]["municipal_tax_paid"])
    elif prop_doc.get("municipal_taxes_paid") is not None:
        hp_muni_paid = float(prop_doc["municipal_taxes_paid"])

    loan_int_24b = _to_float(prop_doc.get("housing_loan_interest_24b"))
    hp_nav_before_std: Optional[float] = None
    if hp_gross_rent > 0:
        hp_nav_before_std = round(max(0.0, hp_gross_rent - (hp_muni_paid or 0.0)), 2)
        hp_income = round(hp_nav_before_std * 0.70 - loan_int_24b, 2)
    elif loan_int_24b > 0:
        hp_income = -min(loan_int_24b, 200000.0)

    total_other_sources = savings_interest + fd_interest + dividend_income
    gross_total_income = income_salaries + hp_income + income_pgbp + stcg_111a + stcg_slab + ltcg_112a + ltcg_112 + total_other_sources

    # 5. Chapter VI-A Deductions (from validated Form 16 Part B + GPF + Investment Proofs)
    gpf_sub = _to_float((gpf_entry["effective"].get("total_subscription") if gpf_entry else None))
    sec_80c = max(_to_float(part_b.get("deductions_80c")), _to_float(inv_doc.get("sec_80c_amount")), _to_float(prop_doc.get("principal_repaid_80c")), gpf_sub)
    sec_80ccd = max(_to_float(part_b.get("deductions_80ccd_1b")), _to_float(inv_doc.get("sec_80ccd_1b_nps")))
    sec_80ccd_2 = max(_to_float(part_b.get("deductions_80ccd_2")), _to_float(inv_doc.get("sec_80ccd_2_employer_nps")))
    sec_80d = max(_to_float(part_b.get("deductions_80d")), _to_float(inv_doc.get("sec_80d_amount")))
    sec_80tta = min(savings_interest, 10000.0) if savings_interest > 0 else 0.0
    for ch in part_b.get("chapter_via_deductions") or []:
        sec = str(ch.get("section", "")).upper()
        amt = _to_float(ch.get("deductible_amount", ch.get("gross_amount")))
        if sec == "80C":
            sec_80c = max(sec_80c, amt)
        elif "80CCD(2)" in sec or "80CCD_2" in sec:
            sec_80ccd_2 = max(sec_80ccd_2, amt)
        elif "80CCD" in sec:
            sec_80ccd = max(sec_80ccd, amt)
        elif sec == "80D":
            sec_80d = max(sec_80d, amt)
        elif "80TTA" in sec:
            sec_80tta = max(sec_80tta, amt)

    # 6. Safe TDS & Advance Tax Credits (respecting resolved reconciliation values / portal safe values)
    sal_tds_credit = 0.0
    if "row-tds-192" in row_map:
        sal_tds_credit = row_map["row-tds-192"]["resolved_value"]
    elif f26as.get("tds_salary_part_a"):
        sal_tds_credit = sum(
            _to_float(i.get("total_tax_deposited"))
            for i in f26as.get("tds_salary_part_a") or []
        )
    elif part_a.get("total_tax_deposited") is not None:
        sal_tds_credit = _to_float(part_a.get("total_tax_deposited"))

    non_sal_tds_credit = 0.0
    if "row-tds-194j" in row_map:
        non_sal_tds_credit += row_map["row-tds-194j"]["resolved_value"]
    else:
        f26as_194j_sum = sum(
            _to_float(i.get("total_tax_deposited"))
            for i in (f26as.get("tds_non_salary_part_b") or [])
            if str(i.get("section", "")) == "194J"
        )
        non_sal_tds_credit += (f26as_194j_sum if f26as_194j_sum > 0 else f16a_194j_tds)
    if "row-tds-194a" in row_map:
        non_sal_tds_credit += row_map["row-tds-194a"]["resolved_value"]
    else:
        f26as_non_194j = sum(
            _to_float(i.get("total_tax_deposited"))
            for i in (f26as.get("tds_non_salary_part_b") or [])
            if str(i.get("section", "")) != "194J"
        )
        if f26as_non_194j > 0:
            non_sal_tds_credit += f26as_non_194j
        elif bundle.get("f16a_data"):
            non_sal_tds_credit += sum(
                _to_float(c.get("tax_deposited") or c.get("tax_deducted"))
                for c in bundle.get("f16a_data") or []
                if "194J" not in str(c.get("section") or "").upper()
            )

    prepaid_tds = sal_tds_credit + non_sal_tds_credit
    if prepaid_tds == 0.0 and _to_float(f26as.get("effective_total_tds_credit")) > 0:
        prepaid_tds = _to_float(f26as.get("effective_total_tds_credit"))

    advance_tax = _to_float(f26as.get("total_advance_tax_paid"))
    if advance_tax == 0.0 and f26as.get("advance_tax_challans_part_d"):
        advance_tax = sum(
            _to_float(c.get("tax_paid")) for c in f26as.get("advance_tax_challans_part_d") or []
        )
    if advance_tax == 0.0 and (by_sub.get("CHALLAN_280")):
        advance_tax = round(
            sum(_to_float((ch.get("effective") or {}).get("advance_tax") or (ch.get("effective") or {}).get("tax_paid")) for ch in by_sub["CHALLAN_280"]),
            2,
        )

    unresolved_rows = [k for k, v in row_map.items() if not v["is_resolved"]]
    if not val_summary["has_validated_data"]:
        validation_status = "NO_EXTRACTED_DOCS"
    elif len(unresolved_rows) > 0:
        validation_status = "UNRESOLVED_DISCREPANCIES"
    elif val_summary["pending_review_docs"] > 0:
        validation_status = "UNVERIFIED_DOCS"
    else:
        validation_status = "READY"

    financial_validation = FinancialValidationEngine.validate_case(
        client_profile=client_profile,
        assessment_year=assessment_year,
        bundle=bundle,
        reconciled_rows=reconciled_rows,
    )

    emp_name_low = str((part_a.get("employer_name") if isinstance(part_a, dict) else None) or (client_profile or {}).get("employer_or_trade_name") or "").lower()
    inferred_emp_cat = "OTH"
    if any(k in emp_name_low for k in ("central govt", "central government", "ministry of", "indian railways")):
        inferred_emp_cat = "CGOV"
    elif any(k in emp_name_low for k in ("state public works", "state govt", "state government", "pwd")):
        inferred_emp_cat = "SGOV"
    elif any(k in emp_name_low for k in ("public sector", "psu", "ntpc", "ongc")):
        inferred_emp_cat = "PSU"

    scrips_112a_derived = list(cg_doc.get("schedule_112a_rows") or [])
    house_props_derived = list(prop_doc.get("properties") or [])
    if not house_props_derived and (hp_gross_rent > 0 or loan_int_24b > 0 or (hp_muni_paid or 0.0) > 0):
        house_props_derived = [{
            "property_no": 1,
            "property_type": "L" if hp_gross_rent > 0 else "S",
            "gross_rent": hp_gross_rent,
            "municipal_tax_paid": float(hp_muni_paid or 0.0),
            "interest_24b": loan_int_24b,
        }]

    income_model = IncomeHeadDetails(
        income_salaries=income_salaries,
        employer_category=inferred_emp_cat,
        income_house_property=hp_income,
        house_properties=house_props_derived,
        income_pgbp=income_pgbp,
        is_presumptive_44ada=is_44ada_active,
        gross_professional_receipts=prof_receipts,
        stcg_111a=stcg_111a,
        stcg_slab=stcg_slab,
        ltcg_112a=ltcg_112a,
        ltcg_112=ltcg_112,
        total_capital_gains=stcg_111a + stcg_slab + ltcg_112a + ltcg_112,
        capital_gains_scrips_112a=scrips_112a_derived,
        savings_interest=savings_interest,
        fd_interest=fd_interest,
        dividend_income=dividend_income,
        total_other_sources=total_other_sources,
        gross_total_income=gross_total_income,
    )
    deductions_model = DeductionsDetail(
        standard_deduction=std_ded,
        professional_tax=prof_tax,
        sec_80c=sec_80c,
        sec_80ccd_1b_nps=sec_80ccd,
        sec_80ccd_2_employer_nps=sec_80ccd_2,
        employer_category=inferred_emp_cat,
        sec_80d_health=sec_80d,
        sec_80tta_ttb_interest=sec_80tta,
    )

    return {
        "bundle": bundle,
        "income": income_model,
        "deductions": deductions_model,
        "prepaid_tax": prepaid_tds,
        "advance_tax": advance_tax,
        "validation_status": validation_status,
        "validation_gate": {
            **val_summary,
            "unresolved_discrepancies_count": len(unresolved_rows),
            "unresolved_row_ids": unresolved_rows,
            "is_ready_for_sign_off": validation_status == "READY",
        },
        "financial_validation": financial_validation,
        "business_financials": {
            "gross_revenue": effective_rev or (prof_receipts if prof_receipts > 0 else (sales_inv_total if sales_inv_total > 0 else 0.0)),
            "gross_professional_receipts": prof_receipts,
            "base_revenue": base_rev or sales_inv_total,
            "revenue_adjustment": revenue_adj,
            "total_expenses": base_exp if base_exp > 0 else prof_expense_bills_total,
            "has_actual_books": bool(pnl_entry is not None or base_exp > 0 or bs_entry is not None or has_actual_prof_expenses),
            "book_profit": effective_book_profit if (pnl_entry is not None or base_exp > 0) else (income_pgbp if has_actual_prof_expenses else None),
            "expense_breakdown": expense_breakdown,
            "gst_taxable_supplies": _to_float(gst_entry["normalized"].get("gst_taxable_supplies")) if gst_entry else (_to_float(gst_doc.get("taxable_turnover")) or None),
            "unposted_invoice_total": unposted_amt or None,
            "illustrative_44ada_profit": round(prof_receipts * 0.50, 2) if prof_receipts > 0 else None,
            "is_44ada_elected_and_confirmed": is_44ada_active,
        },
        "agricultural_financials": (
            {
                "has_land_cultivation_evidence": bool(land_entries),
                "land_holding_hectares": (land_entries[-1]["normalized"].get("holding_hectares") if land_entries else None),
                "gross_agricultural_receipts": agri_gross,
                "market_charges": agri_mkt,
                "cultivation_expenses": agri_cult,
                "net_agricultural_income": net_agri_income,
                "non_agricultural_income": round(gross_total_income, 2),
                "crop_loan_excluded": loan_excluded if loan_excluded > 0 else None,
                "sec_10_1_exemption_status": (
                    "EXEMPT_US_10_1_SUBJECT_TO_CA_LAND_VERIFICATION"
                    if (land_entries and agri_gross > 0)
                    else "UNVERIFIED_PENDING_LAND_CULTIVATION_EVIDENCE"
                ),
                "partial_integration_applicable": bool(net_agri_income > 5000.0 and gross_total_income > 400000.0),
                "mandatory_filing_triggered": bool(gross_total_income > 400000.0 or prepaid_tds > 0),
                "filing_obligation_note": (
                    "Non-agricultural income does not exceed basic exemption ceiling; rate aggregation (partial integration) does not trigger tax. Verify Section 139(1) seventh proviso criteria before concluding no return is required (ITR-2 if filed because net agricultural income > Rs 5,000)."
                    if gross_total_income <= 400000.0
                    else "Non-agricultural income exceeds basic exemption limit with net agricultural income > Rs 5,000; apply partial integration under ITR-2."
                ),
            }
            if (agri_gross > 0 or land_entries or farm_decl_entry)
            else {}
        ),
        "balance_sheet_financials": {
            "fixed_assets": bs_nf.get("fixed_assets"),
            "receivables": bs_receivables,
            "bank_balance": bs_nf.get("bank_balance"),
            "total_assets": bs_assets,
            "share_capital": bs_nf.get("share_capital"),
            "borrowings": bs_nf.get("borrowings"),
            "payables": bs_nf.get("payables"),
            "current_year_pbt": bs_current_pbt,
            "total_liabilities_and_equity": bs_liab_eq,
            "balance_sheet_difference": (round(bs_assets - bs_liab_eq, 2) if (bs_assets is not None and bs_liab_eq is not None) else None),
        } if bs_entry else {},
        "house_property_details": {
            "gross_rent": hp_gross_rent if hp_gross_rent > 0 else None,
            "municipal_tax_paid": hp_muni_paid,
            "net_annual_value_before_std_ded": hp_nav_before_std,
            "standard_deduction_30pct": round(hp_nav_before_std * 0.30, 2) if hp_nav_before_std is not None else None,
            "net_hp_income": hp_income if hp_gross_rent > 0 else None,
            "properties": house_props_derived,
        },
        "classified_non_revenue_items": {
            "loan_receipt_excluded_from_income": loan_excluded if loan_excluded > 0 else None,
            "family_transfer_separate": family_transfer_separate if family_transfer_separate > 0 else None,
            "fd_principal_transfer_non_income": fd_principal_excluded if fd_principal_excluded > 0 else None,
        },
        "income_summary": income_model.model_dump(),
        "deductions_summary": deductions_model.model_dump(),
    }
