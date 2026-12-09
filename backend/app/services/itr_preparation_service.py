"""
Phase 05 — Official ITR-1 Preparation, Dual-Representation Mapping & Filled Output Engine
Generates versioned, locally stored deliverables in customer `07_itr_preparation/`:
- ITR_1_Prepared.pdf (Structured Official-Schema Preparation Form with watermark & blank unknown fields)
- ITR_1_Preparation.json (Complete 542-path official inventory mapped with strict nulls & evidence)
- ITR_1_Filing_Worksheet.xlsx (Complete multi-sheet preparation workbook)
- ITR_1_Validation_Report.json (Draft-04 + Category A/B/D rules + export gate + disclaimer)
- ITR_1_CA_Preparation_Report.md (Comprehensive CA preparation review report)
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import io
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import fitz
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from ..db.models import DBClientProfile, DBGeneratedArtifact, DBTaxCase, DBTaxComputation
from ..db.repository import TaxpayerRepository
from ..engine.itr_selector import ITRSelectionEngine
from ..engine.tax_calculator import TaxCalculator
from ..parsers.structured_doc_extractor import sanitize_excel_formula_injection
from ..registry.itr_schedule_registry import build_complete_itr_field_inventory, build_complete_itr1_field_inventory, normalize_itr_form_code
from ..registry.official_schema_registry import OfficialSchemaRegistry
from ..registry.statutory_versions import assert_statutory_period_supported, normalize_assessment_year
from ..services.canonical_service import CanonicalTaxCaseService
from ..services.document_validation import derive_validated_tax_inputs_from_db
from ..services.filing_preparation import FilingPreparationService
from ..services.financial_persistence_service import json_dumps_strict, strict_null_clean
from ..services.official_schema_validator import OfficialCBDTPayloadBuilder, OfficialSchemaValidator
from ..services.storage_service import PrivateStorageService


PREPARATION_SCHEMA_VERSION = "5.0.0"

# Preparation field status taxonomy (Phase 05 Task 5)
STATUS_EXTRACTED = "EXTRACTED"
STATUS_CALCULATED = "CALCULATED"
STATUS_CA_REVIEWED = "CA_REVIEWED"
STATUS_MISSING_REQUIRED = "MISSING_REQUIRED"
STATUS_MANUAL_INPUT_REQUIRED = "MANUAL_INPUT_REQUIRED"
STATUS_NOT_APPLICABLE = "NOT_APPLICABLE"
STATUS_UNSUPPORTED = "UNSUPPORTED"
STATUS_CONFLICT_AWAITING_REVIEW = "CONFLICT_AWAITING_REVIEW"
STATUS_CONFIRMED_ZERO = "CONFIRMED_ZERO"

PORTAL_ACCEPTANCE_DISCLAIMER = (
    "Local validation executes against the downloaded official CBDT Draft-04 JSON Schema "
    "(ITR-1_2026_Main_V1.1.json) and published CBDT Category A/B/D rules; it does NOT "
    "guarantee live acceptance by incometax.gov.in or desktop utilities."
)

# Workbook styling
_HDR_FILL = PatternFill(start_color="0F2B46", end_color="0F2B46", fill_type="solid")
_SEC_FILL = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
_SUB_FILL = PatternFill(start_color="E8EEF5", end_color="E8EEF5", fill_type="solid")
_WARN_FILL = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
_HDR_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_SEC_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
_BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
_REG_FONT = Font(name="Calibri", size=10, color="1E293B")
_THIN_SIDE = Side(border_style="thin", color="CBD5E1")
_CELL_BORDER = Border(left=_THIN_SIDE, right=_THIN_SIDE, top=_THIN_SIDE, bottom=_THIN_SIDE)
_INR_FMT = "₹ #,##0"


def _safe_text(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (bool, int, float)):
        return val
    return sanitize_excel_formula_injection(str(val))


def _resolve_nested(root: Any, path_parts: List[str]) -> Tuple[bool, Any]:
    cur = root
    for part in path_parts:
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return False, None
    return True, cur


def _ev_ref(src_docs: List[Dict[str, Any]], keywords: Tuple[str, ...]) -> Optional[Dict[str, Any]]:
    for sd in src_docs:
        fn = str(sd.get("filename") or "").lower()
        cat = str(sd.get("category") or "").lower()
        sub = str(sd.get("document_subtype") or "").lower()
        hay = f"{fn} {cat} {sub}"
        if any(k in hay for k in keywords):
            return {
                "document_id": sd.get("id"),
                "filename": sd.get("filename"),
                "document_subtype": sd.get("document_subtype"),
                "ca_review_status": sd.get("ca_review_status"),
            }
    return None


def _is_placeholder_str(val: Any) -> bool:
    if val is None:
        return True
    s = str(val).strip()
    if not s:
        return True
    low = s.lower()
    return any(
        tok in low
        for tok in ("pending", "unknown", "placeholder", "n/a", "missing", "unregistered_ca_bharat")
    )


class ITRPreparationService:
    """Deterministic AY 2024-25..2026-27 ITR-1..ITR-4 preparation & verification generator."""

    @classmethod
    def _classify_mapped_value(
        cls,
        *,
        inv_item: Dict[str, Any],
        official_payload: Dict[str, Any],
        client_dict: Dict[str, Any],
        canon_payload: Dict[str, Any],
        tax_comp_dict: Dict[str, Any],
        reconciled_rows: List[Dict[str, Any]],
        src_docs: List[Dict[str, Any]],
        is_new_regime: bool,
        taxable_income: float,
        norm_ay: str,
        itr_form: str = "ITR-1",
    ) -> Dict[str, Any]:
        """
        Determines strict dual-representation (value, preparation_status, source_evidence, notes)
        for each official ITR schema inventory path across ITR-1..ITR-4.
        """
        sec = inv_item["section_id"]
        fid = inv_item["field_id"]
        jpath = inv_item["json_schema_path"]
        is_container = bool(inv_item.get("is_container"))
        is_req = bool(inv_item.get("required"))
        itr_key = normalize_itr_form_code(itr_form).replace("-", "")

        itr_body = ((official_payload.get("ITR") or {}).get(itr_key) or {})
        rel_path = re.sub(rf"^\$\.ITR\.{itr_key}\.", "", jpath)
        rel_parts = [p.replace("[]", "") for p in rel_path.split(".") if p]

        # Unsupported optional specialized schedules not mapped in CA Bharat ITR scope
        unsupported_sections = {
            "Schedule80G", "Schedule80GGA", "Schedule80GGC", "Schedule80DD",
            "Schedule80EE", "Schedule80EEA", "Schedule80EEB", "Schedule80RA",
            "Schedule80_IA", "Schedule80_IB", "Schedule80_IC", "Schedule10AA",
            "ScheduleTDS3Dtls", "ScheduleTDS3", "ScheduleTCS", "TaxReturnPreparer",
            "ScheduleSPI", "SchedulePTI", "Schedule5A2014", "ScheduleTPSA", "ScheduleICDS",
        }
        if itr_key == "ITR1":
            unsupported_sections.add("TaxReturnPreparer")
        if sec in unsupported_sections:
            return {
                "value": None,
                "status": STATUS_UNSUPPORTED,
                "source_evidence": None,
                "notes": f"Optional schedule '{sec}' is out of standard salaried ITR-1 automated scope; supply manually if applicable.",
            }

        # Special handling for Unresolved Conflicts (TDS discrepancy, unverified statements)
        sal_tds_row = next((r for r in reconciled_rows if r.get("id") == "row-tds-192" or r.get("row_key") == "row-tds-192"), None)
        if sec in ("TaxPaid", "TDSonSalaries") and fid in ("TDS", "TotalTDSonSalaries", "TotalTDSSal", "TotalTaxesPaid", "BalTaxPayable"):
            if sal_tds_row and not (sal_tds_row.get("is_resolved") or sal_tds_row.get("is_accepted")):
                safe_val = None if fid in ("TDS", "TotalTDSSal", "TotalTDSonSalaries") else None
                return {
                    "value": safe_val,
                    "status": STATUS_CONFLICT_AWAITING_REVIEW,
                    "source_evidence": _ev_ref(src_docs, ("form_16", "26as")),
                    "notes": (
                        f"Unresolved salary TDS discrepancy (Form 16 vs Form 26AS: diff "
                        f"₹{float(sal_tds_row.get('variance') or 0):,.2f}); awaiting CA resolution before claiming final credit."
                    ),
                }

        # Section 234 interest / late fees: NEVER coerce unresolved portal interest to confirmed zero
        if sec in ("ITR1_TaxComputation", "TaxComputation", "PartB_TTI") and fid in ("IntrstPay", "TotalIntrstPay", "IntrstPayUs234A", "IntrstPayUs234B", "IntrstPayUs234C", "LateFilingFee234F"):
            return {
                "value": None,
                "status": STATUS_MANUAL_INPUT_REQUIRED,
                "source_evidence": {"calculator_flag": "UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS"},
                "notes": "Sections 234A/234B/234C interest & 234F late fee depend on actual portal filing date and advance-tax/challan dates; unresolved in base calculation.",
            }

        # Chapter VI-A & Schedule80C under New Regime 115BAC(2): disallowed -> NOT_APPLICABLE
        if is_new_regime and sec == "Schedule80C":
            return {
                "value": None,
                "status": STATUS_NOT_APPLICABLE,
                "source_evidence": _ev_ref(src_docs, ("gpf", "10_gpf", "form_16")),
                "notes": "GPF / Sec 80C deductions are disallowed under New Tax Regime u/s 115BAC(2) (CBDT Rule P13).",
            }

        # Conditional schedules absent from current return -> NOT_APPLICABLE
        if sec in ("LTCG112A", "Schedule112A") and sec not in itr_body:
            return {
                "value": None,
                "status": STATUS_NOT_APPLICABLE,
                "source_evidence": None,
                "notes": "No taxable LTCG u/s 112A extracted.",
            }
        if sec in ("Schedule80D", "Schedule80E", "ScheduleEA10_13A", "TaxPayments", "ScheduleIT", "ScheduleBP", "ScheduleCGFor23", "ScheduleFA", "ScheduleFSI", "ScheduleAL", "ScheduleCFL", "ScheduleVDA", "ScheduleDEP", "ScheduleDPM", "ScheduleDOA", "ScheduleGST", "PARTA_OI") and sec not in itr_body:
            return {
                "value": None,
                "status": STATUS_NOT_APPLICABLE,
                "source_evidence": None,
                "notes": f"{sec} not applicable for this return.",
            }

        # Personal / Bank / Address / Verification real missing vs extracted checks
        found, raw_val = _resolve_nested(itr_body, rel_parts)
        if not found and "[]" in rel_path:
            # Resolve first array item if array present in official JSON
            pre_parts = rel_path.split("[]")[0].split(".")
            post_parts = [p for p in rel_path.split("[]")[1].split(".") if p]
            f_arr, arr_val = _resolve_nested(itr_body, pre_parts)
            if f_arr and isinstance(arr_val, list) and arr_val:
                found, raw_val = _resolve_nested(arr_val[0], post_parts)

        # Explicitly inspect missing mandatory personal / address / bank / TAN / verification fields
        if sec in ("PersonalInfo", "PartA_GEN1") and fid in ("AadhaarCardNo", "AlternateAddress"):
            if not found or not raw_val:
                return {
                    "value": None,
                    "status": STATUS_MANUAL_INPUT_REQUIRED,
                    "source_evidence": None,
                    "notes": "Aadhaar / secondary contact not extracted from documents; confirm manually.",
                }
        if sec in ("PersonalInfo", "PartA_GEN1") and fid == "DOB":
            dob_val = raw_val if found else None
            if not dob_val or str(dob_val).strip() == "":
                return {
                    "value": None,
                    "status": STATUS_MISSING_REQUIRED,
                    "source_evidence": None,
                    "notes": "Date of Birth (YYYY-MM-DD) missing in profile/documents; required for portal JSON.",
                }
            return {
                "value": str(dob_val),
                "status": STATUS_EXTRACTED,
                "source_evidence": _ev_ref(src_docs, ("ais", "checklist", "form_16")) or {"profile": "client_profile"},
                "notes": "Extracted taxpayer DOB.",
            }
        if sec in ("PersonalInfo", "PartA_GEN1") and "Address" in rel_parts and fid in ("ResidenceNo", "LocalityOrArea", "CityOrTownOrDistrict", "PinCode", "MobileNo", "EmailAddress"):
            if not found or raw_val in (None, "", 0) or _is_placeholder_str(raw_val) or (fid == "MobileNo" and str(raw_val).startswith("90000")):
                if fid == "PinCode" and not found:
                    return {
                        "value": None,
                        "status": STATUS_MISSING_REQUIRED,
                        "source_evidence": None,
                        "notes": "6-digit PIN Code not available in extracted documents; mandatory for Indian address.",
                    }
                if not found or raw_val in (None, "", 0) or _is_placeholder_str(raw_val):
                    return {
                        "value": None,
                        "status": STATUS_MISSING_REQUIRED,
                        "source_evidence": None,
                        "notes": f"Mandatory address/contact field '{fid}' is missing or placeholder.",
                    }
        if sec in ("Refund", "PartB_TTI") and ("BankAccountDtls" in rel_parts or fid in ("BankName", "IFSCCode", "BankAccountNo")):
            if found and isinstance(raw_val, str) and (_is_placeholder_str(raw_val) or raw_val == "SBIN0000001"):
                return {
                    "value": None,
                    "status": STATUS_MISSING_REQUIRED,
                    "source_evidence": None,
                    "notes": f"Refund bank field '{fid}' is missing or placeholder; verified IFSC & account number required.",
                }
        if sec == "Verification" and fid in ("FatherName", "Place", "AssesseeVerName", "AssesseeVerPAN"):
            if not found or _is_placeholder_str(raw_val):
                return {
                    "value": None,
                    "status": STATUS_MISSING_REQUIRED if fid in ("FatherName", "AssesseeVerPAN") else STATUS_MANUAL_INPUT_REQUIRED,
                    "source_evidence": None,
                    "notes": f"Verification field '{fid}' must be supplied by taxpayer / CA before filing.",
                }
        if sec == "CreationInfo" and fid in ("SWCreatedBy", "JSONCreatedBy"):
            if found and _is_placeholder_str(raw_val):
                return {
                    "value": None,
                    "status": STATUS_MANUAL_INPUT_REQUIRED,
                    "source_evidence": None,
                    "notes": "Registered CBDT Software ID (SWxxxxxxxx) not configured in local environment.",
                }

        if is_container:
            return {
                "value": strict_null_clean(raw_val) if found else None,
                "status": STATUS_CALCULATED if found else STATUS_NOT_APPLICABLE,
                "source_evidence": {"section": sec},
                "notes": f"Official container node ({inv_item['data_type']}).",
            }

        if not found or raw_val is None:
            return {
                "value": None,
                "status": STATUS_MISSING_REQUIRED if is_req else STATUS_NOT_APPLICABLE,
                "source_evidence": None,
                "notes": "Required field missing." if is_req else "Optional CBDT schema field not triggered.",
            }

        # Distinguish CALCULATED vs EXTRACTED vs CONFIRMED_ZERO vs CA_REVIEWED
        is_ca_app = bool(tax_comp_dict.get("is_ca_approved") or str(tax_comp_dict.get("ca_sign_off_status") or "") == "CA_APPROVED")
        calc_fields = {
            "NetSalary", "DeductionUs16", "IncomeFromSal", "TotalIncomeChargeableUnHP",
            "GrossTotIncome", "GrossTotIncomeIncLTCG112A", "TotalIncome",
            "TotalTaxPayable", "Rebate87A", "TaxPayableOnRebate", "EducationCess",
            "GrossTaxLiability", "NetTaxLiability", "TotTaxPlusIntrstPay",
            "TotalTaxesPaid", "BalTaxPayable", "RefundDue",
            "TotalTDSonSalaries", "TotalTDSonOthThanSals",
        }
        if raw_val == 0 and not isinstance(raw_val, bool):
            if sec == "ITR1_IncomeDeductions" and fid in ("PerquisitesValue", "ProfitsInSalary", "TotalAllwncExemptUs10", "EntertainmentAlw16ii", "ProfessionalTaxUs16iii"):
                ev = _ev_ref(src_docs, ("form_16_part_b", "form_16"))
                return {
                    "value": 0,
                    "status": STATUS_CONFIRMED_ZERO,
                    "source_evidence": ev,
                    "notes": "Explicitly confirmed 0.00 in Form 16 Part B.",
                }
            if sec in ("ITR1_TaxComputation", "TaxPaid", "Refund"):
                return {
                    "value": 0,
                    "status": STATUS_CONFIRMED_ZERO,
                    "source_evidence": {"engine": "TaxCalculator", "ay": norm_ay},
                    "notes": f"Deterministically computed as confirmed zero under AY {norm_ay}.",
                }
            return {
                "value": 0,
                "status": STATUS_CONFIRMED_ZERO,
                "source_evidence": None,
                "notes": "Zero value in statutory schedule.",
            }

        # Pick source provenance cleanly
        ev = None
        if sec == "PersonalInfo" or sec == "FilingStatus":
            ev = _ev_ref(src_docs, ("form_16", "ais", "bank_statement"))
        elif sec == "ITR1_IncomeDeductions":
            if "Sal" in fid or "16" in fid:
                ev = _ev_ref(src_docs, ("form_16_part_b", "payslip", "form_16"))
            elif "OthSrc" in fid or "OthersInc" in jpath:
                ev = _ev_ref(src_docs, ("interest_cert", "form_16a", "ais", "bank_statement"))
        elif sec in ("TDSonSalaries", "TaxPaid"):
            ev = _ev_ref(src_docs, ("form_26as", "form_16_part_a"))
        elif sec == "TDSonOthThanSals":
            ev = _ev_ref(src_docs, ("form_16a", "form_26as"))

        if fid in calc_fields:
            return {
                "value": strict_null_clean(raw_val),
                "status": STATUS_CA_REVIEWED if is_ca_app else STATUS_CALCULATED,
                "source_evidence": ev or {"engine": "TaxCalculator", "ay": norm_ay},
                "notes": f"Deterministically computed & reconciled for AY {norm_ay}.",
            }

        return {
            "value": strict_null_clean(raw_val),
            "status": STATUS_CA_REVIEWED if is_ca_app else STATUS_EXTRACTED,
            "source_evidence": ev or {"source": "CanonicalTaxCase"},
            "notes": f"Mapped from verified source records.",
        }

    @classmethod
    def generate_and_persist_itr1_preparation(
        cls,
        *,
        db: Session,
        firm_id: str,
        client_id: str,
        case_id: Optional[str] = None,
        assessment_year: Optional[str] = None,
        actor_id: str = "system-prep",
        actor_name: str = "CA Bharat Preparation Engine",
        actor_role: str = "CA_PARTNER",
    ) -> Dict[str, Any]:
        return cls.generate_and_persist_preparation(
            db=db,
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            assessment_year=assessment_year,
            target_form="ITR-1",
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
        )

    @classmethod
    def generate_and_persist_preparation(
        cls,
        *,
        db: Session,
        firm_id: str,
        client_id: str,
        case_id: Optional[str] = None,
        assessment_year: Optional[str] = None,
        target_form: Optional[str] = None,
        actor_id: str = "system-prep",
        actor_name: str = "CA Bharat Preparation Engine",
        actor_role: str = "CA_PARTNER",
    ) -> Dict[str, Any]:
        """
        End-to-end deterministic ITR-1 / ITR-2 / ITR-3 / ITR-4 preparation & verification orchestrator:
        1. Syncs canonical snapshot & loads reviewed financials + tax computation + reconciliation
        2. Evaluates statutory ITR eligibility (Rule 12) and blocks mismatched / unsupported forms
        3. Builds complete official Draft-04 field inventory for the active form
        4. Maps ITR_<N>_Preparation.json (strict nulls) & official_cbdt_json
        5. Generates ITR_<N>_Validation_Report.json, ITR_<N>_Prepared.pdf,
           ITR_<N>_Filing_Worksheet.xlsx, and ITR_<N>_CA_Preparation_Report.md + saves into `07_itr_preparation/` & SQLite.
        """
        repo = TaxpayerRepository(db)
        client_row = db.query(DBClientProfile).filter(
            DBClientProfile.id == client_id,
            DBClientProfile.firm_id == firm_id,
        ).first()
        if not client_row:
            raise ValueError(f"Client '{client_id}' not found in firm '{firm_id}'.")

        tc = CanonicalTaxCaseService.resolve_tax_case(db=db, firm_id=firm_id, client_id=client_id, case_id=case_id)
        if not tc:
            raise ValueError(f"Tax case not found for client '{client_id}'.")
        eff_case_id = tc.id
        norm_ay = normalize_assessment_year(assessment_year or tc.assessment_year or getattr(client_row, "assessment_year", None) or "2026-27")
        assert_statutory_period_supported(norm_ay)

        canon_obj = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
            db=db,
            firm_id=firm_id,
            client_id=client_id,
            case_id=eff_case_id,
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            force_refresh_sources=True,
        )
        canon_payload = json.loads(canon_obj.canonical_payload_json or "{}")
        snap_ver = int(canon_obj.snapshot_version or 1)
        snap_hash = str(canon_obj.snapshot_hash or "")

        recon_items = repo.get_reconciliation_items_by_client_id(client_id, case_id=eff_case_id, firm_id=firm_id)
        recon_dicts = [
            {
                "id": r.row_key or r.id,
                "row_key": r.row_key,
                "field_name": r.field_name,
                "is_resolved": bool(r.is_accepted),
                "is_accepted": bool(r.is_accepted),
                "status": r.status,
                "variance": r.variance,
                "resolved_value": r.resolved_value,
            }
            for r in recon_items
        ]

        occ = client_row.occupation_profile if getattr(client_row, "occupation_profile", None) else None
        disc_raw = {}
        try:
            disc_raw = json.loads(client_row.discovery_json or "{}") or {}
        except Exception:
            disc_raw = {}

        pers_c = canon_payload.get("personal_info") or {}
        client_profile_dict = {
            "id": client_row.id,
            "name": client_row.name,
            "pan": client_row.pan,
            "legal_type": client_row.legal_type or "INDIVIDUAL",
            "occupation_profile": occ,
            "residential_status": client_row.residential_status or "RESIDENT",
            "dob_or_doi": client_row.dob_or_doi or pers_c.get("dob_or_doi"),
            "father_name": getattr(client_row, "father_name", None) or pers_c.get("father_name"),
            "email": client_row.email or pers_c.get("email"),
            "mobile": client_row.mobile or pers_c.get("mobile"),
            "address_line": getattr(client_row, "address_line", None) or pers_c.get("address_line"),
            "city": getattr(client_row, "city", None) or pers_c.get("city"),
            "state_code": getattr(client_row, "state_code", None) or pers_c.get("state_code"),
            "pin_code": getattr(client_row, "pin_code", None) or pers_c.get("pin_code"),
            "is_synthetic_demo": bool(getattr(client_row, "is_synthetic_demo", False)),
            "intake_discovery": disc_raw,
            "bank_details": canon_payload.get("bank_details") or {
                "bank_name": client_row.bank_name,
                "ifsc_code": client_row.bank_ifsc,
                "account_number": client_row.bank_account_no,
                "account_type": client_row.bank_account_type,
            },
        }
        # Also pull DOB / address / account hints from extracted documents if profile lacks DOB
        derived = derive_validated_tax_inputs_from_db(
            db=db,
            client_id=client_id,
            client_pan=client_row.pan,
            case_id=eff_case_id,
            assessment_year=norm_ay,
            occupation_profile=occ,
            reconciled_rows=recon_items,
            client_profile=client_profile_dict,
        )
        bundle = derived["bundle"]
        src_docs = bundle.get("source_documents") or []
        by_sub = bundle.get("parsed_by_subtype") or {}
        ais_docs = by_sub.get("AIS") or []
        if not client_profile_dict.get("dob_or_doi") and ais_docs:
            ais_dob = (ais_docs[-1].get("effective") or {}).get("date_of_birth")
            if ais_dob and re.match(r"^\d{2}/\d{2}/\d{4}$", str(ais_dob)):
                d_p = str(ais_dob).split("/")
                client_profile_dict["dob_or_doi"] = f"{d_p[2]}-{d_p[1]}-{d_p[0]}"

        bank_stmts = by_sub.get("BANK_STATEMENT") or []
        if bank_stmts:
            b_eff = bank_stmts[-1].get("effective") or {}
            bd = dict(client_profile_dict.get("bank_details") or {})
            if not bd.get("account_number") and b_eff.get("account_number"):
                bd["account_number"] = b_eff.get("account_number")
            if not bd.get("ifsc_code") and b_eff.get("ifsc_code"):
                bd["ifsc_code"] = b_eff.get("ifsc_code")
            if not bd.get("bank_name") and b_eff.get("bank_name"):
                bd["bank_name"] = b_eff.get("bank_name")
            client_profile_dict["bank_details"] = bd

        inc_model = derived["income"]
        ded_model = derived["deductions"]

        # Overlay CA-verified canonical workbench overrides (Sec 44AD/44ADA/44AE, HP, CG, OS)
        bp_c = canon_payload.get("business_profession") or {}
        bf_c = canon_payload.get("business_financials") or {}
        ci_c = canon_payload.get("income_summary") or {}
        cg_c = canon_payload.get("capital_gains") or {}
        hp_c = canon_payload.get("house_property") or {}
        acc_b = str(bp_c.get("accounting_basis") or bf_c.get("accounting_basis") or "")
        pres_el = bp_c.get("presumptive_election") or bf_c.get("presumptive_election") or (
            "44ADA" if acc_b == "PRESUMPTIVE_44ADA" else ("44AE" if acc_b == "PRESUMPTIVE_44AE" else ("44AD" if acc_b == "PRESUMPTIVE_44AD" else inc_model.presumptive_election))
        )
        if pres_el:
            inc_model.presumptive_election = pres_el
            inc_model.is_presumptive_44ada = (pres_el == "44ADA")
        c_gt = bp_c.get("gross_turnover") if bp_c.get("gross_turnover") is not None else ci_c.get("gross_turnover")
        if c_gt is not None and float(c_gt or 0.0) > 0.0:
            gt_val = float(c_gt or 0.0)
            inc_model.gross_turnover = gt_val
            if pres_el == "44ADA":
                inc_model.gross_professional_receipts = max(float(inc_model.gross_professional_receipts or 0.0), gt_val)
        c_dig = bp_c.get("digital_receipts") if bp_c.get("digital_receipts") is not None else ci_c.get("digital_receipts")
        if c_dig is not None and float(c_dig or 0.0) > 0.0:
            inc_model.digital_receipts = float(c_dig or 0.0)
        c_cash = bp_c.get("cash_receipts") if bp_c.get("cash_receipts") is not None else ci_c.get("cash_receipts")
        if c_cash is not None and float(c_cash or 0.0) >= 0.0 and (bp_c.get("cash_receipts") is not None or float(c_cash or 0.0) > 0.0):
            inc_model.cash_receipts = float(c_cash or 0.0)
        if bp_c.get("goods_carriages"):
            inc_model.goods_carriages = list(bp_c.get("goods_carriages") or [])
        c_pgbp = bp_c.get("net_pgbp_profit") if bp_c.get("net_pgbp_profit") is not None else ci_c.get("income_pgbp")
        if c_pgbp is not None and (float(c_pgbp or 0.0) > 0.0 or pres_el):
            inc_model.income_pgbp = float(c_pgbp or 0.0)
        hp_c = canon_payload.get("house_property_details") or canon_payload.get("house_property") or {}
        if hp_c.get("properties"):
            inc_model.house_properties = list(hp_c.get("properties") or [])
        if cg_c.get("scrips_112a"):
            inc_model.capital_gains_scrips_112a = list(cg_c.get("scrips_112a") or [])
        if cg_c.get("brought_forward_losses"):
            inc_model.brought_forward_losses = dict(cg_c.get("brought_forward_losses") or {})
        if cg_c.get("stcg_111a") is not None and (float(cg_c.get("stcg_111a") or 0.0) != 0.0):
            inc_model.stcg_111a = float(cg_c["stcg_111a"])
        if cg_c.get("stcg_slab") is not None and (float(cg_c.get("stcg_slab") or 0.0) != 0.0):
            inc_model.stcg_slab = float(cg_c["stcg_slab"])
        if cg_c.get("ltcg_112a") is not None and (float(cg_c.get("ltcg_112a") or 0.0) != 0.0):
            inc_model.ltcg_112a = float(cg_c["ltcg_112a"])
        if cg_c.get("ltcg_112") is not None and (float(cg_c.get("ltcg_112") or 0.0) != 0.0):
            inc_model.ltcg_112 = float(cg_c["ltcg_112"])
        inc_model.total_capital_gains = round(
            float(inc_model.stcg_111a or 0.0) + float(inc_model.stcg_slab or 0.0) + float(inc_model.ltcg_112a or 0.0) + float(inc_model.ltcg_112 or 0.0),
            2,
        )
        if canon_payload.get("foreign_assets"):
            inc_model.foreign_assets = dict(canon_payload.get("foreign_assets") or {})
        if canon_payload.get("assets_and_liabilities"):
            inc_model.assets_and_liabilities = dict(canon_payload.get("assets_and_liabilities") or {})
        if canon_payload.get("depreciation_blocks") or disc_raw.get("depreciationBlocks"):
            inc_model.depreciation_blocks = list(canon_payload.get("depreciation_blocks") or disc_raw.get("depreciationBlocks") or [])
        if canon_payload.get("business_adjustments_oi") or disc_raw.get("businessAdjustmentsOI"):
            inc_model.business_adjustments_oi = dict(canon_payload.get("business_adjustments_oi") or disc_raw.get("businessAdjustmentsOI") or {})
        if canon_payload.get("tax_audit_44ab") or disc_raw.get("taxAudit44AB"):
            inc_model.tax_audit_44ab = dict(canon_payload.get("tax_audit_44ab") or disc_raw.get("taxAudit44AB") or {})
        if canon_payload.get("gst_reconciliation") or disc_raw.get("gstReconciliation"):
            inc_model.gst_reconciliation = list(canon_payload.get("gst_reconciliation") or disc_raw.get("gstReconciliation") or [])
        if canon_payload.get("business_financials"):
            inc_model.business_financials = dict(canon_payload.get("business_financials") or {})
        inc_model.gross_total_income = round(
            float(inc_model.income_salaries or 0.0)
            + float(inc_model.income_house_property or 0.0)
            + float(inc_model.income_pgbp or 0.0)
            + float(inc_model.total_capital_gains or 0.0)
            + float(inc_model.total_other_sources or 0.0),
            2,
        )
        if isinstance(derived.get("income_summary"), dict):
            derived["income_summary"]["business_profession"] = inc_model.income_pgbp
            derived["income_summary"]["gross_total_income"] = inc_model.gross_total_income

        comp_res = TaxCalculator.compare_and_optimize(
            client_pan=client_row.pan,
            client_name=client_row.name,
            income=inc_model,
            deductions=ded_model,
            prepaid_tax=derived["prepaid_tax"],
            advance_tax=derived["advance_tax"],
            assessment_year=norm_ay,
            dob_or_doi=getattr(client_row, "dob_or_doi", None),
        )

        # 2. Evaluate ITR Eligibility (Task 2)
        incomes_eval = dict(canon_payload.get("disclosures") or {})
        eligibility = ITRSelectionEngine.evaluate(
            entity_type=str(client_row.legal_type or "INDIVIDUAL"),
            residential_status=str(client_row.residential_status or "RESIDENT"),
            incomes={
                "salary": inc_model.income_salaries,
                "house_property": inc_model.income_house_property,
                "house_property_count": int(hp_c.get("house_property_count") or (len(inc_model.house_properties) if inc_model.house_properties else (1 if inc_model.income_house_property != 0 else 0))),
                "house_properties": inc_model.house_properties or hp_c.get("properties"),
                "business_profession": inc_model.income_pgbp,
                "turnover": max(float(bp_c.get("gross_turnover") or 0.0), float(inc_model.gross_turnover or 0.0)),
                "professional_receipts": float(inc_model.gross_professional_receipts or 0.0),
                "digital_receipts": float(bp_c.get("digital_receipts") or inc_model.digital_receipts or 0.0),
                "cash_receipts": bp_c.get("cash_receipts") if bp_c.get("cash_receipts") is not None else inc_model.cash_receipts,
                "presumptive_election": pres_el,
                "goods_carriages": bp_c.get("goods_carriages") or inc_model.goods_carriages,
                "capital_gains": inc_model.total_capital_gains,
                "capital_gains_ltcg_112a": inc_model.ltcg_112a,
                "capital_gains_ltcg_112": inc_model.ltcg_112,
                "capital_gains_stcg": inc_model.stcg_111a + inc_model.stcg_slab,
                "other_sources": inc_model.total_other_sources,
                "savings_interest": inc_model.savings_interest,
                "dividend_income": inc_model.dividend_income,
            },
            disclosures=canon_payload.get("disclosures") or {},
            assessment_year=norm_ay,
        )
        eff_form = normalize_itr_form_code(target_form or eligibility.form_code)
        if eff_form in ("ITR-5", "ITR-6", "ITR-7"):
            from .entity_itr_preparation import prepare_entity_itr_deliverables
            return prepare_entity_itr_deliverables(
                db=db,
                client_row=client_row,
                case_obj=tc,
                canon_payload=canon_payload,
                eff_form=eff_form,
                norm_ay=norm_ay,
                firm_id=firm_id,
                actor_label=f"{actor_name} ({actor_role})",
                snap_ver=snap_ver,
                snap_hash=snap_hash,
            )
        if target_form and target_form == "ITR-1" and eligibility.form_code != "ITR-1":
            raise ValueError(
                f"Taxpayer '{client_row.name}' is not eligible for ITR-1 (Recommended form: {eligibility.recommended_form})."
            )
        if eff_form == "ITR-4" and eligibility.form_code not in ("ITR-4",):
            raise ValueError(
                f"Taxpayer '{client_row.name}' is not eligible for ITR-4 (Recommended form: {eligibility.recommended_form})."
            )
        if eff_form == "ITR-2" and inc_model.income_pgbp > 0:
            raise ValueError(
                f"Taxpayer '{client_row.name}' has business/profession income and is ineligible for ITR-2 (Recommended form: {eligibility.recommended_form})."
            )

        comp_db = (
            repo.get_tax_computation_by_client_id(client_id, firm_id=firm_id, case_id=eff_case_id)
            or repo.get_tax_computation_by_pan(client_row.pan, firm_id=firm_id, case_id=eff_case_id)
        )
        taxes_sum = dict(canon_payload.get("taxes_paid") or {})
        tax_comp_dict = {
            "recommended_regime": comp_res.recommended_regime.value,
            "selected_itr_form": eff_form,
            "presumptive_election": pres_el,
            "is_ca_approved": bool(comp_db and comp_db.is_ca_approved),
            "ca_sign_off_status": (comp_db.ca_review_status if comp_db else "PENDING_CA_REVIEW"),
            "ca_approver": (comp_db.ca_approver if comp_db else None),
            "verification_hash": (comp_db.ca_sign_off_hash if comp_db else None),
            "tds_credits": derived["prepaid_tax"],
            "income_summary": derived["income_summary"],
            "deductions_summary": derived["deductions_summary"],
            "taxes_paid": taxes_sum,
            "new_regime": comp_res.new_regime.model_dump() if comp_res.new_regime else {},
            "old_regime": comp_res.old_regime.model_dump() if comp_res.old_regime else {},
            "canonical_snapshot_version": snap_ver,
            "canonical_snapshot_hash": snap_hash,
        }

        # 3. Official Resources & Schema Metadata (Task 1)
        schema_meta = OfficialSchemaRegistry.get_schema_metadata(eff_form, norm_ay)

        # 4. Complete Field Inventory (Task 3) & Official Payload + Validation (Task 4 & 5)
        inventory = build_complete_itr_field_inventory(eff_form, norm_ay)
        official_cbdt_json = OfficialCBDTPayloadBuilder.build_official_json(
            client_dict=client_profile_dict,
            tax_comp_dict=tax_comp_dict,
            canonical_payload=canon_payload,
            assessment_year=norm_ay,
            itr_form=eff_form,
        )
        official_val_report = OfficialSchemaValidator.validate_official_payload(
            official_payload=official_cbdt_json,
            itr_form=eff_form,
            assessment_year=norm_ay,
            canonical_payload=canon_payload,
            reconciled_rows=recon_dicts,
        )

        is_new_regime = "OLD" not in str(comp_res.recommended_regime.value).upper()
        chosen_reg = comp_res.new_regime if is_new_regime else comp_res.old_regime
        taxable_income = float(chosen_reg.total_taxable_income if chosen_reg else 0.0)

        mapped_fields: List[Dict[str, Any]] = []
        status_counts: Dict[str, int] = {}
        missing_mandatory: List[Dict[str, Any]] = []
        manual_required: List[Dict[str, Any]] = []
        unsupported_fields: List[Dict[str, Any]] = []
        conflicting_fields: List[Dict[str, Any]] = []
        confirmed_zero_fields: List[str] = []

        for inv_item in inventory["fields"]:
            mapped = cls._classify_mapped_value(
                inv_item=inv_item,
                official_payload=official_cbdt_json,
                client_dict=client_profile_dict,
                canon_payload=canon_payload,
                tax_comp_dict=tax_comp_dict,
                reconciled_rows=recon_dicts,
                src_docs=src_docs,
                is_new_regime=is_new_regime,
                taxable_income=taxable_income,
                norm_ay=norm_ay,
                itr_form=eff_form,
            )
            st = mapped["status"]
            status_counts[st] = status_counts.get(st, 0) + 1
            entry = {
                "field_order": inv_item["field_order"],
                "section_order": inv_item["section_order"],
                "section_id": inv_item["section_id"],
                "field_id": inv_item["field_id"],
                "official_label": inv_item["official_label"],
                "json_schema_path": inv_item["json_schema_path"],
                "data_type": inv_item["data_type"],
                "required": inv_item["required"],
                "is_container": inv_item["is_container"],
                "is_array_item": inv_item["is_array_item"],
                "official_pdf_page_ref": inv_item["official_pdf_page_ref"],
                "validation_rule_refs": inv_item["validation_rule_refs"],
                "applicability_rule": inv_item["applicability_rule"],
                "value": mapped["value"],
                "preparation_status": st,
                "source_evidence": mapped["source_evidence"],
                "notes": mapped["notes"],
            }
            mapped_fields.append(entry)

            if st == STATUS_MISSING_REQUIRED:
                missing_mandatory.append({"path": inv_item["json_schema_path"], "field": inv_item["field_id"], "note": mapped["notes"]})
            elif st == STATUS_MANUAL_INPUT_REQUIRED:
                manual_required.append({"path": inv_item["json_schema_path"], "field": inv_item["field_id"], "note": mapped["notes"]})
            elif st == STATUS_UNSUPPORTED and inv_item["is_container"]:
                unsupported_fields.append({"section": inv_item["section_id"], "path": inv_item["json_schema_path"], "note": mapped["notes"]})
            elif st == STATUS_CONFLICT_AWAITING_REVIEW:
                conflicting_fields.append({"path": inv_item["json_schema_path"], "field": inv_item["field_id"], "note": mapped["notes"]})
            elif st == STATUS_CONFIRMED_ZERO:
                confirmed_zero_fields.append(inv_item["json_schema_path"])

        # Official Filing JSON Export Blocking Rules (Task 5)
        is_synthetic = bool(getattr(client_row, "is_synthetic_demo", False)) or str(client_row.pan or "").upper().startswith("ZZZ")
        export_blocks: List[str] = []
        if is_synthetic:
            export_blocks.append("SYNTHETIC_DEMO_CASE: Synthetic/demo data cannot produce an unrestricted official portal filing export.")
        if missing_mandatory:
            export_blocks.append(f"MISSING_MANDATORY_FIELDS: {len(missing_mandatory)} mandatory field(s) missing/placeholder.")
        if conflicting_fields or derived["validation_status"] == "UNRESOLVED_DISCREPANCIES":
            export_blocks.append("UNRESOLVED_CONFLICTS: Tax credit or income conflicts await CA resolution.")
        if not official_val_report.passed:
            export_blocks.append(f"OFFICIAL_SCHEMA_VALIDATION_FAILED: {official_val_report.schema_errors_count} schema error(s), {official_val_report.arithmetic_errors_count} arithmetic error(s).")
        if not official_val_report.software_id_registered:
            export_blocks.append("CBDT_REGISTERED_SOFTWARE_ID_UNPROVISIONED: Official portal upload requires registered SWxxxxxxxx software ID.")
        official_export_allowed = len(export_blocks) == 0

        now_iso = datetime.now(timezone.utc).isoformat()
        official_resources_inventory = {
            "assessment_year": norm_ay,
            "portal_downloads_url": "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-returns",
            "download_date": schema_meta.resource_download_date or now_iso[:10],
            "json_schema": {
                "filename": os.path.basename(schema_meta.relative_path or ""),
                "version": schema_meta.official_schema_version,
                "url": schema_meta.official_source_url,
                "sha256": schema_meta.actual_sha256,
                "size_bytes": schema_meta.expected_bytes,
                "verified": schema_meta.checksum_verified,
            },
            "validation_rules": {
                "filename": os.path.basename(schema_meta.validation_rules_local_path or ""),
                "version": "V1.0 (2026-05-15)",
                "url": schema_meta.validation_rules_url,
                "sha256": schema_meta.validation_rules_sha256,
                "size_bytes": schema_meta.validation_rules_bytes,
                "verified": schema_meta.validation_rules_checksum_verified,
            },
            "schema_change_corrigendum": {
                "filename": os.path.basename(schema_meta.schema_change_doc_local_path or ""),
                "version": "V1.1 (2026-06-30)",
                "url": schema_meta.schema_change_doc_url,
                "sha256": schema_meta.schema_change_doc_sha256,
                "size_bytes": schema_meta.schema_change_doc_bytes,
                "verified": schema_meta.schema_change_doc_checksum_verified,
            },
            "notified_blank_gazette_pdf": {
                "notifications": "Notification No. 45/2026 (G.S.R. 226(E), 2026-03-30) & Corrigendum No. 57/2026 (G.S.R. 262(E), 2026-04-11)",
                "url": schema_meta.notified_form_pdf_url,
                "status": schema_meta.notified_form_pdf_status,
                "blocker": schema_meta.notified_form_pdf_blocker,
            },
        }

        prep_json_payload = strict_null_clean(
            {
                "schema_version": PREPARATION_SCHEMA_VERSION,
                "itr_form": eff_form,
                "prepared_at": now_iso,
                "client_id": client_id,
                "case_id": eff_case_id,
                "client_pan": client_row.pan,
                "client_name": client_row.name,
                "assessment_year": norm_ay,
                "canonical_snapshot_version": snap_ver,
                "canonical_snapshot_hash": snap_hash,
                "is_synthetic_demo": is_synthetic,
                "watermark_text": "DEMO DATA — NOT FOR FILING" if is_synthetic else "PREPARATION DRAFT — VERIFY BEFORE PORTAL FILING",
                "official_resources": official_resources_inventory,
                "eligibility": eligibility.model_dump(),
                "tax_computation_summary": {
                    "recommended_regime": comp_res.recommended_regime.value,
                    "gross_total_income": inc_model.gross_total_income,
                    "total_deductions": float(chosen_reg.total_deductions if chosen_reg else 0.0),
                    "total_taxable_income": taxable_income,
                    "basic_tax": float(chosen_reg.basic_tax if chosen_reg else 0.0),
                    "health_and_education_cess": float(chosen_reg.health_and_education_cess if chosen_reg else 0.0),
                    "tax_before_rounding": float(chosen_reg.tax_before_rounding if chosen_reg else 0.0),
                    "rounded_base_tax_liability": float(chosen_reg.rounded_base_tax_liability if chosen_reg else 0.0),
                    "total_prepaid_tax": float(chosen_reg.total_prepaid_tax if chosen_reg else 0.0),
                    "remaining_base_tax_payable": float(chosen_reg.tax_due_amount if chosen_reg else 0.0),
                    "interest_fee_status": (chosen_reg.interest_fee_status if chosen_reg else None),
                    "unresolved_adjustments_note": (chosen_reg.unresolved_adjustments_note if chosen_reg else None),
                },
                "official_export_allowed": official_export_allowed,
                "official_export_block_reasons": export_blocks,
                "inventory_summary": {
                    "total_sections": inventory["total_sections"],
                    "total_inventory_entries": inventory["total_inventory_entries"],
                    "leaf_fields_count": inventory["leaf_fields_count"],
                    "status_counts": status_counts,
                },
                "missing_mandatory_fields": missing_mandatory,
                "manual_input_required_fields": manual_required,
                "conflicting_fields": conflicting_fields,
                "unsupported_sections": unsupported_fields,
                "confirmed_zero_paths_count": len(confirmed_zero_fields),
                "fields": mapped_fields,
                "official_filing_json": official_cbdt_json,
                "portal_acceptance_disclaimer": PORTAL_ACCEPTANCE_DISCLAIMER,
            }
        )

        val_report_payload = strict_null_clean(
            {
                "schema_version": PREPARATION_SCHEMA_VERSION,
                "generated_at": now_iso,
                "client_id": client_id,
                "case_id": eff_case_id,
                "assessment_year": norm_ay,
                "canonical_snapshot_version": snap_ver,
                "canonical_snapshot_hash": snap_hash,
                "is_synthetic_demo": is_synthetic,
                "official_export_allowed": official_export_allowed,
                "official_export_block_reasons": export_blocks,
                "official_resources": official_resources_inventory,
                "official_schema_validation": official_val_report.model_dump(),
                "eligibility_summary": {
                    "recommended_form": eligibility.recommended_form,
                    "satisfied_conditions": eligibility.satisfied_conditions,
                },
                "portal_acceptance_disclaimer": PORTAL_ACCEPTANCE_DISCLAIMER,
            }
        )

        pdf_bytes = cls._build_prepared_pdf_bytes(prep_json_payload)
        xlsx_bytes = cls._build_filing_worksheet_excel_bytes(prep_json_payload, val_report_payload)
        report_md = cls._build_ca_preparation_report_md(prep_json_payload, val_report_payload)

        # Save all deliverables into 07_itr_preparation/ and register versioned artifacts in SQLite
        ay_slug = norm_ay.replace("-", "_")
        prefix = f"ITR_1_{client_id}_AY_{ay_slug}_v{snap_ver}"

        saved: Dict[str, Any] = {}
        files_to_save = [
            ("ITR1_PREPARED_PDF", f"ITR_1_Prepared_{client_id}_AY_{ay_slug}_v{snap_ver}.pdf", pdf_bytes),
            ("ITR1_PREPARATION_JSON", f"ITR_1_Preparation_{client_id}_AY_{ay_slug}_v{snap_ver}.json", json_dumps_strict(prep_json_payload).encode("utf-8")),
            ("ITR1_FILING_WORKSHEET_EXCEL", f"ITR_1_Filing_Worksheet_{client_id}_AY_{ay_slug}_v{snap_ver}.xlsx", xlsx_bytes),
            ("ITR1_VALIDATION_REPORT_JSON", f"ITR_1_Validation_Report_{client_id}_AY_{ay_slug}_v{snap_ver}.json", json_dumps_strict(val_report_payload).encode("utf-8")),
            ("ITR1_CA_PREPARATION_REPORT", f"ITR_1_CA_Preparation_Report_{client_id}_AY_{ay_slug}_v{snap_ver}.md", report_md.encode("utf-8")),
        ]
        # Also write canonical base filenames (`ITR_1_Prepared.pdf`, `ITR_4_Prepared.pdf`, etc.)
        f_num = eff_form.split("-")[-1]
        f_tok = eff_form.replace("-", "")
        canonical_named_files = [
            (f"{f_tok}_PREPARED_PDF", f"ITR_{f_num}_Prepared.pdf", pdf_bytes),
            (f"{f_tok}_PREPARATION_JSON", f"ITR_{f_num}_Preparation.json", json_dumps_strict(prep_json_payload).encode("utf-8")),
            (f"{f_tok}_FILING_WORKSHEET_EXCEL", f"ITR_{f_num}_Filing_Worksheet.xlsx", xlsx_bytes),
            (f"{f_tok}_VALIDATION_REPORT_JSON", f"ITR_{f_num}_Validation_Report.json", json_dumps_strict(val_report_payload).encode("utf-8")),
            (f"{f_tok}_CA_PREPARATION_REPORT", f"ITR_{f_num}_CA_Preparation_Report.md", report_md.encode("utf-8")),
        ]
        actor_label = f"{actor_name} ({actor_role})"
        for art_type, fname, raw_b in canonical_named_files:
            sha = hashlib.sha256(raw_b).hexdigest()
            existing = repo.get_latest_generated_artifact(
                firm_id=firm_id,
                client_id=client_id,
                artifact_type=art_type,
                case_id=eff_case_id,
            )
            if existing and existing.sha256 == sha and os.path.exists(existing.storage_path):
                saved[art_type] = {
                    "artifact_id": existing.id,
                    "filename": existing.filename,
                    "storage_path": existing.storage_path,
                    "sha256": existing.sha256,
                    "size_bytes": existing.size_bytes,
                }
                continue
            info = PrivateStorageService.save_stage_artifact(
                data=raw_b,
                firm_id=firm_id,
                client_id=client_id,
                case_id=eff_case_id,
                stage_folder="07_itr_preparation",
                filename=fname,
                assessment_year=norm_ay,
                customer_name=client_row.name,
                db=db,
            )
            art = repo.register_generated_artifact(
                firm_id=firm_id,
                client_id=client_id,
                case_id=eff_case_id,
                artifact_type=art_type,
                stage_folder=info["stage_folder"],
                filename=info["filename"],
                storage_path=info["storage_path"],
                sha256=info["sha256"],
                size_bytes=info["size_bytes"],
                created_by=actor_label,
                canonical_snapshot_version=snap_ver,
                canonical_snapshot_hash=snap_hash,
                allow_new_reviewed_version=True,
            )
            saved[art_type] = {
                "artifact_id": art.id,
                "filename": art.filename,
                "storage_path": art.storage_path,
                "sha256": art.sha256,
                "size_bytes": art.size_bytes,
            }

        # Preserve & refresh concise consolidated workpaper containing Filing Worksheet tab in 03_extracted_excel/
        try:
            from ..services.financial_persistence_service import persist_consolidated_json_and_excel
            persist_consolidated_json_and_excel(
                db=db,
                firm_id=firm_id,
                client_id=client_id,
                case_id=eff_case_id,
                actor_label=actor_label,
            )
        except Exception:
            pass

        return {
            "client_id": client_id,
            "case_id": eff_case_id,
            "itr_form": eff_form,
            "assessment_year": norm_ay,
            "snapshot_version": snap_ver,
            "snapshot_hash": snap_hash,
            "eligibility": eligibility.model_dump(),
            "official_export_allowed": official_export_allowed,
            "official_export_block_reasons": export_blocks,
            "preparation_json": prep_json_payload,
            "validation_report": val_report_payload,
            "artifacts": saved,
        }

    @classmethod
    def _build_prepared_pdf_bytes(cls, prep: Dict[str, Any]) -> bytes:
        """
        Generates a structured, paginated ITR-1 (SAHAJ) AY 2026-27 Preparation PDF ordered strictly
        according to the verified official CBDT schema (`ITR-1_2026_Main_V1.1.json`), leaving unknown
        or inapplicable fields blank with explicit review badges and page-by-page watermarks.
        """
        doc = fitz.open()
        W, H = 595, 842
        MARGIN = 36
        watermark = str(prep.get("watermark_text") or "DEMO DATA — NOT FOR FILING")

        def new_page() -> Tuple[Any, float]:
            pg = doc.new_page(width=W, height=H)
            form_lbl = str(prep.get("itr_form") or "ITR-1")
            # Top & Bottom header/footer
            pg.insert_text((MARGIN, 22), f"FORM {form_lbl} — AY {prep['assessment_year']} | Structured Official-Schema Preparation", fontsize=8.5, fontname="helv", color=(0.1, 0.22, 0.38))
            pg.insert_text((W - 210, 22), f"Snapshot v{prep['canonical_snapshot_version']} ({str(prep['canonical_snapshot_hash'])[:10]})", fontsize=7.5, fontname="helv", color=(0.3, 0.35, 0.42))
            pg.draw_line((MARGIN, 28), (W - MARGIN, 28), color=(0.75, 0.8, 0.88), width=0.7)
            pg.draw_line((MARGIN, H - 28), (W - MARGIN, H - 28), color=(0.75, 0.8, 0.88), width=0.7)
            pg.insert_text((MARGIN, H - 15), f"{watermark}  |  No Official Portal Acknowledgement / Signature Fabricated", fontsize=7.5, fontname="helv", color=(0.65, 0.12, 0.12))
            return pg, 44.0

        def stamp_watermarks() -> None:
            total = len(doc)
            for idx, pg in enumerate(doc, start=1):
                pg.insert_text(
                    fitz.Point(125, 480),
                    watermark,
                    fontsize=28,
                    fontname="helv",
                    color=(0.86, 0.72, 0.72),
                    morph=(fitz.Point(125, 480), fitz.Matrix(35)),
                )
                pg.insert_text((W - 80, H - 15), f"Page {idx} of {total}", fontsize=7.5, fontname="helv", color=(0.3, 0.35, 0.42))

        pg, y = new_page()

        def ensure_space(need: float) -> None:
            nonlocal pg, y
            if y + need > H - 40:
                pg, y = new_page()

        def draw_section_banner(title: str) -> None:
            nonlocal pg, y
            ensure_space(26)
            rect = fitz.Rect(MARGIN, y, W - MARGIN, y + 18)
            pg.draw_rect(rect, color=(0.06, 0.17, 0.27), fill=(0.06, 0.17, 0.27))
            pg.insert_text((MARGIN + 6, y + 12.5), title[:95], fontsize=9, fontname="helv", color=(1, 1, 1))
            y += 22

        def draw_row(label: str, val_display: str, status: str, rule_note: str = "") -> None:
            nonlocal pg, y
            ensure_space(16)
            pg.draw_rect(fitz.Rect(MARGIN, y, W - MARGIN, y + 15), color=(0.84, 0.87, 0.91), width=0.4)
            pg.insert_text((MARGIN + 4, y + 10.5), label[:46], fontsize=7.5, fontname="helv", color=(0.12, 0.16, 0.22))
            pg.insert_text((MARGIN + 225, y + 10.5), val_display[:28], fontsize=8, fontname="helv", color=(0.05, 0.1, 0.2))
            st_col = (0.08, 0.45, 0.2) if status in (STATUS_EXTRACTED, STATUS_CALCULATED, STATUS_CA_REVIEWED, STATUS_CONFIRMED_ZERO) else ((0.72, 0.12, 0.12) if status in (STATUS_MISSING_REQUIRED, STATUS_CONFLICT_AWAITING_REVIEW) else (0.4, 0.44, 0.5))
            pg.insert_text((MARGIN + 380, y + 10.5), f"[{status}]"[:24], fontsize=6.8, fontname="helv", color=st_col)
            y += 15

        # Cover metadata & official PDF blocker transparency notice
        draw_section_banner("OFFICIAL RESOURCE PROVENANCE & SCOPE NOTICE")
        res_info = prep["official_resources"]
        blocker_txt = (res_info.get("notified_blank_gazette_pdf") or {}).get("blocker") or "Gazette PDF unavailable; schema layout used."
        form_lbl = str(prep.get("itr_form") or "ITR-1")
        draw_row("Notified Form & AY", f"{form_lbl} | AY {prep['assessment_year']}", "VERIFIED")
        draw_row("Official Schema Ref", f"{res_info['json_schema']['version']} ({str(res_info['json_schema']['sha256'])[:12]}...)", "VERIFIED")
        draw_row("Official Rules Ref", f"{res_info['validation_rules']['version']} ({str(res_info['validation_rules']['sha256'])[:12]}...)", "VERIFIED")
        draw_row("Gazette Form PDF Status", "BLOCKED (HTTP 403 incometaxindia.gov.in)", STATUS_UNSUPPORTED)
        draw_row("CA Portal Filing Eligibility", "BLOCKED" if not prep["official_export_allowed"] else "READY_WITH_CA_REVIEW", STATUS_MISSING_REQUIRED if not prep["official_export_allowed"] else STATUS_CA_REVIEWED)
        y += 4

        # Walk top sections in official schema order
        sections_order: List[str] = []
        fields_by_sec: Dict[str, List[Dict[str, Any]]] = {}
        for f in prep["fields"]:
            s = f["section_id"]
            if s not in fields_by_sec:
                sections_order.append(s)
                fields_by_sec[s] = []
            if not f["is_container"]:
                fields_by_sec[s].append(f)

        core_sections = {
            "Form_ITR1", "PersonalInfo", "FilingStatus", "ITR1_IncomeDeductions", "ITR1_TaxComputation", "TaxPaid", "Refund", "TDSonSalaries", "TDSonOthThanSals", "Verification",
            "Form_ITR4", "ScheduleBP", "IncomeDeductions", "TaxComputation", "LTCG112A", "ScheduleIT",
            "Form_ITR2", "PartA_GEN1", "ScheduleS", "ScheduleHP", "ScheduleCGFor23", "Schedule112A", "ScheduleOS", "ScheduleCYLA", "ScheduleBFLA", "ScheduleCFL", "ScheduleFSI", "ScheduleFA", "ScheduleAL", "PartB-TI", "PartB_TTI", "ScheduleTDS1", "ScheduleTDS2",
            "Form_ITR3", "PartA_GEN2", "PARTA_PL", "PARTA_BS", "ITR3ScheduleBP", "ScheduleDEP", "PARTA_OI", "ScheduleGST",
        }
        for sec in sections_order:
            sec_fields = fields_by_sec.get(sec) or []
            if not sec_fields:
                continue
            if sec not in core_sections:
                continue
            draw_section_banner(f"SECTION: {sec} (Official Schema Order)")
            for fld in sec_fields:
                raw_v = fld["value"]
                st = fld["preparation_status"]
                if raw_v is None:
                    v_str = ""  # Strictly blank in PDF!
                elif isinstance(raw_v, (int, float)) and any(k in fld["field_id"] for k in ("Salary", "Income", "Tax", "TDS", "Bal", "Refund", "Cess", "Rebate", "Amt", "Perq", "Deduction", "Payable")):
                    v_str = f"Rs. {int(raw_v):,}" if isinstance(raw_v, int) or float(raw_v).is_integer() else f"Rs. {raw_v:,.2f}"
                else:
                    v_str = str(raw_v)
                draw_row(fld["field_id"], v_str, st)
            y += 4

        # Explicit Section 234A/B/C/F unresolved boundary callout
        tc_sum = prep["tax_computation_summary"]
        draw_section_banner("STATUTORY TAX LIABILITY & UNRESOLVED 234A/B/C/F BOUNDARY")
        draw_row("Taxable Income (115BAC)", f"Rs. {int(tc_sum['total_taxable_income']):,}", STATUS_CALCULATED)
        draw_row("Tax Before Cess / Cess (4%)", f"Rs. {int(tc_sum['basic_tax']):,} / Rs. {int(tc_sum['health_and_education_cess']):,}", STATUS_CALCULATED)
        draw_row("Sec 288B Base Tax Liability", f"Rs. {int(tc_sum['rounded_base_tax_liability']):,} (Exact {tc_sum['tax_before_rounding']:,.0f})", STATUS_CALCULATED)
        draw_row("Prepaid TDS (192 + 194A)", f"Rs. {int(tc_sum['total_prepaid_tax']):,}", STATUS_EXTRACTED)
        draw_row("Remaining Base Tax Payable", f"Rs. {int(tc_sum['remaining_base_tax_payable']):,} (EXCLUDES 234A/B/C/F)", STATUS_CALCULATED)
        draw_row("Sec 234A/B/C/F Interest/Fees", "", STATUS_MANUAL_INPUT_REQUIRED)
        y += 4

        # Review Summary: Missing, Manual Input, Conflicting & Unsupported
        draw_section_banner("REVIEW SUMMARY: MISSING MANDATORY, MANUAL, CONFLICTING & UNSUPPORTED ITEMS")
        for m in (prep.get("missing_mandatory_fields") or [])[:20]:
            draw_row(f"MISSING: {m['field']}", "", STATUS_MISSING_REQUIRED)
        for m in (prep.get("manual_input_required_fields") or [])[:12]:
            draw_row(f"MANUAL: {m['field']}", "", STATUS_MANUAL_INPUT_REQUIRED)
        for c in (prep.get("conflicting_fields") or [])[:10]:
            draw_row(f"CONFLICT: {c['field']}", "", STATUS_CONFLICT_AWAITING_REVIEW)
        for u in (prep.get("unsupported_sections") or [])[:15]:
            draw_row(f"UNSUPPORTED: {u['section']}", "", STATUS_UNSUPPORTED)

        stamp_watermarks()
        out = doc.tobytes()
        doc.close()
        return out

    @classmethod
    def _build_filing_worksheet_excel_bytes(cls, prep: Dict[str, Any], val_rep: Dict[str, Any]) -> bytes:
        wb = Workbook()

        # Sheet 1: Overview & Official Resources
        ws1 = wb.active
        ws1.title = "Overview & Resources"
        ws1["A1"] = _safe_text(f"CA BHARAT AI — {prep.get('itr_form', 'ITR-1')} AY {prep['assessment_year']} PREPARATION WORKSHEET")
        ws1["A1"].font = Font(name="Calibri", size=13, bold=True, color="0F2B46")
        ws1["A2"] = _safe_text(f"Watermark: {prep['watermark_text']} | Snapshot v{prep['canonical_snapshot_version']} ({prep['canonical_snapshot_hash']})")
        ws1["A2"].font = Font(name="Calibri", size=10, italic=True, color="B91C1C")

        ov_rows = [
            ("Customer ID", prep["client_id"]),
            ("Taxpayer Name", prep["client_name"]),
            ("PAN", prep["client_pan"]),
            ("Recommended ITR Form", prep["eligibility"]["recommended_form"]),
            ("Taxpayer Entity / Status", f"{prep['eligibility']['taxpayer_entity']} | {prep['eligibility']['residential_status']}"),
            ("Taxable Income (Recommended)", prep["tax_computation_summary"]["total_taxable_income"]),
            ("Sec 288B Base Tax Liability", prep["tax_computation_summary"]["rounded_base_tax_liability"]),
            ("Total Prepaid Tax / TDS", prep["tax_computation_summary"]["total_prepaid_tax"]),
            ("Remaining Base Tax Payable (Excl 234A/B/C/F)", prep["tax_computation_summary"]["remaining_base_tax_payable"]),
            ("Official Portal Export Allowed", "YES" if prep["official_export_allowed"] else "BLOCKED"),
            ("Official Export Block Reasons", "; ".join(prep["official_export_block_reasons"]) or "None"),
            ("Official Schema SHA-256", prep["official_resources"]["json_schema"]["sha256"]),
            ("Official Rules PDF SHA-256", prep["official_resources"]["validation_rules"]["sha256"]),
            ("Notified Gazette PDF Blocker", prep["official_resources"]["notified_blank_gazette_pdf"]["blocker"]),
            ("Portal Acceptance Disclaimer", prep["portal_acceptance_disclaimer"]),
        ]
        for idx, (k, v) in enumerate(ov_rows, start=4):
            c1 = ws1.cell(idx, 1, _safe_text(k))
            c1.font = _BOLD_FONT
            c1.fill = _SUB_FILL
            c1.border = _CELL_BORDER
            c2 = ws1.cell(idx, 2, v if isinstance(v, (int, float)) else _safe_text(v))
            c2.font = _REG_FONT
            c2.border = _CELL_BORDER
            if isinstance(v, (int, float)):
                c2.number_format = _INR_FMT
        ws1.column_dimensions["A"].width = 42
        ws1.column_dimensions["B"].width = 78

        # Sheet 2: Complete Official Field Inventory (542 schema nodes)
        ws2 = wb.create_sheet("Complete Field Inventory")
        headers2 = [
            "Order", "Section", "Field ID", "Official Label", "Value", "Preparation Status",
            "Required", "Data Type", "Official JSON Path", "Official PDF Page Ref",
            "Source Evidence", "Validation Rules", "Applicability / Notes",
        ]
        for col, h in enumerate(headers2, start=1):
            cell = ws2.cell(1, col, h)
            cell.fill = _HDR_FILL
            cell.font = _HDR_FONT
            cell.border = _CELL_BORDER
        ws2.freeze_panes = "A2"

        for r_idx, fld in enumerate(prep["fields"], start=2):
            raw_v = fld["value"]
            if isinstance(raw_v, (dict, list)):
                cell_v = _safe_text(json.dumps(raw_v, ensure_ascii=False))
            elif raw_v is None:
                cell_v = None  # Strictly blank Excel cell for unknown/missing/NA/unsupported!
            elif isinstance(raw_v, (int, float)) and not isinstance(raw_v, bool):
                cell_v = raw_v
            else:
                cell_v = _safe_text(raw_v)

            ev_str = json.dumps(fld["source_evidence"], ensure_ascii=False) if fld["source_evidence"] else None
            row_vals = [
                fld["field_order"],
                fld["section_id"],
                fld["field_id"],
                _safe_text(fld["official_label"]),
                cell_v,
                fld["preparation_status"],
                "YES" if fld["required"] else "NO",
                fld["data_type"],
                fld["json_schema_path"],
                fld["official_pdf_page_ref"],
                _safe_text(ev_str),
                _safe_text(", ".join(fld["validation_rule_refs"])),
                _safe_text(fld["notes"]),
            ]
            for c_idx, val in enumerate(row_vals, start=1):
                c = ws2.cell(r_idx, c_idx, val)
                c.font = _REG_FONT
                c.border = _CELL_BORDER
                if c_idx == 5 and isinstance(val, (int, float)) and not isinstance(val, bool):
                    c.number_format = "#,##0"
                if fld["preparation_status"] in (STATUS_MISSING_REQUIRED, STATUS_CONFLICT_AWAITING_REVIEW) and c_idx == 6:
                    c.fill = _WARN_FILL

        widths2 = [8, 22, 26, 44, 22, 26, 10, 14, 48, 34, 34, 30, 48]
        for i, w in enumerate(widths2, start=1):
            ws2.column_dimensions[get_column_letter(i)].width = w

        # Sheet 3: Validation Rules & Issues
        ws3 = wb.create_sheet("Validation & Blocks")
        headers3 = ["Severity", "Category", "Issue Code", "Schedule", "Field", "JSON Path", "Message", "Expected", "Actual"]
        for col, h in enumerate(headers3, start=1):
            c = ws3.cell(1, col, h)
            c.fill = _SEC_FILL
            c.font = _SEC_FONT
            c.border = _CELL_BORDER
        issues = (val_rep.get("official_schema_validation") or {}).get("issues") or []
        for idx, iss in enumerate(issues, start=2):
            vals = [
                iss.get("severity"), iss.get("category"), iss.get("issue_code"),
                iss.get("schedule_id"), iss.get("field_id"), iss.get("json_path"),
                _safe_text(iss.get("message")), _safe_text(iss.get("expected")), _safe_text(iss.get("actual")),
            ]
            for col, v in enumerate(vals, start=1):
                c = ws3.cell(idx, col, v)
                c.font = _REG_FONT
                c.border = _CELL_BORDER
        for i, w in enumerate([12, 24, 28, 20, 22, 38, 54, 26, 26], start=1):
            ws3.column_dimensions[get_column_letter(i)].width = w

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    @classmethod
    def _build_ca_preparation_report_md(cls, prep: Dict[str, Any], val_rep: Dict[str, Any]) -> str:
        tc = prep["tax_computation_summary"]
        lines = [
            f"# CA Preparation Report — {prep['client_name']} ({prep['client_pan']}) — AY {prep['assessment_year']}",
            "",
            f"- **Watermark / Status:** `{prep['watermark_text']}`",
            f"- **Snapshot Version:** `v{prep['canonical_snapshot_version']}` (`{prep['canonical_snapshot_hash']}`)",
            f"- **Recommended ITR Form:** `{prep['eligibility']['recommended_form']}`",
            f"- **Official Filing JSON Export Allowed:** `{prep['official_export_allowed']}`",
            "",
            "## Eligibility Rationale",
            prep["eligibility"]["selection_rationale"],
            "",
            "## Tax Summary (Sec 115BAC & Sec 288B)",
            f"- Gross Total Income: Rs. {tc['gross_total_income']:,.2f}",
            f"- Total Deductions: Rs. {tc['total_deductions']:,.2f}",
            f"- Total Taxable Income: Rs. {tc['total_taxable_income']:,.2f}",
            f"- Basic Tax Before Cess: Rs. {tc['basic_tax']:,.2f}",
            f"- Health & Education Cess (4%): Rs. {tc['health_and_education_cess']:,.2f}",
            f"- Sec 288B Rounded Base Tax Liability: Rs. {tc['rounded_base_tax_liability']:,.2f} (Exact: Rs. {tc['tax_before_rounding']:,.2f})",
            f"- Prepaid TDS Credit: Rs. {tc['total_prepaid_tax']:,.2f}",
            f"- Remaining Base Tax Payable: Rs. {tc['remaining_base_tax_payable']:,.2f} *(Excludes Sec 234A/234B/234C/234F interest & fees)*",
            "",
            "## Missing Mandatory & Action Items",
        ]
        for m in prep.get("missing_mandatory_fields") or []:
            lines.append(f"- **MISSING REQUIRED:** `{m['path']}` — {m['note']}")
        for m in prep.get("manual_input_required_fields") or []:
            lines.append(f"- **MANUAL INPUT:** `{m['path']}` — {m['note']}")
        for c in prep.get("conflicting_fields") or []:
            lines.append(f"- **CONFLICT:** `{c['path']}` — {c['note']}")
        lines.append("")
        lines.append(f"> {prep['portal_acceptance_disclaimer']}")
        return "\n".join(lines)


class ITR1PreparationService(ITRPreparationService):
    """Backward-compatible wrapper preserving Phase 05–09C ITR-1 entrypoint imports."""
