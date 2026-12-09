"""
Canonical Structured Tax Data Model Service
Maintains ONE authoritative, versioned, auditable snapshot per (firm_id, client_id, case_id, tax_year).
Preserves immutable original extracted values, page citations, client confirmations, CA corrections,
dependent schedule recalculation, and cryptographic SHA-256 snapshot hashing.
"""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db.models import (
    DBFirm,
    DBClientProfile,
    DBTaxCase,
    DBTaxComputation,
    DBCanonicalTaxCase,
    DBCanonicalFieldEntry,
    DBCanonicalFieldAudit,
    DBClientClarification,
)
from ..db.repository import TaxpayerRepository
from ..engine.itr_selector import ITRSelectionEngine
from ..engine.tax_calculator import TaxCalculator
from ..models.canonical_models import (
    CanonicalAuditEventView,
    CanonicalFieldResponse,
    ClientClarificationCAView,
    ClientClarificationPortalView,
    ITRWorkbenchResponse,
    WorkbenchScheduleView,
)
from ..models.tax_models import DeductionsDetail, IncomeHeadDetails, TaxRegimeEnum
from ..registry.itr_schedule_registry import ITRScheduleRegistry, normalize_itr_form_code
from ..registry.official_schema_registry import OfficialSchemaRegistry
from ..registry.statutory_versions import get_statutory_version, normalize_assessment_year
from ..services.document_validation import (
    _to_float,
    canonical_doc_category,
    derive_validated_tax_inputs_from_db,
)
from ..services.tenant_resolver import ensure_tax_case_for_client


def _json_dumps(val: Any) -> str:
    return json.dumps(val, separators=(",", ":"), sort_keys=True, default=str)


def _json_loads(raw: Optional[str], default: Any = None) -> Any:
    if raw is None or raw == "":
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _is_present(val: Any, value_type: str = "text") -> bool:
    if val is None:
        return False
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, bool):
        return True
    if value_type == "currency":
        return val is not None
    return True


def _pick_citation(
    source_docs: List[Dict[str, Any]],
    citations: List[Dict[str, Any]],
    preferred_categories: Tuple[str, ...],
    field_hints: Tuple[str, ...],
) -> Tuple[Optional[str], Optional[str], Optional[int], Optional[Dict[str, Any]]]:
    doc_match = next(
        (d for d in source_docs if d.get("category") in preferred_categories and d.get("has_extracted_data")),
        None,
    ) or next((d for d in source_docs if d.get("category") in preferred_categories), None)

    doc_id = doc_match.get("id") if doc_match else None
    doc_name = doc_match.get("filename") if doc_match else None
    cit_match = None
    for c in citations:
        fn = str(c.get("field_name", "")).lower()
        dn = str(c.get("document_name", ""))
        if doc_name and dn and dn != doc_name:
            continue
        if any(h in fn for h in field_hints):
            cit_match = c
            break
    if not cit_match and doc_name:
        cit_match = next((c for c in citations if c.get("document_name") == doc_name), None)

    page = cit_match.get("page_number", 1) if cit_match else (1 if doc_match else None)
    return doc_id, doc_name, page, cit_match


class CanonicalTaxCaseService:
    """Single source of truth coordinating DBCanonicalTaxCase, field provenances, and recalculation."""

    CLIENT_EDITABLE_FIELDS = {
        "personal_info.email",
        "personal_info.mobile",
        "personal_info.dob_or_doi",
        "personal_info.father_name",
        "personal_info.address_line",
        "personal_info.city",
        "personal_info.state_code",
        "personal_info.pin_code",
        "bank_details.bank_name",
        "bank_details.ifsc_code",
        "bank_details.account_number",
        "bank_details.account_type",
        "disclosures.is_director",
        "disclosures.holds_unlisted_equity",
        "disclosures.has_foreign_assets",
        "business_profession.gross_turnover",
        "business_profession.digital_receipts",
        "business_profession.cash_receipts",
        "other_sources.savings_interest",
        "other_sources.fd_interest",
        "other_sources.dividend_income",
        "house_property.gross_rent_received",
        "house_property.home_loan_interest_24b",
        "deductions.sec_80c",
        "deductions.sec_80d_health",
        "deductions.sec_80ccd_1b_nps",
    }

    @classmethod
    def resolve_tax_case(
        cls,
        db: Session,
        firm_id: str,
        client_id: Optional[str] = None,
        case_id: Optional[str] = None,
    ) -> Optional[DBTaxCase]:
        if case_id:
            tc = (
                db.query(DBTaxCase)
                .filter(DBTaxCase.id == case_id, DBTaxCase.firm_id == firm_id)
                .first()
            )
            if tc:
                return tc
        if client_id:
            tc = (
                db.query(DBTaxCase)
                .filter(DBTaxCase.client_id == client_id, DBTaxCase.firm_id == firm_id)
                .order_by(DBTaxCase.created_at.desc())
                .first()
            )
            if tc:
                return tc
            cli = (
                db.query(DBClientProfile)
                .filter(DBClientProfile.id == client_id, DBClientProfile.firm_id == firm_id)
                .first()
            )
            if cli:
                return ensure_tax_case_for_client(
                    db=db,
                    client_id=cli.id,
                    client_pan=cli.pan,
                    firm_id=firm_id,
                    selected_itr_form=cli.recommended_itr or "ITR-1 (Sahaj)",
                )
        return None

    @classmethod
    def ensure_and_sync_canonical_case(
        cls,
        db: Session,
        firm_id: str,
        client_id: str,
        case_id: Optional[str] = None,
        actor_id: str = "system-sync",
        actor_name: str = "Canonical Sync Engine",
        actor_role: str = "SYSTEM",
        force_refresh_sources: bool = True,
    ) -> DBCanonicalTaxCase:
        tax_case = cls.resolve_tax_case(db, firm_id=firm_id, client_id=client_id, case_id=case_id)
        if not tax_case:
            raise ValueError(f"Tax case not found for client '{client_id}' inside firm '{firm_id}'.")

        canon = (
            db.query(DBCanonicalTaxCase)
            .filter(DBCanonicalTaxCase.case_id == tax_case.id, DBCanonicalTaxCase.firm_id == firm_id)
            .first()
        )
        norm_ay = normalize_assessment_year(tax_case.assessment_year)
        law = get_statutory_version(norm_ay)

        is_new_or_empty = canon is None
        if not canon:
            new_canon = DBCanonicalTaxCase(
                id=f"canon-{tax_case.id}",
                firm_id=firm_id,
                client_id=tax_case.client_id,
                case_id=tax_case.id,
                client_pan=tax_case.client_pan,
                tax_year=norm_ay,
                period_type=tax_case.period_type or "ASSESSMENT_YEAR",
                statutory_version_id=law.statutory_version_id,
                selected_itr_form=tax_case.selected_itr_form or "ITR-1 (Sahaj)",
                recommended_regime="NEW_REGIME_115BAC",
                snapshot_version=1,
                updated_by=actor_name,
            )
            try:
                with db.begin_nested():
                    db.add(new_canon)
                    db.flush()
                canon = new_canon
            except IntegrityError:
                db.expire_all()
                canon = (
                    db.query(DBCanonicalTaxCase)
                    .filter(DBCanonicalTaxCase.case_id == tax_case.id, DBCanonicalTaxCase.firm_id == firm_id)
                    .first()
                )
                if not canon:
                    raise
                is_new_or_empty = (
                    db.query(DBCanonicalFieldEntry)
                    .filter(DBCanonicalFieldEntry.canonical_case_id == canon.id)
                    .count()
                    == 0
                )
        elif (
            db.query(DBCanonicalFieldEntry)
            .filter(DBCanonicalFieldEntry.canonical_case_id == canon.id)
            .count()
            == 0
        ):
            is_new_or_empty = True

        # Preserve immutable canonical snapshots once externally submitted or verified
        if not is_new_or_empty and (canon.filing_status or "") in (
            "EXTERNALLY_SUBMITTED",
            "AWAITING_VERIFICATION",
            "VERIFIED",
            "VERIFIED_ON_TIME",
            "VERIFIED_LATE",
            "VERIFICATION_OVERDUE",
            "CONDONATION_PENDING",
            "DEFECTIVE_RETURN",
            "INVALID_UNVERIFIED",
        ):
            return canon

        if not force_refresh_sources and not is_new_or_empty:
            return canon

        client = (
            db.query(DBClientProfile)
            .filter(DBClientProfile.id == tax_case.client_id, DBClientProfile.firm_id == firm_id)
            .first()
        )
        firm = db.query(DBFirm).filter(DBFirm.id == firm_id).first()
        repo = TaxpayerRepository(db)
        recon_rows = repo.get_reconciliation_items_by_client_id(
            tax_case.client_id, case_id=tax_case.id, firm_id=firm_id
        )
        occ = client.occupation_profile if client else None
        client_dict = (
            {
                "id": client.id,
                "name": client.name,
                "pan": client.pan,
                "legal_type": client.legal_type,
                "occupation_profile": client.occupation_profile,
                "dob_or_doi": client.dob_or_doi,
                "is_synthetic_demo": getattr(client, "is_synthetic_demo", False),
                "intake_discovery": _json_loads(client.discovery_json, {}) or {},
            }
            if client
            else {}
        )
        derived = derive_validated_tax_inputs_from_db(
            db=db,
            client_id=tax_case.client_id,
            client_pan=tax_case.client_pan,
            case_id=tax_case.id,
            assessment_year=norm_ay,
            occupation_profile=occ,
            reconciled_rows=recon_rows,
            client_profile=client_dict,
        )
        bundle = derived["bundle"]
        f16 = bundle.get("f16_data") or {}
        part_a = f16.get("part_a") or {}
        part_b = f16.get("part_b") or {}
        f26as = bundle.get("f26as_data") or {}
        ais = bundle.get("ais_data") or {}
        biz_doc = bundle.get("business_data") or {}
        gst_doc = bundle.get("gst_data") or {}
        bank_doc = bundle.get("bank_data") or {}
        prop_doc = bundle.get("property_data") or {}
        cg_doc = bundle.get("cg_data") or {}
        src_docs = bundle.get("source_documents") or []
        cits = bundle.get("citations") or []
        doc_corrs = {c["field_key"]: c for c in (bundle.get("applied_corrections") or []) if c.get("field_key")}
        disc = _json_loads(client.discovery_json if client else None, {}) or {}
        special_disc = disc.get("specialDisclosures") or {}
        comp_obj = (
            repo.get_tax_computation_by_client_id(tax_case.client_id, firm_id=firm_id, case_id=tax_case.id)
            or repo.get_tax_computation_by_client_id(tax_case.client_id, firm_id=firm_id)
            or repo.get_tax_computation_by_pan(tax_case.client_pan, firm_id=firm_id)
        )

        # Index reconciliation row status
        recon_by_key: Dict[str, Any] = {r.row_key or r.id: r for r in recon_rows}
        has_docs = len(src_docs) > 0
        inc: IncomeHeadDetails = derived["income"]
        ded: DeductionsDetail = derived["deductions"]

        raw_gross_b = _to_float(part_b.get("gross_salary"))
        sal_17_1 = _to_float(part_b.get("salary_us_17_1") or raw_gross_b or inc.income_salaries)
        perq_17_2 = _to_float(part_b.get("perquisites_us_17_2"))
        if raw_gross_b > (sal_17_1 + perq_17_2):
            # When Form 16 Part B reports Basic + Allowances totaling gross_salary, preserve full Sec 17(1) gross salary
            sal_17_1 = max(sal_17_1, raw_gross_b - perq_17_2)
        ex_10 = _to_float(part_b.get("total_exempt_allowances"))
        std_ded_val = _to_float(part_b.get("standard_deduction_us_16ia"), ded.standard_deduction)
        prof_tax_val = _to_float(part_b.get("professional_tax_us_16iii"), ded.professional_tax)

        bp_info = disc.get("businessProfession") or {}
        biz_fin = derived.get("business_financials") or {}
        bs_fin = derived.get("balance_sheet_financials") or {}
        hp_det = derived.get("house_property_details") or {}
        non_rev = derived.get("classified_non_revenue_items") or {}
        fin_val_report = derived.get("financial_validation") or {}

        legal_t_upper = str((client.legal_type if client else "") or "INDIVIDUAL").upper()
        occ_u = str(occ or "").upper()
        income_srcs_upper = {str(x).upper() for x in (disc.get("incomeSources") or [])}
        has_biz_profile = bool(
            biz_fin.get("gross_revenue")
            or biz_doc.get("gross_turnover")
            or gst_doc.get("taxable_turnover")
            or inc.income_pgbp > 0
            or occ_u in ("SHOPKEEPER_RETAIL", "BUSINESS_OWNER", "FREELANCER_PROFESSIONAL", "PROFESSIONAL", "COMPANY")
            or legal_t_upper in ("COMPANY", "PARTNERSHIP", "LLP")
            or "BUSINESS" in income_srcs_upper
            or "FREELANCE" in income_srcs_upper
        )

        gross_turnover = _to_float(
            biz_fin.get("gross_revenue")
            or biz_doc.get("gross_turnover")
            or gst_doc.get("taxable_turnover")
            or (bank_doc.get("total_credits") if has_biz_profile else 0.0)
            or inc.gross_professional_receipts
            or bp_info.get("grossTurnoverOrReceipts")
        )
        digital_receipts = _to_float(biz_doc.get("digital_upi_receipts") or (bank_doc.get("upi_digital_credits") if has_biz_profile else 0.0))
        cash_receipts = _to_float(biz_doc.get("cash_receipts") or (max(0.0, gross_turnover - digital_receipts) if (biz_doc and biz_doc.get("digital_upi_receipts")) else 0.0))

        accounting_basis = "PRESUMPTIVE_44AD" if has_biz_profile else "NOT_APPLICABLE"
        if client and client.legal_type == "COMPANY":
            accounting_basis = "CORPORATE_MERCANTILE"
        elif biz_fin.get("has_actual_books") or "actual" in str(disc.get("accounting_basis") or "").lower():
            accounting_basis = "ACTUAL_BOOKS"
        elif biz_fin.get("is_44ada_elected_and_confirmed"):
            accounting_basis = "PRESUMPTIVE_44ADA"
        elif occ in ("STUDENT", "FREELANCER_PROFESSIONAL", "PROFESSIONAL"):
            accounting_basis = "PROFESSIONAL_RECEIPTS_PENDING_CA"

        rent_rec = float(hp_det.get("gross_rent")) if hp_det.get("gross_rent") is not None else _to_float(prop_doc.get("annual_rent_received"))
        muni_tax_raw = hp_det.get("municipal_tax_paid")
        loan_int = _to_float(prop_doc.get("housing_loan_interest_24b"))

        tds_sal = sum(_to_float(i.get("total_tax_deposited")) for i in (f26as.get("tds_salary_part_a") or []))
        if "row-tds-192" in recon_by_key:
            tds_sal = _to_float(recon_by_key["row-tds-192"].resolved_value)
        elif tds_sal == 0.0:
            tds_sal = _to_float(part_a.get("total_tax_deposited"))
        tds_non_sal = max(0.0, derived["prepaid_tax"] - tds_sal)
        tcs_val = sum(_to_float(i.get("tax_collected")) for i in (f26as.get("tcs_part_vi") or []))

        tds_entries: List[Dict[str, Any]] = []
        seen_tds_keys: set = set()
        for s_row in (f26as.get("tds_salary_part_a") or []):
            tan = str(s_row.get("deductor_tan") or "").upper().strip()
            if tan and tan != "UNKNOWN_TAN":
                key = ("SALARY", tan)
                if key not in seen_tds_keys:
                    seen_tds_keys.add(key)
                    tds_entries.append({
                        "tds_type": "SALARY",
                        "section": "192",
                        "tan": tan,
                        "employer_name": str(s_row.get("deductor_name") or part_a.get("employer_name") or "Employer")[:125],
                        "gross_salary": _to_float(s_row.get("total_amount_credited") or sal_17_1),
                        "tds_deducted": tds_sal if tds_sal > 0 else _to_float(s_row.get("total_tax_deposited")),
                    })
        if not any(e["tds_type"] == "SALARY" for e in tds_entries) and part_a.get("employer_tan") and str(part_a.get("employer_tan")).upper() != "UNKNOWN_TAN" and tds_sal > 0:
            tds_entries.append({
                "tds_type": "SALARY",
                "section": "192",
                "tan": str(part_a.get("employer_tan")).upper().strip(),
                "employer_name": str(part_a.get("employer_name") or "Employer")[:125],
                "gross_salary": sal_17_1,
                "tds_deducted": tds_sal,
            })
        for ns_row in (f26as.get("tds_non_salary_part_b") or []):
            tan = str(ns_row.get("deductor_tan") or "").upper().strip()
            sec = str(ns_row.get("section") or "194A").upper().strip()
            if tan and tan != "UNKNOWN_TAN":
                key = ("NON_SALARY", tan, sec)
                if key not in seen_tds_keys:
                    seen_tds_keys.add(key)
                    dep_v = _to_float(ns_row.get("total_tax_deposited") or ns_row.get("tax_deposited"))
                    tds_entries.append({
                        "tds_type": "NON_SALARY",
                        "section": sec,
                        "tan": tan,
                        "employer_name": str(ns_row.get("deductor_name") or "Deductor")[:125],
                        "amount_paid": _to_float(ns_row.get("total_amount_credited") or ns_row.get("amount_paid_credited")),
                        "tds_deducted": dep_v,
                        "tds_claimed": dep_v,
                    })
        for cert16a in (bundle.get("f16a_data") or []):
            tan = str(cert16a.get("deductor_tan") or "").upper().strip()
            sec = str(cert16a.get("section") or "194A").upper().strip()
            if tan and tan != "UNKNOWN_TAN":
                key = ("NON_SALARY", tan, sec)
                if key not in seen_tds_keys:
                    seen_tds_keys.add(key)
                    dep_v = _to_float(cert16a.get("tax_deposited") or cert16a.get("tax_deducted"))
                    tds_entries.append({
                        "tds_type": "NON_SALARY",
                        "section": sec,
                        "tan": tan,
                        "employer_name": str(cert16a.get("deductor_name") or "Deductor")[:125],
                        "amount_paid": _to_float(cert16a.get("amount_paid_credited")),
                        "tds_deducted": dep_v,
                        "tds_claimed": dep_v,
                        "certificate_no": cert16a.get("certificate_no"),
                    })

        f16_cit = _pick_citation(src_docs, cits, ("FORM_16",), ("salary", "17(1)", "gross", "tds"))
        f26as_cit = _pick_citation(src_docs, cits, ("FORM_26AS",), ("tds", "tax_credit", "26as"))
        ais_cit = _pick_citation(src_docs, cits, ("AIS_TIS", "BANK_STATEMENT"), ("interest", "dividend", "savings"))
        biz_cit = _pick_citation(src_docs, cits, ("BUSINESS_RECORD", "GST_RETURN", "BANK_STATEMENT"), ("turnover", "upi", "profit"))
        cg_cit = _pick_citation(src_docs, cits, ("CAPITAL_GAINS_STATEMENT", "AIS_TIS"), ("stcg", "ltcg", "capital"))
        hp_cit = _pick_citation(src_docs, cits, ("PROPERTY_DOCUMENT",), ("rent", "loan", "interest"))
        inv_cit = _pick_citation(src_docs, cits, ("INVESTMENT_PROOF", "FORM_16"), ("80c", "80d", "80ccd", "deduction"))

        tds_mismatch = (
            "row-tds-192" in recon_by_key and not bool(recon_by_key["row-tds-192"].is_accepted)
        )
        sav_mismatch = (
            "row-ais-savings-interest" in recon_by_key and not bool(recon_by_key["row-ais-savings-interest"].is_accepted)
        )

        # Check doc-level CA correction existence
        sal_doc_corrected = any("salary" in k for k in doc_corrs)
        tds_doc_corrected = any("tds" in k or "tax" in k for k in doc_corrs)

        # Determine taxpayer-specific applicability for Salary and House Property heads
        income_srcs_upper = {str(x).upper() for x in (disc.get("incomeSources") or [])}
        legal_t_upper = str((client.legal_type if client else "") or "INDIVIDUAL").upper()
        occ_u = str(occ or "").upper()
        has_salary_profile = bool(
            f16
            or sal_17_1 > 0
            or perq_17_2 > 0
            or ex_10 > 0
            or occ_u in ("SALARIED", "MIXED", "INDIVIDUAL_MULTI_INCOME")
            or "SALARY" in income_srcs_upper
        )
        has_hp_profile = bool(
            prop_doc
            or rent_rec > 0
            or loan_int > 0
            or "HOUSE_PROPERTY" in income_srcs_upper
            or bool((disc.get("houseProperty") or {}).get("hasHouseProperty"))
        )

        # Descriptor list: (section, path, label, value_type, value, cit_tuple, default_status)
        descriptors = [
            ("personal_info", "personal_info.pan", "Permanent Account Number (PAN)", "text", tax_case.client_pan, (None, "Client Master", None, None), "AUTO_POPULATED"),
            ("personal_info", "personal_info.name", "Taxpayer Legal Name", "text", client.name if client else tax_case.client_pan, (None, "Client Master", None, None), "AUTO_POPULATED"),
            ("personal_info", "personal_info.dob_or_doi", "Date of Birth / Incorporation", "text", client.dob_or_doi if client else None, (None, "Client Profile", None, None), "AUTO_POPULATED" if (client and client.dob_or_doi) else "MISSING"),
            ("personal_info", "personal_info.father_name", "Father's Name (Verification Declaration)", "text", ((client.father_name or client.karta_name) if client else None), (None, "Client Profile", None, None), "AUTO_POPULATED" if (client and (client.father_name or client.karta_name)) else "MISSING"),
            ("personal_info", "personal_info.address_line", "Street / Flat / Locality Address", "text", ((client.address_line or client.registered_office_address) if client else None), (None, "Client Profile", None, None), "AUTO_POPULATED" if (client and (client.address_line or client.registered_office_address)) else "MISSING"),
            ("personal_info", "personal_info.city", "City / Town / District", "text", (client.city if client else None), (None, "Client Profile", None, None), "AUTO_POPULATED" if (client and client.city) else "MISSING"),
            ("personal_info", "personal_info.state_code", "State Code (CBDT 01-37)", "text", (client.state_code if (client and client.state_code) else "27"), (None, "Client Profile", None, None), "AUTO_POPULATED"),
            ("personal_info", "personal_info.pin_code", "PIN Code (6 digits)", "text", (client.pin_code if client else None), (None, "Client Profile", None, None), "AUTO_POPULATED" if (client and client.pin_code) else "MISSING"),
            ("personal_info", "personal_info.email", "Registered Email", "text", client.email if client else None, (None, "Client Profile", None, None), "AUTO_POPULATED" if (client and client.email) else "MISSING"),
            ("personal_info", "personal_info.mobile", "Mobile Number", "text", client.mobile if client else None, (None, "Client Profile", None, None), "AUTO_POPULATED" if (client and client.mobile) else "MISSING"),
            ("residential_status", "residential_status.status", "Residential Status", "enum", client.residential_status if client else "RESIDENT", (None, "Client Profile", None, None), "AUTO_POPULATED"),
            ("residential_status", "residential_status.filing_section", "Filing Section", "text", "139(1) - On or Before Due Date", (None, "Statutory Default", None, None), "AUTO_POPULATED"),
            ("metadata", "metadata.assessment_year", "Assessment Year / Tax Year", "text", f"AY {norm_ay} ({law.statutory_version_id})", (None, "Tax Case", None, None), "AUTO_POPULATED"),
            # Salary
            ("salary", "salary.salary_17_1", "Salary u/s 17(1)", "currency", sal_17_1 if (f16 or f26as or sal_17_1 > 0) else 0.0, f16_cit if f16 else f26as_cit, "NOT_APPLICABLE" if not has_salary_profile else ("CA_CORRECTED" if sal_doc_corrected else ("AUTO_POPULATED" if (f16 or f26as) else "MISSING"))),
            ("salary", "salary.perquisites_17_2", "Value of Perquisites u/s 17(2)", "currency", perq_17_2, f16_cit, "NOT_APPLICABLE" if not has_salary_profile else ("AUTO_POPULATED" if f16 else "MISSING")),
            ("salary", "salary.exemptions_us_10", "Exempt Allowances u/s 10 (HRA/LTA)", "currency", ex_10, f16_cit, "NOT_APPLICABLE" if not has_salary_profile else ("AUTO_POPULATED" if f16 else "MISSING")),
            ("salary", "salary.standard_deduction_16ia", "Standard Deduction u/s 16(ia)", "currency", std_ded_val, f16_cit, "NOT_APPLICABLE" if not has_salary_profile else ("AUTO_POPULATED" if (f16 or sal_17_1 > 0) else "MISSING")),
            ("salary", "salary.professional_tax_16iii", "Professional Tax u/s 16(iii)", "currency", prof_tax_val, f16_cit, "NOT_APPLICABLE" if not has_salary_profile else ("AUTO_POPULATED" if f16 else "MISSING")),
            # House Property
            ("house_property", "house_property.gross_rent_received", "Gross Annual Rent Received", "currency", rent_rec, hp_cit, "AUTO_POPULATED" if has_hp_profile else "NOT_APPLICABLE"),
            ("house_property", "house_property.municipal_tax_paid", "Municipal Taxes Paid (Supporting Receipt Required)", "currency", muni_tax_raw, hp_cit, "NOT_APPLICABLE" if not has_hp_profile else ("AUTO_POPULATED" if muni_tax_raw is not None else ("MISSING" if rent_rec > 0 else "AUTO_POPULATED"))),
            ("house_property", "house_property.home_loan_interest_24b", "Home Loan Interest u/s 24(b)", "currency", loan_int, hp_cit, "AUTO_POPULATED" if has_hp_profile else "NOT_APPLICABLE"),
            # Business & Profession & Corporate P&L
            ("business_profession", "business_profession.accounting_basis", "Accounting / Presumptive Basis", "enum", accounting_basis, biz_cit, "AUTO_POPULATED"),
            ("business_profession", "business_profession.gross_turnover", "Gross Turnover / Revenue / Professional Receipts", "currency", gross_turnover, biz_cit, "AUTO_POPULATED" if (biz_doc or gst_doc or gross_turnover > 0) else "MISSING"),
            ("business_profession", "business_profession.total_expenses", "Total Recorded Business Expenses", "currency", biz_fin.get("total_expenses") or 0.0, biz_cit, "AUTO_POPULATED" if biz_fin.get("total_expenses") else "AUTO_POPULATED"),
            ("business_profession", "business_profession.digital_receipts", "Digital / UPI / Bank Turnover", "currency", digital_receipts, biz_cit, "AUTO_POPULATED" if (biz_doc or bank_doc) else "AUTO_POPULATED"),
            ("business_profession", "business_profession.cash_receipts", "Cash Turnover / Counter Sales", "currency", cash_receipts, biz_cit, "AUTO_POPULATED" if biz_doc else "AUTO_POPULATED"),
            ("business_profession", "business_profession.net_pgbp_profit", "Book Profit / Net Business or Presumptive Profit", "currency", inc.income_pgbp, biz_cit, "AUTO_POPULATED" if (biz_doc or gst_doc or inc.income_pgbp > 0 or biz_fin.get("book_profit") is not None) else "AUTO_POPULATED"),
            # Balance Sheet (Corporate & Proprietorship)
            ("balance_sheet", "balance_sheet.fixed_assets", "Fixed Assets (Net)", "currency", bs_fin.get("fixed_assets"), biz_cit, "AUTO_POPULATED" if bs_fin.get("fixed_assets") is not None else "NOT_APPLICABLE"),
            ("balance_sheet", "balance_sheet.receivables", "Trade Receivables", "currency", bs_fin.get("receivables"), biz_cit, "AUTO_POPULATED" if bs_fin.get("receivables") is not None else "NOT_APPLICABLE"),
            ("balance_sheet", "balance_sheet.bank_balance", "Bank & Cash Balances", "currency", bs_fin.get("bank_balance"), biz_cit, "AUTO_POPULATED" if bs_fin.get("bank_balance") is not None else "NOT_APPLICABLE"),
            ("balance_sheet", "balance_sheet.total_assets", "Total Balance Sheet Assets", "currency", bs_fin.get("total_assets"), biz_cit, "AUTO_POPULATED" if bs_fin.get("total_assets") is not None else "NOT_APPLICABLE"),
            ("balance_sheet", "balance_sheet.share_capital", "Share Capital / Partner Capital", "currency", bs_fin.get("share_capital"), biz_cit, "AUTO_POPULATED" if bs_fin.get("share_capital") is not None else "NOT_APPLICABLE"),
            ("balance_sheet", "balance_sheet.borrowings", "Total Borrowings", "currency", bs_fin.get("borrowings"), biz_cit, "AUTO_POPULATED" if bs_fin.get("borrowings") is not None else "NOT_APPLICABLE"),
            ("balance_sheet", "balance_sheet.payables", "Trade Payables", "currency", bs_fin.get("payables"), biz_cit, "AUTO_POPULATED" if bs_fin.get("payables") is not None else "NOT_APPLICABLE"),
            ("balance_sheet", "balance_sheet.total_liabilities_and_equity", "Total Liabilities & Equity", "currency", bs_fin.get("total_liabilities_and_equity"), biz_cit, "AUTO_POPULATED" if bs_fin.get("total_liabilities_and_equity") is not None else "NOT_APPLICABLE"),
            # Capital Gains
            ("capital_gains", "capital_gains.stcg_111a", "Short-Term Capital Gains (u/s 111A)", "currency", inc.stcg_111a, cg_cit, "AUTO_POPULATED" if cg_doc or inc.stcg_111a > 0 else "AUTO_POPULATED"),
            ("capital_gains", "capital_gains.ltcg_112a", "Long-Term Capital Gains (u/s 112A)", "currency", inc.ltcg_112a, cg_cit, "AUTO_POPULATED" if cg_doc or inc.ltcg_112a > 0 else "AUTO_POPULATED"),
            ("capital_gains", "capital_gains.ltcg_112", "Long-Term Capital Gains (u/s 112)", "currency", _to_float(cg_doc.get("ltcg_112")), cg_cit, "AUTO_POPULATED"),
            # Other Sources & Separated Non-Revenue Bank Items
            ("other_sources", "other_sources.savings_interest", "Savings Bank Interest", "currency", inc.savings_interest, ais_cit, "REQUIRES_REVIEW" if sav_mismatch else ("AUTO_POPULATED" if has_docs else "MISSING")),
            ("other_sources", "other_sources.fd_interest", "Fixed Deposit / Other Interest", "currency", _to_float(getattr(inc, "fd_interest", 0.0) or bank_doc.get("fd_interest_credited")), ais_cit, "AUTO_POPULATED"),
            ("other_sources", "other_sources.dividend_income", "Dividend Income", "currency", inc.dividend_income, ais_cit, "AUTO_POPULATED"),
            ("other_sources", "other_sources.loan_receipt_excluded", "Financing Loan Receipt (Excluded from Income)", "currency", non_rev.get("loan_receipt_excluded_from_income"), biz_cit, "AUTO_POPULATED" if non_rev.get("loan_receipt_excluded_from_income") is not None else "NOT_APPLICABLE"),
            ("other_sources", "other_sources.family_transfer_separate", "Family Support Transfer (Separated u/s 56(2)(x) Review)", "currency", non_rev.get("family_transfer_separate"), biz_cit, "REQUIRES_REVIEW" if non_rev.get("family_transfer_separate") is not None else "NOT_APPLICABLE"),
            ("other_sources", "other_sources.fd_principal_excluded", "Fixed Deposit Principal Transfer (Non-Income)", "currency", non_rev.get("fd_principal_transfer_non_income"), ais_cit, "AUTO_POPULATED" if non_rev.get("fd_principal_transfer_non_income") is not None else "NOT_APPLICABLE"),
            # Deductions VI-A
            ("deductions", "deductions.sec_80c", "Section 80C Investments", "currency", ded.sec_80c, inv_cit, "AUTO_POPULATED" if (f16 or inv_cit[0]) else "AUTO_POPULATED"),
            ("deductions", "deductions.sec_80ccd_1b_nps", "Section 80CCD(1B) NPS", "currency", ded.sec_80ccd_1b_nps, inv_cit, "AUTO_POPULATED"),
            ("deductions", "deductions.sec_80ccd_2_employer_nps", "Section 80CCD(2) Employer NPS", "currency", getattr(ded, "sec_80ccd_2_employer_nps", 0.0), f16_cit if f16 else inv_cit, "AUTO_POPULATED"),
            ("deductions", "deductions.sec_80d_health", "Section 80D Health Insurance", "currency", ded.sec_80d_health, inv_cit, "AUTO_POPULATED"),
            ("deductions", "deductions.sec_80tta_ttb", "Section 80TTA / 80TTB Deduction", "currency", ded.sec_80tta_ttb_interest, ais_cit, "AUTO_POPULATED"),
            ("deductions", "deductions.sec_80u_disability", "Section 80U Disability Deduction", "currency", getattr(ded, "sec_80u_disability", 0.0), (None, "Manual CA / Form 10-IA", None, None), "AUTO_POPULATED"),
            ("deductions", "deductions.relief_us_89", "Section 89(1) Salary Arrears Relief", "currency", getattr(ded, "relief_us_89", 0.0), (None, "Form 10E / Form 16", None, None), "AUTO_POPULATED"),
            # Taxes Paid
            ("taxes_paid", "taxes_paid.tds_salary_192", "TDS on Salary (Sec 192)", "currency", tds_sal, f26as_cit if f26as else f16_cit, "REQUIRES_REVIEW" if tds_mismatch else ("CA_CORRECTED" if tds_doc_corrected else ("AUTO_POPULATED" if has_docs else "MISSING"))),
            ("taxes_paid", "taxes_paid.tds_non_salary", "TDS Non-Salary (194A/194J)", "currency", tds_non_sal, f26as_cit, "AUTO_POPULATED" if has_docs else "AUTO_POPULATED"),
            ("taxes_paid", "taxes_paid.tcs_credits", "TCS Collected (Form 26AS)", "currency", tcs_val, f26as_cit, "AUTO_POPULATED"),
            ("taxes_paid", "taxes_paid.advance_tax", "Advance Tax Paid", "currency", derived["advance_tax"], f26as_cit, "AUTO_POPULATED"),
            ("taxes_paid", "taxes_paid.self_assessment_tax", "Self-Assessment Tax Paid", "currency", 0.0, f26as_cit, "AUTO_POPULATED"),
            # Disclosures
            ("disclosures", "disclosures.is_director", "Directorship in Any Company", "boolean", special_disc.get("hasDirectorship") == "YES" if "hasDirectorship" in special_disc else None, (None, "Discovery Intake", None, None), "CLIENT_CONFIRMED" if "hasDirectorship" in special_disc else "MISSING"),
            ("disclosures", "disclosures.holds_unlisted_equity", "Held Unlisted Equity Shares", "boolean", special_disc.get("holdsUnlistedShares") == "YES" if "holdsUnlistedShares" in special_disc else None, (None, "Discovery Intake", None, None), "CLIENT_CONFIRMED" if "holdsUnlistedShares" in special_disc else "MISSING"),
            ("disclosures", "disclosures.has_foreign_assets", "Foreign Assets / Income", "boolean", special_disc.get("hasForeignAssetsOrIncome") == "YES" if "hasForeignAssetsOrIncome" in special_disc else None, (None, "Discovery Intake", None, None), "CLIENT_CONFIRMED" if "hasForeignAssetsOrIncome" in special_disc else "MISSING"),
            # Bank Details
            ("bank_details", "bank_details.bank_name", "Primary Refund Bank Name", "text", client.bank_name if client else None, (None, "Client Bank Record", None, None), "AUTO_POPULATED" if (client and client.bank_name) else "MISSING"),
            ("bank_details", "bank_details.ifsc_code", "Bank IFSC Code", "text", client.bank_ifsc if client else None, (None, "Client Bank Record", None, None), "AUTO_POPULATED" if (client and client.bank_ifsc) else "MISSING"),
            ("bank_details", "bank_details.account_number", "Bank Account Number", "text", client.bank_account_no if client else None, (None, "Client Bank Record", None, None), "AUTO_POPULATED" if (client and client.bank_account_no) else "MISSING"),
            ("bank_details", "bank_details.account_type", "Account Type (SB/CA)", "enum", (client.bank_account_type if (client and client.bank_account_type) else "SAVINGS"), (None, "Client Bank Record", None, None), "AUTO_POPULATED"),
            # Verification
            ("verification", "verification.capacity", "Verification Capacity", "text", "Karta" if (client and client.legal_type == "HUF") else "Self", (None, "Statutory Rule Sec 140", None, None), "AUTO_POPULATED"),
            ("verification", "verification.place", "Verification Place", "text", "India", (None, "Firm Filing Profile", None, None), "AUTO_POPULATED"),
            ("verification", "verification.ca_review_status", "CA Partner Review Status", "text", (comp_obj.ca_review_status if comp_obj else tax_case.ca_review_status) or "PENDING_CA_REVIEW", (None, "CA Sign-Off Gate", None, None), "AUTO_POPULATED"),
        ]

        existing_entries = {
            e.field_path: e
            for e in db.query(DBCanonicalFieldEntry)
            .filter(DBCanonicalFieldEntry.canonical_case_id == canon.id)
            .all()
        }

        for section_key, fpath, label, vtype, raw_val, cit_tuple, default_status in descriptors:
            src_doc_id, src_doc_name, src_page, cit_obj = cit_tuple
            existing = existing_entries.get(fpath)
            if not existing:
                entry = DBCanonicalFieldEntry(
                    id=f"cf-{uuid.uuid4().hex[:10]}",
                    firm_id=firm_id,
                    client_id=tax_case.client_id,
                    case_id=tax_case.id,
                    canonical_case_id=canon.id,
                    tax_year=norm_ay,
                    statutory_version_id=law.statutory_version_id,
                    section_key=section_key,
                    field_path=fpath,
                    field_label=label,
                    value_type=vtype,
                    original_value_json=_json_dumps(raw_val),
                    effective_value_json=_json_dumps(raw_val),
                    source_document_id=src_doc_id,
                    source_document_name=src_doc_name,
                    source_page_number=src_page,
                    source_citation_json=_json_dumps(cit_obj) if cit_obj else None,
                    field_status=default_status,
                )
                db.add(entry)
                if src_doc_id and _is_present(raw_val, vtype):
                    db.add(
                        DBCanonicalFieldAudit(
                            id=f"cfa-{uuid.uuid4().hex[:10]}",
                            firm_id=firm_id,
                            client_id=tax_case.client_id,
                            case_id=tax_case.id,
                            canonical_case_id=canon.id,
                            field_path=fpath,
                            action="EXTRACTED_SYNC",
                            previous_value_json=None,
                            new_value_json=_json_dumps(raw_val),
                            actor_id=actor_id,
                            actor_name=actor_name,
                            actor_role=actor_role,
                            reason=f"Auto-populated from {src_doc_name}",
                            source_document_id=src_doc_id,
                            source_page_number=src_page,
                        )
                    )
            else:
                # Preserve immutable correction / manual verification!
                if existing.corrected_value_json is not None or existing.field_status in ("CA_CORRECTED", "CLIENT_CONFIRMED"):
                    # Keep effective_value untouched, refresh source citation if missing
                    if src_doc_id and not existing.source_document_id:
                        existing.source_document_id = src_doc_id
                        existing.source_document_name = src_doc_name
                        existing.source_page_number = src_page
                        existing.source_citation_json = _json_dumps(cit_obj) if cit_obj else existing.source_citation_json
                else:
                    existing.original_value_json = _json_dumps(raw_val)
                    existing.effective_value_json = _json_dumps(raw_val)
                    existing.source_document_id = src_doc_id or existing.source_document_id
                    existing.source_document_name = src_doc_name or existing.source_document_name
                    existing.source_page_number = src_page or existing.source_page_number
                    if cit_obj:
                        existing.source_citation_json = _json_dumps(cit_obj)
                    if not existing.verified_at:
                        existing.field_status = default_status

        prev_payload = _json_loads(canon.canonical_payload_json, {}) or {}
        if tds_entries:
            prev_payload.setdefault("taxes_paid", {})["tds_entries"] = tds_entries
        prev_payload["business_financials"] = biz_fin
        prev_payload["balance_sheet_financials"] = bs_fin
        prev_payload["house_property_details"] = hp_det
        prev_payload["capital_gains"] = {
            **cg_doc,
            "scrips_112a": list(cg_doc.get("schedule_112a_rows") or []) if cg_doc else ((prev_payload.get("capital_gains") or {}).get("scrips_112a") or []),
        }
        prev_payload["classified_non_revenue_items"] = non_rev
        prev_payload["financial_validation"] = fin_val_report
        prev_payload["source_documents"] = src_docs
        canon.canonical_payload_json = _json_dumps(prev_payload)

        canon.tax_year = norm_ay
        canon.statutory_version_id = law.statutory_version_id
        canon.last_synced_at = datetime.now(timezone.utc)
        db.flush()

        return cls.recompute_canonical_case(
            db=db,
            canonical_case=canon,
            actor_name=actor_name,
            actor_role=actor_role,
            firm_name=firm.name if firm else "Chartered Accountant Firm",
            bump_version=False,
        )

    @classmethod
    def recompute_canonical_case(
        cls,
        db: Session,
        canonical_case: DBCanonicalTaxCase,
        actor_name: str = "Deterministic Tax Engine",
        actor_role: str = "SYSTEM",
        firm_name: Optional[str] = None,
        bump_version: bool = True,
    ) -> DBCanonicalTaxCase:
        """
        Deterministically recalculates all derived schedule subtotals, 5 income heads,
        Old vs New tax comparison, ITR eligibility, and canonical snapshot hash from DBCanonicalFieldEntry rows.
        """
        db.flush()
        entries = (
            db.query(DBCanonicalFieldEntry)
            .filter(DBCanonicalFieldEntry.canonical_case_id == canonical_case.id)
            .all()
        )
        fmap: Dict[str, DBCanonicalFieldEntry] = {e.field_path: e for e in entries}

        def val(path: str, default: Any = 0.0) -> Any:
            e = fmap.get(path)
            if not e:
                return default
            v = _json_loads(e.effective_value_json, default)
            return default if v is None else v

        def set_derived(path: str, label: str, section_key: str, new_val: Any, vtype: str = "currency") -> None:
            e = fmap.get(path)
            enc = _json_dumps(new_val)
            if not e:
                e = DBCanonicalFieldEntry(
                    id=f"cf-{uuid.uuid4().hex[:10]}",
                    firm_id=canonical_case.firm_id,
                    client_id=canonical_case.client_id,
                    case_id=canonical_case.case_id,
                    canonical_case_id=canonical_case.id,
                    tax_year=canonical_case.tax_year,
                    statutory_version_id=canonical_case.statutory_version_id,
                    section_key=section_key,
                    field_path=path,
                    field_label=label,
                    value_type=vtype,
                    original_value_json=enc,
                    effective_value_json=enc,
                    source_document_name="Canonical Calculation Engine",
                    field_status="AUTO_POPULATED",
                )
                db.add(e)
                fmap[path] = e
            elif e.corrected_value_json is None:
                e.original_value_json = enc
                e.effective_value_json = enc

        prev_canon_payload = _json_loads(canonical_case.canonical_payload_json, {}) or {}
        existing_tds_entries = (prev_canon_payload.get("taxes_paid") or {}).get("tds_entries") or []

        norm_ay = normalize_assessment_year(canonical_case.tax_year)
        law = get_statutory_version(norm_ay)

        # 1. Head 1: Salary
        sal_17_1 = float(val("salary.salary_17_1", 0.0) or 0.0)
        perq_17_2 = float(val("salary.perquisites_17_2", 0.0) or 0.0)
        ex_10 = float(val("salary.exemptions_us_10", 0.0) or 0.0)
        gross_sal_total = max(0.0, sal_17_1 + perq_17_2 - ex_10)
        std_ded = float(val("salary.standard_deduction_16ia", law.new_regime_standard_deduction if gross_sal_total > 0 else 0.0) or 0.0)
        if gross_sal_total > 0 and std_ded == 0.0 and fmap.get("salary.standard_deduction_16ia") and fmap["salary.standard_deduction_16ia"].corrected_value_json is None:
            std_ded = min(gross_sal_total, law.new_regime_standard_deduction)
            set_derived("salary.standard_deduction_16ia", "Standard Deduction u/s 16(ia)", "salary", std_ded)
        prof_tax = float(val("salary.professional_tax_16iii", 0.0) or 0.0)
        net_sal = max(0.0, gross_sal_total - std_ded - prof_tax)
        set_derived("salary.net_salary", "Income Chargeable under Head Salaries", "salary", net_sal)

        # 2. Head 2: House Property (distinguish missing municipal tax evidence cleanly from 0)
        rent_rec = float(val("house_property.gross_rent_received", 0.0) or 0.0)
        muni_tax_raw_entry = fmap.get("house_property.municipal_tax_paid")
        muni_tax_val = _json_loads(muni_tax_raw_entry.effective_value_json, None) if muni_tax_raw_entry else None
        muni_tax = float(muni_tax_val or 0.0)
        loan_int = float(val("house_property.home_loan_interest_24b", 0.0) or 0.0)
        if rent_rec > 0:
            nav_before_30pct = round(max(0.0, rent_rec - muni_tax), 2)
            net_hp = round(nav_before_30pct * 0.70 - loan_int, 2)
        elif loan_int > 0:
            nav_before_30pct = 0.0
            net_hp = round(-min(loan_int, 200000.0), 2)
        else:
            nav_before_30pct = 0.0
            net_hp = 0.0
        set_derived("house_property.net_hp_income", "Net Income / (Loss) from House Property", "house_property", net_hp)

        # 3. Head 3: Business / Profession (respect actual P&L books vs conditional presumptive elections)
        gross_to = float(val("business_profession.gross_turnover", 0.0) or 0.0)
        total_biz_exp = float(val("business_profession.total_expenses", 0.0) or 0.0)
        dig_rc = float(val("business_profession.digital_receipts", 0.0) or 0.0)
        cash_rc = float(val("business_profession.cash_receipts", 0.0) or 0.0)
        acc_basis = str(val("business_profession.accounting_basis", "PRESUMPTIVE_44AD") or "PRESUMPTIVE_44AD")
        pgbp_entry = fmap.get("business_profession.net_pgbp_profit")
        net_pgbp = float(val("business_profession.net_pgbp_profit", 0.0) or 0.0)
        client_for_pgbp = (
            db.query(DBClientProfile)
            .filter(DBClientProfile.id == canonical_case.client_id, DBClientProfile.firm_id == canonical_case.firm_id)
            .first()
        )
        if pgbp_entry and pgbp_entry.corrected_value_json is None and acc_basis not in ("NOT_APPLICABLE", "ACTUAL_BOOKS", "CORPORATE_MERCANTILE", "PROFESSIONAL_RECEIPTS_PENDING_CA"):
            if dig_rc > 0 or cash_rc > 0:
                net_pgbp = round(dig_rc * 0.06 + cash_rc * 0.08, 2)
                pgbp_entry.effective_value_json = _json_dumps(net_pgbp)
                if gross_to == 0.0:
                    gross_to = round(dig_rc + cash_rc, 2)
                    set_derived("business_profession.gross_turnover", "Gross Turnover / Professional Receipts", "business_profession", gross_to)
            elif gross_to > 0 and net_pgbp == 0.0:
                presumptive_rate = 0.50 if (client_for_pgbp and client_for_pgbp.occupation_profile == "FREELANCER_PROFESSIONAL") else 0.08
                net_pgbp = round(gross_to * presumptive_rate, 2)
                pgbp_entry.effective_value_json = _json_dumps(net_pgbp)

        # 4. Head 4: Capital Gains
        stcg_111a = float(val("capital_gains.stcg_111a", 0.0) or 0.0)
        ltcg_112a = float(val("capital_gains.ltcg_112a", 0.0) or 0.0)
        ltcg_112 = float(val("capital_gains.ltcg_112", 0.0) or 0.0)
        total_cg = round(stcg_111a + ltcg_112a + ltcg_112, 2)
        set_derived("capital_gains.total_capital_gains", "Total Capital Gains", "capital_gains", total_cg)

        # 5. Head 5: Other Sources
        sav_int = float(val("other_sources.savings_interest", 0.0) or 0.0)
        fd_int = float(val("other_sources.fd_interest", 0.0) or 0.0)
        div_inc = float(val("other_sources.dividend_income", 0.0) or 0.0)
        total_os = round(sav_int + fd_int + div_inc, 2)
        set_derived("other_sources.total_other_sources", "Total Income from Other Sources", "other_sources", total_os)

        # 6. Deductions & Taxes Paid
        sec_80c = float(val("deductions.sec_80c", 0.0) or 0.0)
        sec_80ccd = float(val("deductions.sec_80ccd_1b_nps", 0.0) or 0.0)
        sec_80ccd2 = float(val("deductions.sec_80ccd_2_employer_nps", 0.0) or 0.0)
        sec_80d = float(val("deductions.sec_80d_health", 0.0) or 0.0)
        sec_80tta = float(val("deductions.sec_80tta_ttb", 0.0) or 0.0)
        sec_80u = float(val("deductions.sec_80u_disability", 0.0) or 0.0)
        relief_89 = float(val("deductions.relief_us_89", 0.0) or 0.0)

        tds_sal = float(val("taxes_paid.tds_salary_192", 0.0) or 0.0)
        tds_non_sal = float(val("taxes_paid.tds_non_salary", 0.0) or 0.0)
        tcs_val = float(val("taxes_paid.tcs_credits", 0.0) or 0.0)
        adv_tax = float(val("taxes_paid.advance_tax", 0.0) or 0.0)
        self_tax = float(val("taxes_paid.self_assessment_tax", 0.0) or 0.0)
        total_taxes_paid = round(tds_sal + tds_non_sal + tcs_val + adv_tax + self_tax, 2)
        set_derived("taxes_paid.total_taxes_paid", "Total Prepaid Taxes", "taxes_paid", total_taxes_paid)

        client = (
            db.query(DBClientProfile)
            .filter(DBClientProfile.id == canonical_case.client_id, DBClientProfile.firm_id == canonical_case.firm_id)
            .first()
        )
        pres_mode = None
        if acc_basis == "PRESUMPTIVE_44ADA" or (client_for_pgbp and client_for_pgbp.occupation_profile == "FREELANCER_PROFESSIONAL" and acc_basis not in ("ACTUAL_BOOKS", "CORPORATE_MERCANTILE")):
            pres_mode = "44ADA"
        elif acc_basis == "PRESUMPTIVE_44AE":
            pres_mode = "44AE"
        elif acc_basis == "PRESUMPTIVE_44AD":
            pres_mode = "44AD"

        disc_recomp = _json_loads(client.discovery_json if client else None, {}) or {}
        hp_det_r = prev_canon_payload.get("house_property_details") or {}
        cg_det_r = prev_canon_payload.get("capital_gains") or {}
        hp_props_c = (
            (disc_recomp.get("houseProperties") if isinstance(disc_recomp.get("houseProperties"), list) else None)
            or (hp_det_r.get("properties") if hp_det_r else None)
            or []
        )
        scrips_112a_c = (
            (disc_recomp.get("capitalGainsScrips112a") if isinstance(disc_recomp.get("capitalGainsScrips112a"), list) else None)
            or (cg_det_r.get("schedule_112a_rows") or cg_det_r.get("scrips_112a") if cg_det_r else None)
            or []
        )
        bf_losses_c = (
            (disc_recomp.get("broughtForwardLosses") if isinstance(disc_recomp.get("broughtForwardLosses"), dict) else None)
            or (cg_det_r.get("brought_forward_losses") if cg_det_r else None)
            or {}
        )
        fa_c = (
            (disc_recomp.get("foreignAssets") if isinstance(disc_recomp.get("foreignAssets"), dict) else None)
            or (prev_canon_payload.get("foreign_assets") or {})
        )
        al_c = (
            (disc_recomp.get("assetsAndLiabilities") if isinstance(disc_recomp.get("assetsAndLiabilities"), dict) else None)
            or (prev_canon_payload.get("assets_and_liabilities") or {})
        )
        dep_blks_c = (
            (disc_recomp.get("depreciationBlocks") if isinstance(disc_recomp.get("depreciationBlocks"), list) else None)
            or (prev_canon_payload.get("depreciation_blocks") or [])
        )
        biz_oi_c = (
            (disc_recomp.get("businessAdjustmentsOI") if isinstance(disc_recomp.get("businessAdjustmentsOI"), dict) else None)
            or (prev_canon_payload.get("business_adjustments_oi") or {})
        )
        audit_44ab_c = (
            (disc_recomp.get("taxAudit44AB") if isinstance(disc_recomp.get("taxAudit44AB"), dict) else None)
            or (prev_canon_payload.get("tax_audit_44ab") or {})
        )
        gst_rec_c = (
            (disc_recomp.get("gstReconciliation") if isinstance(disc_recomp.get("gstReconciliation"), list) else None)
            or (prev_canon_payload.get("gst_reconciliation") or [])
        )
        if not gst_rec_c and isinstance(prev_canon_payload.get("business_financials"), dict):
            bf_gst = prev_canon_payload["business_financials"].get("gst_taxable_supplies")
            gst_id_c = (disc_recomp.get("businessProfession") or {}).get("gstin")
            if bf_gst is not None and gst_id_c:
                gst_rec_c = [{"gstin": gst_id_c, "turnover_reported": gross_to, "gst_supplies": float(bf_gst or 0.0)}]
        income_model = IncomeHeadDetails(
            income_salaries=gross_sal_total,
            income_house_property=net_hp,
            house_properties=hp_props_c,
            income_pgbp=net_pgbp,
            is_presumptive_44ada=(pres_mode == "44ADA"),
            presumptive_election=pres_mode,
            gross_turnover=gross_to,
            gross_professional_receipts=gross_to if pres_mode == "44ADA" else 0.0,
            digital_receipts=dig_rc,
            cash_receipts=cash_rc,
            stcg_111a=stcg_111a,
            ltcg_112a=ltcg_112a,
            ltcg_112=ltcg_112,
            total_capital_gains=total_cg,
            capital_gains_scrips_112a=scrips_112a_c,
            brought_forward_losses=bf_losses_c,
            foreign_assets=fa_c,
            assets_and_liabilities=al_c,
            depreciation_blocks=dep_blks_c,
            business_adjustments_oi=biz_oi_c,
            tax_audit_44ab=audit_44ab_c,
            gst_reconciliation=gst_rec_c,
            business_financials=prev_canon_payload.get("business_financials"),
            savings_interest=sav_int,
            fd_interest=fd_int,
            dividend_income=div_inc,
            total_other_sources=total_os,
            gross_total_income=round(gross_sal_total + net_hp + net_pgbp + total_cg + total_os, 2),
        )
        ded_model = DeductionsDetail(
            standard_deduction=std_ded,
            professional_tax=prof_tax,
            sec_80c=sec_80c,
            sec_80ccd_1b_nps=sec_80ccd,
            sec_80ccd_2_employer_nps=sec_80ccd2,
            sec_80d_health=sec_80d,
            sec_80tta_ttb_interest=sec_80tta,
            sec_80u_disability=sec_80u,
            sec_80u_severe=(sec_80u >= 125000.0),
            relief_us_89=relief_89,
        )

        is_company = bool(client and str(client.legal_type or "").upper() == "COMPANY")
        if is_company:
            comp_res = None
            chosen_reg_enum = TaxRegimeEnum.CORPORATE_PENDING_CA_INPUT if hasattr(TaxRegimeEnum, "CORPORATE_PENDING_CA_INPUT") else TaxRegimeEnum.NEW_REGIME_115BAC
            chosen_reg_value = "CORPORATE_PENDING_CA_INPUT"
            corp_gti = round(max(0.0, gross_sal_total + net_hp + net_pgbp + total_cg + total_os), 2)

            set_derived("tax_computation.chosen_regime", "Selected Tax Regime", "tax_computation", chosen_reg_value, "enum")
            set_derived("tax_computation.gross_total_income", "Gross Total Income / Pre-Tax Book Profit", "tax_computation", corp_gti)
            set_derived("tax_computation.chosen_total_deductions", "Total Deductions Allowed (Pending Corporate Adjustments)", "tax_computation", None)
            set_derived("tax_computation.chosen_taxable_income", "Net Taxable Total Income (Pending Sec 32 / MAT)", "tax_computation", None)
            set_derived("tax_computation.chosen_basic_tax", "Corporate Tax Payable (Pending CA Input)", "tax_computation", None)
            set_derived("tax_computation.chosen_rebate_87a", "Rebate u/s 87A (Not Applicable to Companies)", "tax_computation", None)
            set_derived("tax_computation.chosen_cess", "Health & Education Cess (Pending)", "tax_computation", None)
            set_derived("tax_computation.chosen_tax_liability", "Gross Corporate Tax Liability (Pending)", "tax_computation", None)
            set_derived("tax_computation.net_tax_payable", "Net Tax Payable (Pending)", "tax_computation", None)
            set_derived("tax_computation.refund_due", "Direct Tax Refund Due (Pending)", "tax_computation", None)
        else:
            comp_res = TaxCalculator.compare_and_optimize(
                client_pan=canonical_case.client_pan,
                client_name=client.name if client else canonical_case.client_pan,
                income=income_model,
                deductions=ded_model,
                prepaid_tax=tds_sal + tds_non_sal + tcs_val,
                advance_tax=adv_tax + self_tax,
                assessment_year=norm_ay,
                dob_or_doi=getattr(client, "dob_or_doi", None) if client else None,
            )

            chosen_reg_enum = comp_res.recommended_regime
            chosen_reg_value = chosen_reg_enum.value
            chosen_calc = comp_res.new_regime if chosen_reg_enum == TaxRegimeEnum.NEW_REGIME_115BAC else comp_res.old_regime

            set_derived("tax_computation.chosen_regime", "Selected Tax Regime", "tax_computation", chosen_reg_value, "enum")
            set_derived("tax_computation.gross_total_income", "Gross Total Income (5 Heads)", "tax_computation", round(chosen_calc.gross_total_income, 2))
            set_derived("tax_computation.chosen_total_deductions", "Total Deductions Allowed (Chosen Regime)", "tax_computation", round(chosen_calc.total_deductions, 2))
            set_derived("tax_computation.chosen_taxable_income", "Net Taxable Total Income (Sec 288A)", "tax_computation", round(chosen_calc.total_taxable_income, 2))
            set_derived("tax_computation.chosen_basic_tax", "Tax Payable on Total Income", "tax_computation", round(chosen_calc.basic_tax, 2))
            set_derived("tax_computation.chosen_rebate_87a", "Rebate u/s 87A", "tax_computation", round(chosen_calc.rebate_87a, 2))
            set_derived("tax_computation.chosen_cess", "Health & Education Cess (4%)", "tax_computation", round(chosen_calc.health_and_education_cess, 2))
            set_derived("tax_computation.chosen_tax_liability", "Gross Tax Liability", "tax_computation", round(chosen_calc.total_tax_liability, 2))
            set_derived("tax_computation.net_tax_payable", "Net Tax Payable (Sec 288B)", "tax_computation", round(chosen_calc.tax_due_amount, 2))
            set_derived("tax_computation.refund_due", "Direct Tax Refund Due", "tax_computation", round(chosen_calc.refund_amount, 2))

        # Dynamic ITR Eligibility Check on live canonical state (never blindly elect Sec 44AD/44ADA on actual books or student cases without CA confirmation)
        bp_disc = ((_json_loads(client.discovery_json if client else None, {}) or {}).get("businessProfession") or {}) if client else {}
        ca_pres_confirmed = bool(bp_disc.get("caPresumptiveValidated"))
        if bp_disc.get("presumptiveElection") in ("44AD", "44ADA", "44AE") and (
            bp_disc.get("presumptiveElection") != "44ADA" or ca_pres_confirmed or (client and client.occupation_profile == "PROFESSIONAL")
        ):
            pres_election = bp_disc.get("presumptiveElection")
        elif acc_basis in ("PRESUMPTIVE_44AD", "PRESUMPTIVE_44ADA", "PRESUMPTIVE_44AE"):
            pres_election = acc_basis.replace("PRESUMPTIVE_", "")
        elif acc_basis in ("ACTUAL_BOOKS", "CORPORATE_MERCANTILE", "PROFESSIONAL_RECEIPTS_PENDING_CA"):
            pres_election = None
        elif client and client.occupation_profile == "FREELANCER_PROFESSIONAL":
            pres_election = "44ADA"
        elif dig_rc > 0 or cash_rc > 0:
            pres_election = "44AD"
        else:
            pres_election = None
        carriages_list = bp_disc.get("goodsCarriages") or []
        carriages_cnt = int(bp_disc.get("goodsCarriagesCount") or len(carriages_list) or 0)
        itr_eval = ITRSelectionEngine.evaluate(
            entity_type=(client.legal_type if client else "INDIVIDUAL"),
            residential_status=str(val("residential_status.status", "RESIDENT")),
            incomes={
                "salary": gross_sal_total,
                "house_property": net_hp,
                "house_property_count": len(hp_props_c) if hp_props_c else (1 if net_hp != 0 else 0),
                "house_properties": hp_props_c,
                "business_profession": net_pgbp,
                "has_business_profession": net_pgbp > 0 or gross_to > 0 or pres_election in ("44AD", "44ADA", "44AE"),
                "presumptive_election": pres_election,
                "turnover": gross_to,
                "digital_receipts": dig_rc,
                "cash_receipts": cash_rc if (dig_rc > 0 or cash_rc > 0) else None,
                "professional_receipts": gross_to,
                "goods_carriages": carriages_list,
                "goods_carriages_count": carriages_cnt,
                "capital_gains": total_cg,
                "capital_gains_stcg": stcg_111a,
                "capital_gains_ltcg": ltcg_112a + ltcg_112,
                "capital_gains_ltcg_112a": ltcg_112a,
                "capital_gains_ltcg_112": ltcg_112,
                "has_capital_gains": total_cg > 0,
                "other_sources": total_os,
            },
            disclosures={
                "is_director_in_company": bool(val("disclosures.is_director", False)),
                "holds_unlisted_equity": bool(val("disclosures.holds_unlisted_equity", False)),
                "has_foreign_assets_or_income": bool(val("disclosures.has_foreign_assets", False)),
            },
            assessment_year=norm_ay,
        )

        # Preserve CA confirmation/sign-off metadata if existing
        repo = TaxpayerRepository(db)
        tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == canonical_case.case_id).first()
        comp_obj = (
            repo.get_tax_computation_by_client_id(canonical_case.client_id, firm_id=canonical_case.firm_id, case_id=canonical_case.case_id)
            or repo.get_tax_computation_by_client_id(canonical_case.client_id, firm_id=canonical_case.firm_id)
            or repo.get_tax_computation_by_pan(canonical_case.client_pan, firm_id=canonical_case.firm_id)
        )
        persisted_itr_sel = _json_loads(comp_obj.itr_selection_json, {}) if comp_obj else {}
        ca_confirmed_form = bool(persisted_itr_sel.get("is_ca_confirmed")) or bool(comp_obj and comp_obj.is_ca_approved)
        comp_sel_form = comp_obj.selected_itr_form if comp_obj else None
        raw_tc_form = tax_case.selected_itr_form if tax_case else None
        if raw_tc_form and "AUTO" in raw_tc_form.upper():
            raw_tc_form = None
        if ca_confirmed_form and (comp_sel_form or raw_tc_form):
            selected_form = comp_sel_form or raw_tc_form or itr_eval.recommended_form
        else:
            selected_form = itr_eval.recommended_form
            if tax_case and tax_case.selected_itr_form != selected_form:
                tax_case.selected_itr_form = selected_form
        review_status = (comp_obj.ca_review_status if comp_obj else None) or (tax_case.ca_review_status if tax_case else "PENDING_CA_REVIEW")
        is_approved = bool(comp_obj.is_ca_approved) if comp_obj else False

        next_version = (canonical_case.snapshot_version or 0) + (1 if bump_version else 0)
        if not firm_name:
            f = db.query(DBFirm).filter(DBFirm.id == canonical_case.firm_id).first()
            firm_name = f.name if f else "Chartered Accountant Firm"

        snapshot_payload = {
            "firm_id": canonical_case.firm_id,
            "firm_name": firm_name,
            "client_id": canonical_case.client_id,
            "case_id": canonical_case.case_id,
            "client_pan": canonical_case.client_pan,
            "assessment_year": norm_ay,
            "statutory_version_id": law.statutory_version_id,
            "selected_itr_form": selected_form,
            "recommended_itr_form": itr_eval.recommended_form,
            "snapshot_version": next_version,
            "personal_info": {
                "pan": str(val("personal_info.pan", canonical_case.client_pan)),
                "name": str(val("personal_info.name", client.name if client else canonical_case.client_pan)),
                "dob_or_doi": val("personal_info.dob_or_doi", None),
                "father_name": val("personal_info.father_name", None),
                "address_line": val("personal_info.address_line", None),
                "city": val("personal_info.city", None),
                "state_code": val("personal_info.state_code", "27"),
                "pin_code": val("personal_info.pin_code", None),
                "email": val("personal_info.email", None),
                "mobile": val("personal_info.mobile", None),
                "legal_type": client.legal_type if client else "INDIVIDUAL",
            },
            "residential_status": {
                "status": str(val("residential_status.status", "RESIDENT")),
                "filing_section": str(val("residential_status.filing_section", "139(1)")),
            },
            "business_financials": {
                **(prev_canon_payload.get("business_financials") or {}),
                "accounting_basis": acc_basis,
                "presumptive_election": pres_election,
                "gross_revenue": gross_to,
                "total_expenses": total_biz_exp,
                "book_profit": net_pgbp if gross_to > 0 or net_pgbp > 0 else (prev_canon_payload.get("business_financials") or {}).get("book_profit"),
            },
            "business_profession": {
                "accounting_basis": acc_basis,
                "presumptive_election": pres_election,
                "gross_turnover": gross_to,
                "digital_receipts": dig_rc,
                "cash_receipts": cash_rc,
                "total_expenses": total_biz_exp,
                "net_pgbp_profit": net_pgbp,
                "goods_carriages": carriages_list,
            },
            "balance_sheet_financials": {
                **(prev_canon_payload.get("balance_sheet_financials") or {}),
                "fixed_assets": val("balance_sheet.fixed_assets", None),
                "receivables": val("balance_sheet.receivables", None),
                "bank_balance": val("balance_sheet.bank_balance", None),
                "total_assets": val("balance_sheet.total_assets", None),
                "share_capital": val("balance_sheet.share_capital", None),
                "borrowings": val("balance_sheet.borrowings", None),
                "payables": val("balance_sheet.payables", None),
                "current_year_pbt": net_pgbp if val("balance_sheet.total_assets", None) is not None else None,
                "total_liabilities_and_equity": val("balance_sheet.total_liabilities_and_equity", None),
            } if val("balance_sheet.total_assets", None) is not None else (prev_canon_payload.get("balance_sheet_financials") or {}),
            "house_property_details": {
                **(prev_canon_payload.get("house_property_details") or {}),
                "gross_rent": rent_rec if rent_rec > 0 else None,
                "municipal_tax_paid": muni_tax_val,
                "net_annual_value_before_std_ded": nav_before_30pct if rent_rec > 0 else None,
                "net_hp_income": net_hp if (rent_rec > 0 or hp_props_c) else None,
                "properties": hp_props_c,
            },
            "capital_gains": {
                "stcg_111a": stcg_111a,
                "stcg_slab": float(cg_det_r.get("stcg_slab") or 0.0) if cg_det_r else 0.0,
                "ltcg_112a": ltcg_112a,
                "ltcg_112": ltcg_112,
                "total_capital_gains": total_cg,
                "ltcg_112a_sale_consideration": cg_det_r.get("ltcg_112a_sale_consideration") if cg_det_r else None,
                "ltcg_112a_cost": cg_det_r.get("ltcg_112a_cost") if cg_det_r else None,
                "scrips_112a": scrips_112a_c,
                "brought_forward_losses": bf_losses_c,
            },
            "foreign_assets": fa_c,
            "assets_and_liabilities": al_c,
            "depreciation_blocks": dep_blks_c,
            "business_adjustments_oi": biz_oi_c,
            "tax_audit_44ab": audit_44ab_c,
            "gst_reconciliation": gst_rec_c,
            "classified_non_revenue_items": {
                **(prev_canon_payload.get("classified_non_revenue_items") or {}),
                "loan_receipt_excluded_from_income": val("other_sources.loan_receipt_excluded", None),
                "family_transfer_separate": val("other_sources.family_transfer_separate", None),
                "fd_principal_transfer_non_income": val("other_sources.fd_principal_excluded", None),
            },
            "financial_validation": prev_canon_payload.get("financial_validation") or {},
            "source_documents": prev_canon_payload.get("source_documents") or [],
            "income_summary": {
                "income_salaries": gross_sal_total,
                "salary_17_1": sal_17_1,
                "perquisites_17_2": perq_17_2,
                "exemptions_us_10": ex_10,
                "standard_deduction": std_ded,
                "professional_tax": prof_tax,
                "net_salary": net_sal,
                "income_house_property": net_hp,
                "gross_rent_received": rent_rec,
                "municipal_tax_paid": muni_tax_val,
                "home_loan_interest_24b": loan_int,
                "income_pgbp": net_pgbp,
                "gross_turnover": gross_to,
                "total_expenses": total_biz_exp,
                "digital_receipts": dig_rc,
                "cash_receipts": cash_rc,
                "stcg_111a": stcg_111a,
                "ltcg_112a": ltcg_112a,
                "ltcg_112": ltcg_112,
                "total_capital_gains": total_cg,
                "savings_interest": sav_int,
                "fd_interest": fd_int,
                "dividend_income": div_inc,
                "total_other_sources": total_os,
                "gross_total_income": corp_gti if is_company else round(chosen_calc.gross_total_income, 2),
            },
            "deductions_summary": ded_model.model_dump(),
            "taxes_paid": {
                "tds_salary_192": tds_sal,
                "tds_non_salary": tds_non_sal,
                "tcs_credits": tcs_val,
                "advance_tax": adv_tax,
                "self_assessment_tax": self_tax,
                "total_taxes_paid": total_taxes_paid,
                "tds_entries": existing_tds_entries if 'existing_tds_entries' in locals() else [],
            },
            "bank_details": {
                "bank_name": val("bank_details.bank_name", "") or "",
                "ifsc_code": val("bank_details.ifsc_code", "") or "",
                "account_number": val("bank_details.account_number", "") or "",
                "account_type": val("bank_details.account_type", "SAVINGS") or "SAVINGS",
            },
            "verification": {
                "capacity": val("verification.capacity", "Managing Director" if is_company else "Self") or ("Managing Director" if is_company else "Self"),
                "place": val("verification.place", "India") or "India",
            },
            "disclosures": {
                "is_director": bool(val("disclosures.is_director", False)),
                "holds_unlisted_equity": bool(val("disclosures.holds_unlisted_equity", False)),
                "has_foreign_assets": bool(val("disclosures.has_foreign_assets", False)),
            },
            "tax_computation": (
                {
                    "recommended_regime": chosen_reg_value,
                    "is_corporate_preview": True,
                    "tax_liability_note": "Pending corporate statutory tax adjustments (Sec 32 depreciation, Sec 115BAA/115JB MAT) and CA review; individual slab rates are not applicable to Companies.",
                    "tax_savings": 0.0,
                    "new_regime": None,
                    "old_regime": None,
                    "ca_review_status": review_status,
                    "is_ca_approved": is_approved,
                    "ca_approver": comp_obj.ca_approver if comp_obj else None,
                    "ca_approval_timestamp": comp_obj.approved_at.isoformat() if (comp_obj and comp_obj.approved_at) else None,
                    "verification_hash": comp_obj.ca_sign_off_hash if comp_obj else None,
                    "selected_itr_form": selected_form,
                }
                if is_company
                else {
                    "recommended_regime": chosen_reg_value,
                    "is_corporate_preview": False,
                    "tax_savings": comp_res.tax_savings,
                    "new_regime": comp_res.new_regime.model_dump(),
                    "old_regime": comp_res.old_regime.model_dump(),
                    "ca_review_status": review_status,
                    "is_ca_approved": is_approved,
                    "ca_approver": comp_obj.ca_approver if comp_obj else None,
                    "ca_approval_timestamp": comp_obj.approved_at.isoformat() if (comp_obj and comp_obj.approved_at) else None,
                    "verification_hash": comp_obj.ca_sign_off_hash if comp_obj else None,
                    "selected_itr_form": selected_form,
                }
            ),
            "itr_eligibility": {
                "recommended_form": itr_eval.recommended_form,
                "form_code": itr_eval.form_code,
                "ineligible_forms": [i.model_dump() for i in itr_eval.ineligible_forms],
                "ca_review_flags": itr_eval.ca_review_flags,
            },
            "entity_inputs": prev_canon_payload.get("entity_inputs") or {},
            "vda_transactions": prev_canon_payload.get("vda_transactions") or [],
            "sec_115ad_details": prev_canon_payload.get("sec_115ad_details") or {},
            "manufacturing_account": prev_canon_payload.get("manufacturing_account") or {},
        }

        old_hash = canonical_case.snapshot_hash
        old_form = canonical_case.selected_itr_form
        # Hash ONLY tax-bearing & identity/bank/form contents — never approval signature metadata,
        # so granting/recording Partner approval cannot alter the canonical content hash itself.
        hash_basis = {
            "client_pan": canonical_case.client_pan,
            "assessment_year": norm_ay,
            "statutory_version_id": law.statutory_version_id,
            "selected_itr_form": selected_form,
            "recommended_regime": chosen_reg_value,
            "personal_info": snapshot_payload["personal_info"],
            "residential_status": snapshot_payload["residential_status"],
            "business_financials": snapshot_payload["business_financials"],
            "balance_sheet_financials": snapshot_payload["balance_sheet_financials"],
            "income_summary": snapshot_payload["income_summary"],
            "deductions_summary": snapshot_payload["deductions_summary"],
            "taxes_paid": snapshot_payload["taxes_paid"],
            "bank_details": snapshot_payload["bank_details"],
            "verification": snapshot_payload["verification"],
            "disclosures": snapshot_payload["disclosures"],
            "new_regime": snapshot_payload["tax_computation"]["new_regime"],
            "old_regime": snapshot_payload["tax_computation"]["old_regime"],
        }
        snap_hash = hashlib.sha256(_json_dumps(hash_basis).encode("utf-8")).hexdigest()[:32]
        canonical_case.snapshot_version = next_version
        canonical_case.snapshot_hash = snap_hash
        canonical_case.selected_itr_form = selected_form
        canonical_case.recommended_regime = chosen_reg_value
        canonical_case.canonical_payload_json = json.dumps(snapshot_payload)
        canonical_case.updated_by = actor_name
        canonical_case.updated_at = datetime.now(timezone.utc)

        # Phase 3 Governance Hook: automatically invalidate active approvals if canonical data or form changed
        if (old_hash and old_hash != snap_hash) or (old_form and old_form != selected_form):
            from .filing_lifecycle import invalidate_active_approvals_if_drifted

            inv_reason = (
                f"ITR form switched ({old_form} -> {selected_form})"
                if (old_form and old_form != selected_form)
                else f"Canonical tax data changed (snapshot v{next_version}, hash {snap_hash[:10]}...)"
            )
            invalidated = invalidate_active_approvals_if_drifted(
                db=db,
                canon=canonical_case,
                actor_id="system-recompute",
                actor_name=actor_name,
                actor_role=actor_role,
                reason=f"{inv_reason}; previous validation/Partner approval invalidated.",
            )
            if invalidated:
                snapshot_payload["tax_computation"]["is_ca_approved"] = False
                snapshot_payload["tax_computation"]["ca_review_status"] = "PENDING_CA_REVIEW"
                canonical_case.canonical_payload_json = json.dumps(snapshot_payload)
                if comp_obj:
                    comp_obj.is_ca_approved = False
                    comp_obj.ca_review_status = "PENDING_CA_REVIEW"

        # Keep DBTaxComputation synchronized so Export/Portal/Filing consume exact same figures
        gti_sync = corp_gti if is_company else round(chosen_calc.gross_total_income, 2)
        old_tax_sync = 0.0 if is_company else round(comp_res.old_regime.total_tax_liability, 2)
        new_tax_sync = 0.0 if is_company else round(comp_res.new_regime.total_tax_liability, 2)
        refund_sync = 0.0 if is_company else round(chosen_calc.refund_amount, 2)
        payable_sync = 0.0 if is_company else round(chosen_calc.tax_due_amount, 2)
        comp_details_payload = {
            "income_summary": snapshot_payload["income_summary"],
            "deductions_summary": snapshot_payload["deductions_summary"],
            "taxes_paid": snapshot_payload["taxes_paid"],
            "business_financials": snapshot_payload["business_financials"],
            "balance_sheet_financials": snapshot_payload["balance_sheet_financials"],
            "is_corporate_preview": is_company,
            "new_regime": None if is_company else comp_res.new_regime.model_dump(),
            "old_regime": None if is_company else comp_res.old_regime.model_dump(),
            "canonical_snapshot_version": next_version,
            "canonical_snapshot_hash": snap_hash,
        }
        if comp_obj:
            comp_obj.ay = norm_ay
            comp_obj.selected_itr_form = selected_form
            comp_obj.gross_total_income = gti_sync
            comp_obj.old_regime_tax = old_tax_sync
            comp_obj.new_regime_tax = new_tax_sync
            comp_obj.recommended_regime = chosen_reg_value
            comp_obj.tds_credits = round(total_taxes_paid, 2)
            comp_obj.refund_due = refund_sync
            comp_obj.balance_payable = payable_sync
            comp_obj.computation_json = json.dumps(comp_details_payload)
        else:
            repo.save_tax_computation(
                pan=canonical_case.client_pan,
                computation_data={
                    "firm_id": canonical_case.firm_id,
                    "client_id": canonical_case.client_id,
                    "case_id": canonical_case.case_id,
                    "ay": norm_ay,
                    "gross_total_income": gti_sync,
                    "old_regime_tax": old_tax_sync,
                    "new_regime_tax": new_tax_sync,
                    "recommended_regime": chosen_reg_value,
                    "tds_credits": round(total_taxes_paid, 2),
                    "refund_due": refund_sync,
                    "balance_payable": payable_sync,
                    "selected_itr_form": selected_form,
                    "details": comp_details_payload,
                },
            )

        db.commit()
        db.refresh(canonical_case)
        return canonical_case

    @classmethod
    def apply_ca_field_action(
        cls,
        db: Session,
        firm_id: str,
        case_id: str,
        field_path: str,
        action: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
        corrected_value: Any = None,
        reason: Optional[str] = None,
    ) -> DBCanonicalTaxCase:
        canon = cls.ensure_and_sync_canonical_case(
            db=db,
            firm_id=firm_id,
            client_id="",  # lookup directly by case_id below
            case_id=case_id,
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            force_refresh_sources=False,
        )
        if canon.filing_status in (
            "EXTERNALLY_SUBMITTED",
            "AWAITING_VERIFICATION",
            "VERIFIED_ON_TIME",
            "VERIFIED_LATE",
            "VERIFICATION_OVERDUE",
            "CONDONATION_PENDING",
        ):
            raise ValueError(
                f"Filing lifecycle is locked in '{canon.filing_status}'. Cannot modify canonical fields after external portal submission."
            )
        entry = (
            db.query(DBCanonicalFieldEntry)
            .filter(
                DBCanonicalFieldEntry.canonical_case_id == canon.id,
                DBCanonicalFieldEntry.field_path == field_path,
            )
            .first()
        )
        if not entry:
            raise ValueError(f"Canonical field '{field_path}' not found for case '{case_id}'.")

        act_upper = action.strip().upper()
        prev_eff = _json_loads(entry.effective_value_json)

        if act_upper == "CORRECT":
            clean_reason = (reason or "").strip()
            if len(clean_reason) < 3:
                raise ValueError("Mandatory CA correction reason (min 3 characters) is required.")
            parsed_val = corrected_value
            if entry.value_type == "currency" and parsed_val is not None:
                parsed_val = round(_to_float(parsed_val), 2)
            now_dt = datetime.now(timezone.utc)
            entry.corrected_value_json = _json_dumps(parsed_val)
            entry.effective_value_json = _json_dumps(parsed_val)
            entry.field_status = "CA_CORRECTED"
            entry.corrected_by = actor_name
            entry.corrected_by_role = actor_role
            entry.correction_reason = clean_reason
            entry.corrected_at = now_dt
            entry.verified_by = actor_name
            entry.verified_at = now_dt

            # Mirror profile/bank changes back to client master so zero split-brain
            cls._sync_profile_field_if_applicable(db, canon, field_path, parsed_val)

            db.add(
                DBCanonicalFieldAudit(
                    id=f"cfa-{uuid.uuid4().hex[:10]}",
                    firm_id=canon.firm_id,
                    client_id=canon.client_id,
                    case_id=canon.case_id,
                    canonical_case_id=canon.id,
                    field_path=field_path,
                    action="CA_CORRECTED",
                    previous_value_json=_json_dumps(prev_eff),
                    new_value_json=_json_dumps(parsed_val),
                    actor_id=actor_id,
                    actor_name=actor_name,
                    actor_role=actor_role,
                    reason=clean_reason,
                    source_document_id=entry.source_document_id,
                    source_page_number=entry.source_page_number,
                )
            )
            TaxpayerRepository(db).add_audit_log(
                firm_id=canon.firm_id,
                case_id=canon.case_id,
                actor=f"{actor_name} ({actor_role})",
                action="CANONICAL_FIELD_CORRECTED",
                pan=canon.client_pan,
                details=f"CA corrected '{field_path}' from {prev_eff} -> {parsed_val}. Original preserved: {_json_loads(entry.original_value_json)}. Reason: {clean_reason}",
                category="ITR Workbench",
            )
        elif act_upper == "VERIFY":
            now_dt = datetime.now(timezone.utc)
            entry.verified_by = actor_name
            entry.verified_at = now_dt
            if entry.field_status in ("REQUIRES_REVIEW", "MISSING") and _is_present(prev_eff, entry.value_type):
                entry.field_status = "AUTO_POPULATED"
            db.add(
                DBCanonicalFieldAudit(
                    id=f"cfa-{uuid.uuid4().hex[:10]}",
                    firm_id=canon.firm_id,
                    client_id=canon.client_id,
                    case_id=canon.case_id,
                    canonical_case_id=canon.id,
                    field_path=field_path,
                    action="CA_VERIFIED",
                    previous_value_json=_json_dumps(prev_eff),
                    new_value_json=_json_dumps(prev_eff),
                    actor_id=actor_id,
                    actor_name=actor_name,
                    actor_role=actor_role,
                    reason=reason or "Verified against source document in ITR Workbench.",
                    source_document_id=entry.source_document_id,
                    source_page_number=entry.source_page_number,
                )
            )
        else:
            raise ValueError(f"Unsupported action '{action}'. Use CORRECT or VERIFY.")

        db.flush()
        return cls.recompute_canonical_case(
            db=db,
            canonical_case=canon,
            actor_name=actor_name,
            actor_role=actor_role,
            bump_version=True,
        )

    @classmethod
    def _sync_profile_field_if_applicable(cls, db: Session, canon: DBCanonicalTaxCase, field_path: str, val: Any) -> None:
        client = (
            db.query(DBClientProfile)
            .filter(DBClientProfile.id == canon.client_id, DBClientProfile.firm_id == canon.firm_id)
            .first()
        )
        if not client:
            return
        mapping = {
            "personal_info.email": "email",
            "personal_info.mobile": "mobile",
            "personal_info.dob_or_doi": "dob_or_doi",
            "personal_info.father_name": "father_name",
            "personal_info.address_line": "address_line",
            "personal_info.city": "city",
            "personal_info.state_code": "state_code",
            "personal_info.pin_code": "pin_code",
            "bank_details.bank_name": "bank_name",
            "bank_details.ifsc_code": "bank_ifsc",
            "bank_details.account_number": "bank_account_no",
            "bank_details.account_type": "bank_account_type",
        }
        col = mapping.get(field_path)
        if col:
            setattr(client, col, str(val).strip() if val is not None else None)
            client.updated_at = datetime.now(timezone.utc)

    @classmethod
    def apply_client_clarification_or_confirmation(
        cls,
        db: Session,
        firm_id: str,
        case_id: str,
        field_path: str,
        submitted_value: Any,
        actor_id: str,
        actor_name: str,
        action_name: str = "CLIENT_CONFIRMED",
        reason: Optional[str] = None,
    ) -> DBCanonicalTaxCase:
        canon = cls.ensure_and_sync_canonical_case(
            db=db, firm_id=firm_id, client_id="", case_id=case_id, force_refresh_sources=False
        )
        if canon.filing_status in (
            "EXTERNALLY_SUBMITTED",
            "AWAITING_VERIFICATION",
            "VERIFIED_ON_TIME",
            "VERIFIED_LATE",
            "VERIFICATION_OVERDUE",
            "CONDONATION_PENDING",
        ):
            raise ValueError(
                f"Return is already in '{canon.filing_status}' status and locked against client portal edits."
            )
        entry = (
            db.query(DBCanonicalFieldEntry)
            .filter(DBCanonicalFieldEntry.canonical_case_id == canon.id, DBCanonicalFieldEntry.field_path == field_path)
            .first()
        )
        if not entry:
            raise ValueError(f"Field '{field_path}' not found in canonical case.")

        prev_eff = _json_loads(entry.effective_value_json)
        parsed_val = submitted_value
        if entry.value_type == "currency" and parsed_val is not None:
            parsed_val = round(_to_float(parsed_val), 2)
        now_dt = datetime.now(timezone.utc)
        entry.effective_value_json = _json_dumps(parsed_val)
        if _json_loads(entry.original_value_json) is None:
            entry.original_value_json = _json_dumps(parsed_val)
        entry.field_status = "CLIENT_CONFIRMED"
        entry.client_confirmed_by = actor_name
        entry.client_confirmed_at = now_dt
        cls._sync_profile_field_if_applicable(db, canon, field_path, parsed_val)

        db.add(
            DBCanonicalFieldAudit(
                id=f"cfa-{uuid.uuid4().hex[:10]}",
                firm_id=canon.firm_id,
                client_id=canon.client_id,
                case_id=canon.case_id,
                canonical_case_id=canon.id,
                field_path=field_path,
                action=action_name,
                previous_value_json=_json_dumps(prev_eff),
                new_value_json=_json_dumps(parsed_val),
                actor_id=actor_id,
                actor_name=actor_name,
                actor_role="CLIENT",
                reason=reason or "Confirmed by Taxpayer via Client Portal",
            )
        )
        db.flush()
        return cls.recompute_canonical_case(
            db=db, canonical_case=canon, actor_name=actor_name, actor_role="CLIENT", bump_version=True
        )

    @classmethod
    def compile_workbench_view(
        cls,
        db: Session,
        firm_id: str,
        client_id: str,
        case_id: Optional[str] = None,
        itr_form_override: Optional[str] = None,
    ) -> ITRWorkbenchResponse:
        tax_case = cls.resolve_tax_case(db, firm_id=firm_id, client_id=client_id, case_id=case_id)
        if not tax_case:
            raise ValueError(f"Tax case not found for client '{client_id}'.")

        canon = (
            db.query(DBCanonicalTaxCase)
            .filter(DBCanonicalTaxCase.case_id == tax_case.id, DBCanonicalTaxCase.firm_id == firm_id)
            .first()
        )
        if not canon:
            canon = cls.ensure_and_sync_canonical_case(
                db=db, firm_id=firm_id, client_id=tax_case.client_id, case_id=tax_case.id
            )

        payload = _json_loads(canon.canonical_payload_json, {}) or {}
        effective_form = itr_form_override or canon.selected_itr_form or payload.get("selected_itr_form") or "ITR-1 (Sahaj)"
        spec = ITRScheduleRegistry.get_schema_spec(effective_form, canon.tax_year)
        schedule_defs = ITRScheduleRegistry.get_schedules_for_form(effective_form, canon.tax_year)

        entries = {
            e.field_path: e
            for e in db.query(DBCanonicalFieldEntry)
            .filter(DBCanonicalFieldEntry.canonical_case_id == canon.id)
            .all()
        }
        clarifs = (
            db.query(DBClientClarification)
            .filter(DBClientClarification.case_id == canon.case_id, DBClientClarification.firm_id == firm_id)
            .order_by(DBClientClarification.requested_at.desc())
            .all()
        )
        audits = (
            db.query(DBCanonicalFieldAudit)
            .filter(DBCanonicalFieldAudit.canonical_case_id == canon.id)
            .order_by(DBCanonicalFieldAudit.created_at.desc())
            .limit(30)
            .all()
        )

        client = (
            db.query(DBClientProfile)
            .filter(DBClientProfile.id == canon.client_id, DBClientProfile.firm_id == firm_id)
            .first()
        )
        allow_synthetic_demo = bool(client and getattr(client, "is_synthetic_demo", False))
        schema_meta = OfficialSchemaRegistry.get_schema_metadata(effective_form, canon.tax_year)
        base_form_code = normalize_itr_form_code(effective_form)
        is_itr6_preview = base_form_code == "ITR-6"

        _OFFICIAL_REF_LABEL = (
            f"CBDT {base_form_code} Validation Rules & Schema ({schema_meta.official_schema_version}, AY {canon.tax_year})"
            if not is_itr6_preview
            else f"Published CBDT {schema_meta.official_schema_version} (Preview Only — Corporate Statutory Compute Unsupported)"
        )
        _SCHEDULE_SECTION_REFS = {
            "PartA_GEN": "Part A — General Information",
            "FilingStatus": "Part A — Filing Status & Regime Option",
            "Schedule_S": "Schedule S — Details of Income from Salary",
            "Schedule_HP": "Schedule HP — Details of Income from House Property",
            "Schedule_BP": "Part A-P&L & Schedule BP — Business or Profession",
            "PartA_BS": "Part A-BS — Balance Sheet (Assets, Liabilities & Equity)",
            "ITR6_StatutoryPending": "ITR-6 Statutory Corporate Compute (Unsupported — Schedule DEP / MAT / 115BAA)",
            "Schedule_CG": "Schedule CG — Capital Gains",
            "Schedule_OS": "Schedule OS — Income from Other Sources",
            "Schedule_VIA": "Schedule VI-A — Chapter VI-A Deductions",
            "Schedule_TaxesPaid": "Schedule TDS / TCS / IT — Taxes Paid",
            "Schedule_FA_Disclosures": "Schedule FA / AL / Directorship Disclosures",
            "PartB_TI": "Part B-TI — Computation of Total Income",
            "PartB_TTI": "Part B-TTI — Computation of Tax Liability",
            "Schedule_Bank": "Schedule Bank Details (Refund Mandate)",
            "Verification": "Verification & Statutory Sign-Off",
        }
        _MANUAL_INPUT_PATHS = {
            "personal_info.dob_or_doi",
            "personal_info.father_name",
            "disclosures.is_director",
            "disclosures.holds_unlisted_equity",
            "disclosures.has_foreign_assets",
            "balance_sheet.fixed_assets",
            "balance_sheet.receivables",
            "balance_sheet.bank_balance",
            "balance_sheet.total_assets",
            "balance_sheet.share_capital",
            "balance_sheet.borrowings",
            "balance_sheet.payables",
            "balance_sheet.total_liabilities_and_equity",
            "verification.capacity",
            "verification.place",
        }
        _ITR6_UNSUPPORTED_TAX_FIELDS = {
            "tax_computation.chosen_regime",
            "tax_computation.chosen_total_deductions",
            "tax_computation.chosen_taxable_income",
            "tax_computation.chosen_basic_tax",
            "tax_computation.chosen_rebate_87a",
            "tax_computation.chosen_cess",
            "tax_computation.chosen_tax_liability",
            "tax_computation.net_tax_payable",
            "tax_computation.refund_due",
        }

        schedules_out: List[WorkbenchScheduleView] = []
        missing_prompts: List[Dict[str, Any]] = []
        all_validation_errors: List[str] = []

        total_fields = 0
        populated_fields = 0
        missing_count_total = 0
        review_count_total = 0
        manual_input_total = 0
        unsupported_total = 0
        not_applicable_total = 0

        _CALCULATED_FIELDS = {
            "salary.net_salary",
            "house_property.net_hp_income",
            "business_profession.net_pgbp_profit",
            "capital_gains.total_capital_gains",
            "other_sources.total_other_sources",
            "taxes_paid.total_taxes_paid",
        }

        for sdef in schedule_defs:
            fields_out: List[CanonicalFieldResponse] = []
            pop_cnt = 0
            miss_cnt = 0
            rev_cnt = 0
            corr_cnt = 0
            na_cnt = 0
            unsup_cnt = 0
            manual_cnt = 0
            sched_ref_section = _SCHEDULE_SECTION_REFS.get(sdef.schedule_id, sdef.title)

            for fmap in sdef.fields:
                total_fields += 1
                db_entry = entries.get(fmap.source_canonical_field)
                orig_v = _json_loads(db_entry.original_value_json) if db_entry else None
                corr_v = _json_loads(db_entry.corrected_value_json) if db_entry else None
                eff_v = _json_loads(db_entry.effective_value_json) if db_entry else None
                f_status = db_entry.field_status if db_entry else "MISSING"

                is_unsup = bool(
                    fmap.is_unsupported
                    or fmap.requirement == "UNSUPPORTED"
                    or (
                        is_itr6_preview
                        and fmap.source_canonical_field in _ITR6_UNSUPPORTED_TAX_FIELDS
                        and (eff_v is None or str(eff_v) == "PENDING_CA_CORPORATE_COMPUTATION")
                    )
                )
                val_err = (
                    None
                    if is_unsup
                    else ITRScheduleRegistry.validate_field_value(
                        fmap,
                        eff_v,
                        canon.tax_year,
                        allow_synthetic_demo=allow_synthetic_demo,
                    )
                )
                if val_err:
                    all_validation_errors.append(val_err)
                    if f_status != "CA_CORRECTED" and not _is_present(eff_v, fmap.value_type):
                        f_status = "MISSING"

                is_manual_req = bool(
                    getattr(fmap, "manual_input_required", False)
                    or fmap.source_canonical_field in _MANUAL_INPUT_PATHS
                )

                if is_unsup:
                    f_status = "REQUIRES_REVIEW"
                    prep_state = "UNSUPPORTED"
                    unsup_cnt += 1
                    unsupported_total += 1
                    rev_cnt += 1
                    review_count_total += 1
                elif f_status == "NOT_APPLICABLE":
                    prep_state = "NOT_APPLICABLE"
                    na_cnt += 1
                    not_applicable_total += 1
                elif f_status == "MISSING" or (eff_v is None and f_status not in ("NOT_APPLICABLE", "CA_CORRECTED")):
                    if is_manual_req:
                        prep_state = "MANUAL_INPUT_REQUIRED"
                        manual_cnt += 1
                        manual_input_total += 1
                    else:
                        prep_state = "MISSING"
                        miss_cnt += 1
                        missing_count_total += 1
                    if fmap.requirement == "MANDATORY" or is_manual_req or fmap.client_question_prompt:
                        missing_prompts.append(
                            {
                                "schedule_id": sdef.schedule_id,
                                "schedule_title": sdef.title,
                                "field_path": fmap.source_canonical_field,
                                "field_label": fmap.label,
                                "preparation_state": prep_state,
                                "question_prompt": fmap.client_question_prompt or (
                                    f"CA manual input required for {fmap.label}."
                                    if is_manual_req
                                    else f"Please provide {fmap.label}."
                                ),
                            }
                        )
                elif f_status == "REQUIRES_REVIEW":
                    prep_state = "NEEDS_REVIEW"
                    rev_cnt += 1
                    review_count_total += 1
                else:
                    pop_cnt += 1
                    populated_fields += 1
                    if f_status == "CA_CORRECTED":
                        corr_cnt += 1
                        prep_state = "CA_CONFIRMED"
                    elif f_status == "CLIENT_CONFIRMED" or (db_entry and db_entry.verified_by):
                        prep_state = "CA_CONFIRMED"
                    elif (
                        (fmap.transformation_rule and fmap.transformation_rule != "direct")
                        or fmap.source_canonical_field.startswith("tax_computation.")
                        or fmap.source_canonical_field in _CALCULATED_FIELDS
                        or (db_entry and db_entry.source_document_name in ("Deterministic Tax Engine", "Canonical Calculation Engine"))
                    ):
                        prep_state = "CALCULATED"
                    else:
                        prep_state = "EXTRACTED"

                fields_out.append(
                    CanonicalFieldResponse(
                        field_path=fmap.source_canonical_field,
                        section_key=db_entry.section_key if db_entry else sdef.schedule_id,
                        field_label=fmap.label,
                        schedule_id=sdef.schedule_id,
                        official_field_id=fmap.field_id,
                        official_field_number=fmap.official_field_number,
                        json_schema_path=fmap.json_schema_path,
                        official_reference_doc=fmap.official_reference_doc or _OFFICIAL_REF_LABEL,
                        official_reference_page=fmap.official_reference_page or sched_ref_section,
                        applicable_conditions=fmap.condition_note,
                        value_type=fmap.value_type,
                        original_value=orig_v,
                        corrected_value=corr_v,
                        effective_value=eff_v,
                        field_status=f_status,
                        preparation_state=prep_state,
                        requirement=fmap.requirement,
                        validation_rule=fmap.validation_rule,
                        validation_error=val_err,
                        source_document_id=db_entry.source_document_id if db_entry else None,
                        source_document_name=db_entry.source_document_name if db_entry else None,
                        source_page_number=db_entry.source_page_number if db_entry else None,
                        source_citation=_json_loads(db_entry.source_citation_json) if (db_entry and db_entry.source_citation_json) else None,
                        corrected_by=db_entry.corrected_by if db_entry else None,
                        corrected_by_role=db_entry.corrected_by_role if db_entry else None,
                        correction_reason=db_entry.correction_reason if db_entry else None,
                        corrected_at=db_entry.corrected_at.isoformat() if (db_entry and db_entry.corrected_at) else None,
                        verified_by=db_entry.verified_by if db_entry else None,
                        verified_at=db_entry.verified_at.isoformat() if (db_entry and db_entry.verified_at) else None,
                        client_confirmed_by=db_entry.client_confirmed_by if db_entry else None,
                        client_confirmed_at=db_entry.client_confirmed_at.isoformat() if (db_entry and db_entry.client_confirmed_at) else None,
                        client_question_prompt=fmap.client_question_prompt,
                    )
                )

            sched_applicable = max(0, len(fields_out) - na_cnt - unsup_cnt)
            sched_pct = round((pop_cnt / sched_applicable * 100.0), 1) if sched_applicable > 0 else 0.0
            schedules_out.append(
                WorkbenchScheduleView(
                    schedule_id=sdef.schedule_id,
                    title=sdef.title,
                    statutory_section=sdef.statutory_section,
                    populated_count=pop_cnt,
                    missing_count=miss_cnt,
                    review_count=rev_cnt,
                    corrected_count=corr_cnt,
                    not_applicable_count=na_cnt,
                    unsupported_count=unsup_cnt,
                    manual_input_count=manual_cnt,
                    applicable_count=sched_applicable,
                    completeness_pct=sched_pct,
                    official_reference_doc=_OFFICIAL_REF_LABEL,
                    official_reference_url=schema_meta.validation_rules_url or schema_meta.official_source_url,
                    official_reference_section=sched_ref_section,
                    fields=fields_out,
                )
            )

        tax_comp_block = payload.get("tax_computation") or {}
        applicable_fields_total = max(0, total_fields - not_applicable_total - unsupported_total)
        pct = round((populated_fields / applicable_fields_total * 100.0), 1) if applicable_fields_total > 0 else 0.0

        from .filing_lifecycle import FilingGovernanceLifecycleService

        gov_state = FilingGovernanceLifecycleService.get_governance_state(db, firm_id, canon.case_id)
        is_schema_verified_for_snapshot = bool(gov_state.get("official_schema_verified", False)) and (itr_form_override is None)

        return ITRWorkbenchResponse(
            canonical_case_id=canon.id,
            firm_id=canon.firm_id,
            client_id=canon.client_id,
            case_id=canon.case_id,
            client_pan=canon.client_pan,
            client_name=client.name if client else canon.client_pan,
            assessment_year=canon.tax_year,
            period_type=canon.period_type,
            statutory_version_id=canon.statutory_version_id,
            selected_itr_form=effective_form,
            recommended_itr_form=payload.get("recommended_itr_form") or effective_form,
            recommended_regime=canon.recommended_regime,
            official_schema_version=spec.official_schema_version,
            official_xsd_verified=is_schema_verified_for_snapshot,
            official_schema_verified=is_schema_verified_for_snapshot,
            official_cbdt_version=spec.official_cbdt_version,
            official_schema_sha256=spec.official_schema_sha256,
            official_validation_rules_url=schema_meta.validation_rules_url,
            official_source_url=schema_meta.official_source_url,
            schema_validation_note=spec.schema_validation_note,
            snapshot_version=canon.snapshot_version,
            snapshot_hash=canon.snapshot_hash or "",
            filing_status=gov_state.get("filing_status", "DRAFT"),
            filing_governance=gov_state,
            ca_review_status=tax_comp_block.get("ca_review_status") or tax_case.ca_review_status or "PENDING_CA_REVIEW",
            is_ca_approved=bool(gov_state.get("approval_valid")) or bool(tax_comp_block.get("is_ca_approved", False)),
            ca_approver=tax_comp_block.get("ca_approver"),
            completeness_pct=pct,
            total_fields=total_fields,
            applicable_fields=applicable_fields_total,
            populated_fields=populated_fields,
            missing_fields_count=missing_count_total,
            manual_input_required_count=manual_input_total,
            unsupported_fields_count=unsupported_total,
            not_applicable_fields_count=not_applicable_total,
            requires_review_count=review_count_total,
            validation_errors=all_validation_errors,
            schedules=schedules_out,
            missing_field_prompts=missing_prompts,
            clarifications=[
                ClientClarificationCAView(
                    id=c.id,
                    field_path=c.field_path,
                    question_title=c.question_title,
                    question_prompt=c.question_prompt,
                    status=c.status,
                    requested_by=c.requested_by,
                    requested_at=c.requested_at.isoformat() if c.requested_at else "",
                    client_response_text=c.client_response_text,
                    client_submitted_value=_json_loads(c.client_submitted_value_json),
                    responded_by=c.responded_by,
                    responded_at=c.responded_at.isoformat() if c.responded_at else None,
                    reviewed_by=c.reviewed_by,
                    reviewed_at=c.reviewed_at.isoformat() if c.reviewed_at else None,
                    ca_internal_notes=c.ca_internal_notes,
                )
                for c in clarifs
            ],
            computation_summary={
                "salary_net": float((payload.get("income_summary") or {}).get("income_salaries") or 0.0),
                "house_property_net": float((payload.get("income_summary") or {}).get("income_house_property") or 0.0),
                "business_net": float((payload.get("income_summary") or {}).get("income_pgbp") or 0.0),
                "capital_gains_total": float((payload.get("income_summary") or {}).get("total_capital_gains") or 0.0),
                "other_sources_total": float((payload.get("income_summary") or {}).get("total_other_sources") or 0.0),
                "gross_total_income": float((payload.get("income_summary") or {}).get("gross_total_income") or 0.0),
                "chapter_vi_a_total": float(
                    ((payload.get("deductions_summary") or {}).get("sec_80c") or 0.0)
                    + ((payload.get("deductions_summary") or {}).get("sec_80ccd_1b_nps") or 0.0)
                    + ((payload.get("deductions_summary") or {}).get("sec_80d_health") or 0.0)
                    + ((payload.get("deductions_summary") or {}).get("sec_80e_education_loan") or 0.0)
                    + ((payload.get("deductions_summary") or {}).get("sec_80g_donations") or 0.0)
                    + ((payload.get("deductions_summary") or {}).get("sec_80tta_ttb_interest") or 0.0)
                ),
                "total_taxes_paid": float((payload.get("taxes_paid") or {}).get("total_taxes_paid") or 0.0),
                "income_summary": payload.get("income_summary") or {},
                "deductions_summary": payload.get("deductions_summary") or {},
                "taxes_paid": payload.get("taxes_paid") or {},
                "business_financials": payload.get("business_financials") or {},
                "balance_sheet_financials": payload.get("balance_sheet_financials") or {},
                "house_property_details": payload.get("house_property_details") or {},
                "classified_non_revenue_items": payload.get("classified_non_revenue_items") or {},
                "financial_validation": payload.get("financial_validation") or {},
                **tax_comp_block,
            },
            canonical_payload=payload,
            recent_field_audits=[
                CanonicalAuditEventView(
                    id=a.id,
                    field_path=a.field_path,
                    action=a.action,
                    previous_value=_json_loads(a.previous_value_json),
                    new_value=_json_loads(a.new_value_json),
                    actor_name=a.actor_name,
                    actor_role=a.actor_role,
                    reason=a.reason,
                    source_document_id=a.source_document_id,
                    source_page_number=a.source_page_number,
                    created_at=a.created_at.isoformat() if a.created_at else "",
                )
                for a in audits
            ],
        )

    @classmethod
    def get_sanitized_clarifications_for_portal(
        cls, db: Session, firm_id: str, case_id: str
    ) -> List[ClientClarificationPortalView]:
        rows = (
            db.query(DBClientClarification)
            .filter(DBClientClarification.firm_id == firm_id, DBClientClarification.case_id == case_id)
            .order_by(DBClientClarification.requested_at.desc())
            .all()
        )
        return [
            ClientClarificationPortalView(
                id=r.id,
                field_path=r.field_path,
                question_title=r.question_title,
                question_prompt=r.question_prompt,
                status=r.status,
                requested_at=r.requested_at.isoformat() if r.requested_at else "",
                client_response_text=r.client_response_text,
                client_submitted_value=_json_loads(r.client_submitted_value_json),
                responded_at=r.responded_at.isoformat() if r.responded_at else None,
            )
            for r in rows
        ]
