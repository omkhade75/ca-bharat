"""
Personalized Case Document Checklist & Completeness Calculator
Computes genuine case-level document completeness against personalized taxpayer requirements,
uploaded document categories, processing failures, and CA review / replacement states.

Distinguishes 4 explicit completeness states:
- NONE_RECEIVED
- PARTIALLY_RECEIVED
- REPLACEMENT_OR_REVIEW_REQUIRED
- ALL_REQUIRED_RECEIVED
"""

from typing import Any, Dict, List, Optional, Tuple


_CATEGORY_ALIASES = {
    "FORM_16": {"FORM_16", "FORM 16", "FORM_16_PART_A", "FORM_16_PART_B"},
    "FORM_26AS": {"FORM_26AS", "FORM 26AS", "CORRECTED_FORM_26AS"},
    "AIS": {"AIS", "TIS", "AIS_TIS", "AIS / TIS"},
    "BANK_STATEMENT": {"BANK_STATEMENT", "BANK STATEMENT", "BANK_STATEMENTS"},
    "BUSINESS_RECORD": {"BUSINESS_RECORD", "BUSINESS RECORD", "PROFIT_LOSS", "BALANCE_SHEET"},
    "GST_RETURN": {"GST_RETURN", "GST RETURN", "GSTR_3B", "GSTR_1"},
    "PROPERTY_DOCUMENT": {"PROPERTY_DOCUMENT", "PROPERTY DOCUMENT", "RENT_STATEMENT", "MUNICIPAL_TAX"},
    "CAPITAL_GAINS_STATEMENT": {"CAPITAL_GAINS_STATEMENT", "CAPITAL GAINS"},
    "INVESTMENT_PROOF": {"INVESTMENT_PROOF", "CHAPTER_VIA"},
    "OTHER_PROOF": {"OTHER_PROOF"},
}


def normalize_checklist_category(raw: Optional[str]) -> str:
    up = str(raw or "").strip().upper()
    for canon_cat, aliases in _CATEGORY_ALIASES.items():
        if up in aliases:
            return canon_cat
    return up or "OTHER_PROOF"


def get_personalized_required_documents(
    client: Any,
    discovery: Optional[Dict[str, Any]] = None,
) -> List[Tuple[str, str]]:
    """
    Returns list of (required_category_code, human_title) tailored to the taxpayer profile
    and Tax Discovery intake without requiring every unrelated document across all personas.
    """
    disc = discovery or {}
    legal_type = str(getattr(client, "legal_type", None) or disc.get("legalType") or "INDIVIDUAL").upper()
    occ = str(getattr(client, "occupation_profile", None) or disc.get("occupationProfile") or "SALARIED").upper()
    cat_txt = str(getattr(client, "category", None) or "").lower()
    inc_srcs = {str(x).strip().lower() for x in (disc.get("income_sources") or disc.get("incomeSources") or [])}
    is_synthetic = bool(getattr(client, "is_synthetic_demo", False)) or bool(disc.get("synthetic"))

    is_shopkeeper = occ == "SHOPKEEPER_RETAIL" or "shopkeeper" in cat_txt or "kirana" in cat_txt
    is_student = occ == "STUDENT" or "student" in cat_txt
    is_freelancer = occ == "FREELANCER_PROFESSIONAL" or "freelanc" in cat_txt or "profession" in inc_srcs

    if legal_type == "COMPANY":
        specs: List[Tuple[str, str]] = [
            ("BUSINESS_RECORD", "Profit & Loss, Balance Sheet & Ledger"),
            ("GST_RETURN", "GST Outward Supplies / GSTR Summary"),
        ]
        if str((disc.get("houseProperty") or {}).get("hasIncome", "")).upper() == "YES" or "house_property" in inc_srcs:
            specs.append(("PROPERTY_DOCUMENT", "Property / Rental Records"))
        return specs

    if legal_type in ("PARTNERSHIP_FIRM", "LLP", "TRUST"):
        return [
            ("BUSINESS_RECORD", "Audited Financials / Deed & Ledgers"),
            ("BANK_STATEMENT", "Entity Bank Statement"),
        ]

    specs = []
    has_salary = (
        not is_shopkeeper
        and not is_student
        and (
            str((disc.get("salary") or {}).get("hasIncome", "")).upper() == "YES"
            or "salary" in inc_srcs
            or occ in ("SALARIED", "PENSIONER", "MULTI_INCOME_UNSURE")
        )
    )
    has_business = (
        is_shopkeeper
        or is_freelancer
        or occ == "BUSINESS_OWNER"
        or str((disc.get("businessProfession") or {}).get("hasIncome", "")).upper() == "YES"
        or bool(inc_srcs & {"business", "profession"})
    )
    has_hp = (
        str((disc.get("houseProperty") or {}).get("hasIncome", "")).upper() == "YES"
        or "house_property" in inc_srcs
        or bool((disc.get("houseProperty") or {}).get("hasHouseProperty"))
    )
    has_cg = (
        str((disc.get("capitalGains") or {}).get("hasIncome", "")).upper() == "YES"
        or "capital_gains" in inc_srcs
        or occ == "TRADER_INVESTOR"
    )
    has_gst = (
        str((disc.get("businessProfession") or {}).get("hasGstin", "")).upper() == "YES"
        or "gst" in inc_srcs
    )

    if is_student and is_synthetic:
        specs.append(("BUSINESS_RECORD", "Freelance Consulting Invoice Register"))
        specs.append(("BANK_STATEMENT", "Annual Bank Credits & Interest Summary"))
        return specs

    if has_salary:
        specs.append(("FORM_16", "Employer Form 16 (Part A & B)"))
        specs.append(("FORM_26AS", "TRACES Form 26AS"))
        specs.append(("AIS", "Annual Information Statement (AIS / TIS)"))
    elif is_shopkeeper and is_synthetic:
        specs.append(("BUSINESS_RECORD", "P&L Statement, Sales Register & Expense Ledger"))
        specs.append(("BANK_STATEMENT", "Bank Credits & Interest Statement"))
        specs.append(("AIS", "Annual Information Statement (AIS / TIS)"))
    elif has_business:
        specs.append(("BUSINESS_RECORD", "Sales / Gross Receipts & Books Summary"))
        specs.append(("BANK_STATEMENT", "Business / Professional Bank Statement"))
        specs.append(("AIS", "Annual Information Statement (AIS / TIS)"))
        if is_freelancer:
            specs.append(("FORM_26AS", "TRACES Form 26AS"))
    else:
        specs.append(("FORM_26AS", "TRACES Form 26AS"))
        specs.append(("AIS", "Annual Information Statement (AIS / TIS)"))

    if has_hp:
        specs.append(("PROPERTY_DOCUMENT", "Rent Statement / Municipal Tax / Loan Proof"))
    if has_cg:
        specs.append(("CAPITAL_GAINS_STATEMENT", "Broker Tax P&L / Capital Gains Statement"))
    if has_gst and ("GST_RETURN", "GST Returns (GSTR-3B / GSTR-1)") not in specs:
        specs.append(("GST_RETURN", "GST Returns (GSTR-3B / GSTR-1)"))

    # Deduplicate by category while keeping insertion order
    seen = set()
    deduped: List[Tuple[str, str]] = []
    for cat, title in specs:
        if cat not in seen:
            seen.add(cat)
            deduped.append((cat, title))
    return deduped


def compute_case_document_completeness(
    client: Any,
    docs: List[Any],
    discovery: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Evaluates personalized required categories against non-archived uploaded documents.
    """
    required_specs = get_personalized_required_documents(client, discovery)
    active_docs = [d for d in (docs or []) if getattr(d, "archived_at", None) is None]

    replacement_or_failed_docs = []
    pending_review_docs = []
    usable_categories = set()

    for d in active_docs:
        rev_status = str(getattr(d, "ca_review_status", None) or "PENDING_REVIEW").upper()
        proc_status = str(
            getattr(d, "processing_status", None) or getattr(d, "status", None) or "UPLOADED"
        ).upper()
        cat_norm = normalize_checklist_category(getattr(d, "category", None))

        if rev_status in ("REJECTED", "NEEDS_REUPLOAD") or proc_status in (
            "FAILED",
            "UNSUPPORTED_FORMAT",
            "OCR_REVIEW",
        ):
            replacement_or_failed_docs.append(d)
        else:
            usable_categories.add(cat_norm)
            if rev_status == "PENDING_REVIEW":
                pending_review_docs.append(d)

    missing_items = [
        {"category": cat, "title": title}
        for cat, title in required_specs
        if cat not in usable_categories
    ]
    received_req_count = len(required_specs) - len(missing_items)

    if len(active_docs) == 0:
        status = "NONE_RECEIVED"
    elif len(replacement_or_failed_docs) > 0:
        status = "REPLACEMENT_OR_REVIEW_REQUIRED"
    elif len(missing_items) > 0:
        status = "PARTIALLY_RECEIVED"
    else:
        status = "ALL_REQUIRED_RECEIVED"

    return {
        "document_completeness_status": status,
        "required_docs_total": len(required_specs),
        "required_docs_received": received_req_count,
        "missing_required_docs_count": len(missing_items),
        "missing_required_categories": missing_items,
        "docs_requiring_replacement_count": len(replacement_or_failed_docs),
        "docs_pending_ca_review_count": len(pending_review_docs),
        "has_missing_docs": status != "ALL_REQUIRED_RECEIVED",
    }
