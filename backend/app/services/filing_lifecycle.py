"""
Phase 3 Filing Governance, CA Partner Approval & 11-State Filing Lifecycle Service
Manages:
- Official CBDT schema & package validation gating
- Immutable canonical snapshot & package SHA-256 checksum binding
- Strict CA Partner-only Approve / Return / Reject governance with mandatory remarks
- Automatic approval invalidation upon any subsequent canonical / schedule / doc edit
- Complete 11-state Filing Lifecycle state machine:
  DRAFT -> VALIDATION_PENDING -> VALIDATION_FAILED | READY_FOR_CA_REVIEW
        -> CA_APPROVED -> READY_FOR_FILING -> EXPORTED_FOR_OFFLINE_UTILITY
        -> EXTERNALLY_SUBMITTED -> AWAITING_VERIFICATION -> VERIFIED | REJECTED
- External offline submission recording, ITR-V acknowledgement PDF SHA-256 evidence,
  duplicate filing prevention, and honest e-verification status tracking.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid
from sqlalchemy.orm import Session

from ..db.models import (
    DBCanonicalTaxCase,
    DBClientProfile,
    DBFilingAcknowledgement,
    DBFilingApproval,
    DBFilingLifecycleEvent,
    DBTaxCase,
    DBTaxComputation,
)
from ..db.repository import TaxpayerRepository
from .canonical_service import CanonicalTaxCaseService
from .filing_preparation import FilingPreparationPackage, FilingPreparationService
from .storage_service import PrivateStorageService, StorageIntegrityError, sanitize_filename
from .tenant_resolver import db_client_to_profile


VALID_FILING_STATES: Tuple[str, ...] = (
    "DRAFT",
    "VALIDATION_PENDING",
    "VALIDATION_FAILED",
    "READY_FOR_CA_REVIEW",
    "CA_APPROVED",
    "READY_FOR_FILING",
    "EXPORTED_FOR_OFFLINE_UTILITY",
    "EXTERNALLY_SUBMITTED",
    "AWAITING_VERIFICATION",
    "VERIFICATION_OVERDUE",
    "CONDONATION_PENDING",
    "DEFECTIVE_RETURN",
    "INVALID_UNVERIFIED",
    "VERIFIED_ON_TIME",
    "VERIFIED_LATE",
    "REJECTED",
)

VERIFIED_TERMINAL_STATES = {"VERIFIED_ON_TIME", "VERIFIED_LATE"}

SUBMITTED_OR_TERMINAL_STATES = {
    "EXTERNALLY_SUBMITTED",
    "AWAITING_VERIFICATION",
    "VERIFICATION_OVERDUE",
    "CONDONATION_PENDING",
    "VERIFIED_ON_TIME",
    "VERIFIED_LATE",
}

ALLOWED_TRANSITIONS: Dict[str, set] = {
    "DRAFT": {"DRAFT", "VALIDATION_PENDING", "REJECTED"},
    "VALIDATION_PENDING": {"VALIDATION_FAILED", "READY_FOR_CA_REVIEW", "DRAFT"},
    "VALIDATION_FAILED": {"DRAFT", "VALIDATION_PENDING", "REJECTED"},
    "READY_FOR_CA_REVIEW": {"READY_FOR_CA_REVIEW", "CA_APPROVED", "DRAFT", "REJECTED", "VALIDATION_PENDING"},
    "CA_APPROVED": {"READY_FOR_FILING", "DRAFT", "REJECTED", "VALIDATION_PENDING"},
    "READY_FOR_FILING": {"READY_FOR_FILING", "EXPORTED_FOR_OFFLINE_UTILITY", "EXTERNALLY_SUBMITTED", "DRAFT", "REJECTED"},
    "EXPORTED_FOR_OFFLINE_UTILITY": {"EXPORTED_FOR_OFFLINE_UTILITY", "EXTERNALLY_SUBMITTED", "DRAFT", "REJECTED"},
    "EXTERNALLY_SUBMITTED": {
        "AWAITING_VERIFICATION",
        "VERIFIED_ON_TIME",
        "VERIFIED_LATE",
        "VERIFICATION_OVERDUE",
        "CONDONATION_PENDING",
        "DEFECTIVE_RETURN",
        "INVALID_UNVERIFIED",
        "REJECTED",
    },
    "AWAITING_VERIFICATION": {
        "AWAITING_VERIFICATION",
        "VERIFIED_ON_TIME",
        "VERIFIED_LATE",
        "VERIFICATION_OVERDUE",
        "CONDONATION_PENDING",
        "DEFECTIVE_RETURN",
        "INVALID_UNVERIFIED",
        "REJECTED",
    },
    "VERIFICATION_OVERDUE": {
        "CONDONATION_PENDING",
        "INVALID_UNVERIFIED",
        "VERIFIED_LATE",
        "DEFECTIVE_RETURN",
        "REJECTED",
    },
    "CONDONATION_PENDING": {
        "CONDONATION_PENDING",
        "VERIFIED_LATE",
        "INVALID_UNVERIFIED",
        "DEFECTIVE_RETURN",
        "REJECTED",
    },
    "DEFECTIVE_RETURN": {"DRAFT", "VALIDATION_PENDING", "REJECTED"},
    "INVALID_UNVERIFIED": {"DRAFT", "VALIDATION_PENDING", "CONDONATION_PENDING"},
    "VERIFIED_ON_TIME": set(),
    "VERIFIED_LATE": set(),
    "REJECTED": {"DRAFT", "VALIDATION_PENDING"},
}

PORTAL_STATE_LABELS: Dict[str, str] = {
    "DRAFT": "In Preparation with CA Team",
    "VALIDATION_PENDING": "Running Local Draft-04 & Category-A Checks",
    "VALIDATION_FAILED": "Pending Information / Validation Checks",
    "READY_FOR_CA_REVIEW": "Awaiting CA Partner Final Review",
    "CA_APPROVED": "Approved by CA Partner",
    "READY_FOR_FILING": "Approved & Ready for Filing Preparation",
    "EXPORTED_FOR_OFFLINE_UTILITY": "Official JSON Prepared for Portal Upload",
    "EXTERNALLY_SUBMITTED": "Filed Externally on Portal (Acknowledgement Recorded)",
    "AWAITING_VERIFICATION": "Filed — Awaiting e-Verification (30-Day Deadline)",
    "VERIFICATION_OVERDUE": "Action Urgent — 30-Day e-Verification Deadline Elapsed",
    "CONDONATION_PENDING": "Condonation Process Pending u/s 119(2)(b)",
    "DEFECTIVE_RETURN": "Defective Return Notice (Sec 139(9)) — Rectification Required",
    "INVALID_UNVERIFIED": "Invalid / Unverified Return — Delay Not Condoned / Expired",
    "VERIFIED_ON_TIME": "Return Filed & e-Verified On Time (<= 30 Days)",
    "VERIFIED_LATE": "Return Filed & Verified Late (Post-30-Day Consequences / Condonation Recorded)",
    "REJECTED": "Returned / Rejected — CA Action Required",
}

VERIFICATION_DEADLINE_DAYS = 30


def _cross_check_acknowledgement_pdf(
    file_bytes: bytes,
    *,
    expected_pan: str,
    expected_ack_no: str,
    expected_ay: str,
    expected_submission_date: str,
) -> Dict[str, Any]:
    """
    Extracts text from uploaded ITR-V / acknowledgement PDF and deterministically cross-checks
    PAN, Assessment Year, Acknowledgement Number, and Filing Date.
    """
    import fitz

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise LifecycleTransitionError(400, f"Uploaded PDF could not be opened for ITR-V cross-check: {exc}")

    pages_text: List[str] = []
    try:
        for page in doc:
            pages_text.append(page.get_text("text") or "")
    finally:
        doc.close()

    raw_text = "\n".join(pages_text)
    cleaned_ws = " ".join(raw_text.split())
    upper_text = cleaned_ws.upper()

    if len(cleaned_ws) < 20:
        return {
            "extractable_text_present": False,
            "status": "SCAN_NO_EXTRACTABLE_TEXT_MANUAL_REVIEW_REQUIRED",
            "pan_matched": False,
            "ack_no_matched": False,
            "ay_matched": False,
            "filing_date_matched": False,
            "mismatches": [],
            "note": "Scanned/image-only PDF contains no extractable text; CA manual visual verification required before attesting portal outcome.",
        }

    mismatches: List[str] = []
    exp_pan = str(expected_pan or "").upper().strip()
    found_pans = sorted(set(re.findall(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", upper_text)))
    pan_matched = bool(exp_pan and exp_pan in upper_text)
    if not pan_matched:
        mismatches.append(f"PAN '{exp_pan}' not found in acknowledgement PDF (detected: {found_pans or 'none'}).")

    exp_ack = re.sub(r"[^0-9]", "", str(expected_ack_no or ""))
    compact_text = re.sub(r"[\s\-]", "", upper_text)
    found_acks = sorted(set(re.findall(r"\b\d{15}\b", upper_text)))
    ack_matched = bool(exp_ack and exp_ack in compact_text)
    if not ack_matched:
        mismatches.append(f"Acknowledgement number '{exp_ack}' not found in PDF (detected 15-digit IDs: {found_acks or 'none'}).")

    # Check AY formats: 2026-27 | 2026-2027 | AY 2026-27
    ay_str = str(expected_ay or "").upper().replace("AY", "").strip()
    ay_variants = {ay_str}
    m_ay = re.search(r"(20\d{2})\s*[-/]\s*(\d{2,4})", ay_str)
    if m_ay:
        y1, y2_raw = m_ay.group(1), m_ay.group(2)
        y2_short = y2_raw[-2:]
        y2_full = f"20{y2_short}"
        ay_variants |= {f"{y1}-{y2_short}", f"{y1} - {y2_short}", f"{y1}/{y2_short}", f"{y1}-{y2_full}"}
    ay_matched = any(v in upper_text for v in ay_variants if v)
    if not ay_matched:
        mismatches.append(f"Assessment Year '{ay_str}' not matched inside acknowledgement PDF.")

    # Check Filing Date across ISO and standard Indian portal formats
    date_candidates: Set[str] = set()
    sub_str = str(expected_submission_date or "").strip()[:10]
    date_candidates.add(sub_str)
    try:
        sdt = datetime.strptime(sub_str, "%Y-%m-%d").date()
        date_candidates |= {
            sdt.strftime("%Y-%m-%d"),
            sdt.strftime("%d-%m-%Y"),
            sdt.strftime("%d/%m/%Y"),
            sdt.strftime("%d-%b-%Y").upper(),
            sdt.strftime("%d %b %Y").upper(),
            sdt.strftime("%d-%B-%Y").upper(),
            sdt.strftime("%d %B %Y").upper(),
        }
    except ValueError:
        pass
    date_matched = any(dc in upper_text for dc in date_candidates if dc)
    if not date_matched:
        mismatches.append(f"Filing/submission date '{sub_str}' not found inside acknowledgement PDF.")

    if mismatches:
        raise LifecycleTransitionError(
            422,
            f"ITR-V acknowledgement PDF cross-check FAILED: {' '.join(mismatches)}",
        )

    return {
        "extractable_text_present": True,
        "status": "PDF_FIELDS_CROSS_CHECKED",
        "pan_matched": True,
        "ack_no_matched": True,
        "ay_matched": True,
        "filing_date_matched": True,
        "mismatches": [],
        "note": "Extracted PDF text matched case PAN, Acknowledgement Number, Assessment Year, and Filing Date.",
    }


def _compute_verification_deadline_info(
    ack: Optional[DBFilingAcknowledgement],
    filing_status: str,
) -> Tuple[Optional[str], Optional[int], bool]:
    if not ack or not ack.submission_date:
        return None, None, False
    try:
        sub_dt = datetime.strptime(ack.submission_date[:10], "%Y-%m-%d").date()
    except Exception:
        return ack.verification_deadline_date, None, False
    if ack.verification_deadline_date:
        try:
            dl_dt = datetime.strptime(ack.verification_deadline_date[:10], "%Y-%m-%d").date()
        except Exception:
            dl_dt = sub_dt + timedelta(days=VERIFICATION_DEADLINE_DAYS)
    else:
        dl_dt = sub_dt + timedelta(days=VERIFICATION_DEADLINE_DAYS)
    days_rem = (dl_dt - datetime.now(timezone.utc).date()).days
    is_overdue = bool(
        days_rem < 0
        and filing_status in ("EXTERNALLY_SUBMITTED", "AWAITING_VERIFICATION", "VERIFICATION_OVERDUE")
    )
    return dl_dt.isoformat(), days_rem, is_overdue

_ACK_STORAGE_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "acknowledgements"


class LifecycleTransitionError(Exception):
    def __init__(self, status_code: int, detail: str, payload: Optional[Dict[str, Any]] = None):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.payload = payload


def _transition_state(
    db: Session,
    canon: DBCanonicalTaxCase,
    to_status: str,
    actor_id: str,
    actor_name: str,
    actor_role: str,
    remarks: Optional[str] = None,
    package_checksum: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    from_status = canon.filing_status or "DRAFT"
    if to_status not in VALID_FILING_STATES:
        raise LifecycleTransitionError(400, f"Unsupported filing lifecycle status '{to_status}'.")
    allowed = ALLOWED_TRANSITIONS.get(from_status, set())
    if to_status not in allowed:
        raise LifecycleTransitionError(
            409,
            f"Invalid filing lifecycle transition: cannot move from '{from_status}' directly to '{to_status}'.",
        )
    canon.filing_status = to_status
    ev = DBFilingLifecycleEvent(
        id=f"fl-evt-{uuid.uuid4().hex[:14]}",
        firm_id=canon.firm_id,
        client_id=canon.client_id,
        case_id=canon.case_id,
        from_status=from_status,
        to_status=to_status,
        snapshot_version=canon.snapshot_version,
        snapshot_hash=canon.snapshot_hash,
        package_checksum=package_checksum or canon.last_package_checksum,
        actor_id=actor_id,
        actor_name=actor_name,
        actor_role=actor_role,
        remarks=remarks,
        metadata_json=json.dumps(metadata) if metadata else None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(ev)


def invalidate_active_approvals_if_drifted(
    db: Session,
    canon: DBCanonicalTaxCase,
    actor_id: str,
    actor_name: str,
    actor_role: str,
    reason: str,
) -> bool:
    """
    Checks whether current canonical snapshot / form has drifted from approved snapshot
    or whether active approvals must be superseded on edit. Returns True if invalidated.
    """
    if (canon.filing_status or "") in SUBMITTED_OR_TERMINAL_STATES or (canon.filing_status or "") == "VERIFIED":
        return False

    active_approvals = (
        db.query(DBFilingApproval)
        .filter(
            DBFilingApproval.firm_id == canon.firm_id,
            DBFilingApproval.case_id == canon.case_id,
            DBFilingApproval.is_active == True,  # noqa: E712
        )
        .all()
    )
    pre_submission_states = {
        "READY_FOR_CA_REVIEW",
        "CA_APPROVED",
        "READY_FOR_FILING",
        "EXPORTED_FOR_OFFLINE_UTILITY",
        "VALIDATION_FAILED",
    }
    needs_invalidation = bool(active_approvals) or (
        canon.filing_status in pre_submission_states
        and (
            canon.approved_snapshot_hash != canon.snapshot_hash
            or canon.approved_snapshot_version != canon.snapshot_version
            or canon.last_validated_snapshot_version != canon.snapshot_version
        )
    )
    if not needs_invalidation:
        return False

    now = datetime.now(timezone.utc)
    for app in active_approvals:
        app.is_active = False
        app.invalidated_at = now
        app.invalidation_reason = reason

    was_approved = canon.filing_status in ("CA_APPROVED", "READY_FOR_FILING", "EXPORTED_FOR_OFFLINE_UTILITY") or bool(active_approvals)

    canon.approved_snapshot_version = None
    canon.approved_snapshot_hash = None
    canon.approved_package_checksum = None
    canon.last_validation_passed = False

    if canon.filing_status not in SUBMITTED_OR_TERMINAL_STATES and canon.filing_status != "DRAFT":
        _transition_state(
            db,
            canon,
            "DRAFT",
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            remarks=reason,
            metadata={"invalidation": True, "was_approved": was_approved},
        )
    elif canon.filing_status == "DRAFT":
        # Update validation flag cleanly
        canon.last_validation_passed = False

    # Sync legacy tax computation & tax case sign-off flags so nothing stays stale
    comp = (
        db.query(DBTaxComputation)
        .filter(DBTaxComputation.case_id == canon.case_id, DBTaxComputation.firm_id == canon.firm_id)
        .order_by(DBTaxComputation.created_at.desc())
        .first()
    )
    if comp and comp.is_ca_approved:
        comp.is_ca_approved = False
        comp.ca_review_status = "PENDING_CA_REVIEW"
        comp.ca_notes = f"SUPERSEDED_INVALIDATED: {reason}"

    tc = db.query(DBTaxCase).filter(DBTaxCase.id == canon.case_id, DBTaxCase.firm_id == canon.firm_id).first()
    if tc and tc.ca_review_status == "APPROVED":
        tc.ca_review_status = "PENDING_CA_REVIEW"
        tc.workflow_status = "TAX_COMPUTED"

    if was_approved:
        TaxpayerRepository(db).add_audit_log(
            firm_id=canon.firm_id,
            case_id=canon.case_id,
            actor=f"{actor_name} ({actor_role})",
            action="PARTNER_APPROVAL_INVALIDATED",
            pan=canon.client_pan,
            details=reason,
            category="Governance",
        )
    return True


def _build_package_for_case(
    db: Session,
    firm_id: str,
    client_id: str,
    case_id: str,
    actor_id: str,
    actor_name: str,
    actor_role: str,
    force_refresh_sources: bool = False,
) -> Tuple[DBCanonicalTaxCase, DBTaxCase, FilingPreparationPackage, Dict[str, Any]]:
    canon = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=firm_id,
        client_id=client_id,
        case_id=case_id,
        actor_id=actor_id,
        actor_name=actor_name,
        actor_role=actor_role,
        force_refresh_sources=force_refresh_sources,
    )
    tc = db.query(DBTaxCase).filter(DBTaxCase.id == canon.case_id, DBTaxCase.firm_id == firm_id).first()
    db_client = db.query(DBClientProfile).filter(DBClientProfile.id == canon.client_id, DBClientProfile.firm_id == firm_id).first()
    if not tc or not db_client:
        raise LifecycleTransitionError(404, f"Case {case_id} or client not found in firm.")

    client_profile = db_client_to_profile(db_client, db)
    canon_payload = json.loads(canon.canonical_payload_json or "{}")
    canon_tc = canon_payload.get("tax_computation") or {}

    repo = TaxpayerRepository(db)
    comp_obj = (
        repo.get_tax_computation_by_client_id(db_client.id, firm_id=firm_id, case_id=canon.case_id)
        or repo.get_tax_computation_by_pan(db_client.pan, firm_id=firm_id, case_id=canon.case_id)
    )
    tax_comp_dict = {
        "is_ca_approved": bool(canon.approved_snapshot_version == canon.snapshot_version and canon.approved_snapshot_hash == canon.snapshot_hash),
        "ca_approver": (comp_obj.ca_approver if comp_obj else None) or canon_tc.get("ca_approver"),
        "ca_approval_timestamp": (comp_obj.approved_at.isoformat() if (comp_obj and comp_obj.approved_at) else canon_tc.get("ca_approval_timestamp")),
        "verification_hash": (comp_obj.ca_sign_off_hash if comp_obj else None) or canon_tc.get("verification_hash"),
        "recommended_regime": canon.recommended_regime or canon_tc.get("recommended_regime", "NEW_REGIME_115BAC"),
        "selected_itr_form": canon.selected_itr_form or tc.selected_itr_form or "ITR-1 (Sahaj)",
        "tds_credits": (canon_payload.get("taxes_paid") or {}).get("total_taxes_paid", comp_obj.tds_credits if comp_obj else 0.0),
        "new_regime": canon_tc.get("new_regime", {}),
        "old_regime": canon_tc.get("old_regime", {}),
        "income_summary": canon_payload.get("income_summary", {}),
        "deductions_summary": canon_payload.get("deductions_summary", {}),
        "taxes_paid": canon_payload.get("taxes_paid", {}),
        "canonical_snapshot_version": canon.snapshot_version,
        "canonical_snapshot_hash": canon.snapshot_hash,
    }
    canon_bank = canon_payload.get("bank_details") or {}
    effective_bank = (
        canon_bank
        if (canon_bank.get("ifsc_code") and canon_bank.get("account_number"))
        else client_profile.model_dump().get("bank_details")
    )
    client_snapshot_dict = {
        **client_profile.model_dump(),
        **(canon_payload.get("personal_info") or {}),
        "bank_details": effective_bank,
    }
    recon_rows = repo.get_reconciliation_items_by_client_id(db_client.id, case_id=canon.case_id, firm_id=firm_id)
    recon_dicts = [
        {
            "row_key": r.row_key or r.id,
            "field_name": r.field_name,
            "resolved_value": r.resolved_value,
            "status": r.status,
            "match_status": r.match_status,
            "is_resolved": bool(r.is_accepted or (r.status in ("MATCHED", "RESOLVED_BY_CA", "ACCEPTED"))),
        }
        for r in recon_rows
    ]

    pkg = FilingPreparationService.generate_filing_package(
        client_dict=client_snapshot_dict,
        tax_comp_dict=tax_comp_dict,
        reconciled_rows=recon_dicts,
        assessment_year=canon.tax_year,
        canonical_payload=canon_payload,
    )
    return canon, tc, pkg, canon_payload


class FilingGovernanceLifecycleService:
    """Authoritative orchestrator for validation gating, Partner approvals & 11-state lifecycle."""

    @classmethod
    def get_governance_state(
        cls,
        db: Session,
        firm_id: str,
        case_id: str,
    ) -> Dict[str, Any]:
        canon = (
            db.query(DBCanonicalTaxCase)
            .filter(DBCanonicalTaxCase.case_id == case_id, DBCanonicalTaxCase.firm_id == firm_id)
            .first()
        )
        if not canon:
            raise LifecycleTransitionError(404, f"Canonical tax case '{case_id}' not found in firm.")

        approvals = (
            db.query(DBFilingApproval)
            .filter(DBFilingApproval.case_id == canon.case_id, DBFilingApproval.firm_id == firm_id)
            .order_by(DBFilingApproval.created_at.desc())
            .all()
        )
        events = (
            db.query(DBFilingLifecycleEvent)
            .filter(DBFilingLifecycleEvent.case_id == canon.case_id, DBFilingLifecycleEvent.firm_id == firm_id)
            .order_by(DBFilingLifecycleEvent.created_at.desc())
            .limit(40)
            .all()
        )
        ack = (
            db.query(DBFilingAcknowledgement)
            .filter(
                DBFilingAcknowledgement.case_id == canon.case_id,
                DBFilingAcknowledgement.firm_id == firm_id,
                DBFilingAcknowledgement.is_active == True,  # noqa: E712
            )
            .first()
        )
        if not ack and (canon.filing_status or "") in ("DEFECTIVE_RETURN", "INVALID_UNVERIFIED"):
            ack = (
                db.query(DBFilingAcknowledgement)
                .filter(
                    DBFilingAcknowledgement.case_id == canon.case_id,
                    DBFilingAcknowledgement.firm_id == firm_id,
                )
                .order_by(DBFilingAcknowledgement.recorded_at.desc())
                .first()
            )
        deadline_iso, days_rem, is_ver_overdue = _compute_verification_deadline_info(ack, canon.filing_status or "DRAFT")
        active_approval = next((a for a in approvals if a.is_active and a.action == "APPROVED"), None)
        last_invalidated = next((a for a in approvals if not a.is_active and a.action == "APPROVED" and a.invalidated_at), None)

        validation_report = None
        if canon.last_validation_report_json:
            try:
                validation_report = json.loads(canon.last_validation_report_json)
            except Exception:
                validation_report = None

        snapshot_in_sync = (
            canon.last_validated_snapshot_version == canon.snapshot_version
            and bool(canon.last_validation_passed)
        )
        approval_valid = bool(
            active_approval
            and active_approval.snapshot_version == canon.snapshot_version
            and active_approval.snapshot_hash == canon.snapshot_hash
        )

        return {
            "case_id": canon.case_id,
            "client_id": canon.client_id,
            "client_pan": canon.client_pan,
            "tax_year": canon.tax_year,
            "selected_itr_form": canon.selected_itr_form,
            "filing_status": canon.filing_status or "DRAFT",
            "eri_submission_enabled": False,
            "verification_deadline_date": deadline_iso,
            "days_remaining_for_verification": days_rem,
            "is_verification_overdue": is_ver_overdue,
            "allowed_next_states": sorted(list(ALLOWED_TRANSITIONS.get(canon.filing_status or "DRAFT", set()))),
            "snapshot_version": canon.snapshot_version,
            "snapshot_hash": canon.snapshot_hash,
            "package_version": canon.last_package_version,
            "package_checksum": canon.last_package_checksum,
            "last_validated_snapshot_version": canon.last_validated_snapshot_version,
            "last_validation_passed": bool(canon.last_validation_passed) and snapshot_in_sync,
            "official_schema_verified": bool((validation_report or {}).get("official_schema_verified", False)) and snapshot_in_sync,
            "validation_report": validation_report,
            "approval_valid": approval_valid,
            "active_approval": (
                {
                    "id": active_approval.id,
                    "actor_name": active_approval.actor_name,
                    "actor_role": active_approval.actor_role,
                    "remarks": active_approval.remarks,
                    "snapshot_version": active_approval.snapshot_version,
                    "snapshot_hash": active_approval.snapshot_hash,
                    "package_version": active_approval.package_version,
                    "package_checksum": active_approval.package_checksum,
                    "official_schema_version": active_approval.official_schema_version,
                    "created_at": active_approval.created_at.isoformat() if active_approval.created_at else None,
                }
                if active_approval
                else None
            ),
            "last_invalidated_approval": (
                {
                    "id": last_invalidated.id,
                    "actor_name": last_invalidated.actor_name,
                    "snapshot_version": last_invalidated.snapshot_version,
                    "invalidated_at": last_invalidated.invalidated_at.isoformat() if last_invalidated.invalidated_at else None,
                    "invalidation_reason": last_invalidated.invalidation_reason,
                }
                if last_invalidated
                else None
            ),
            "approval_history": [
                {
                    "id": a.id,
                    "action": a.action,
                    "actor_name": a.actor_name,
                    "actor_role": a.actor_role,
                    "remarks": a.remarks,
                    "snapshot_version": a.snapshot_version,
                    "snapshot_hash": a.snapshot_hash,
                    "package_checksum": a.package_checksum,
                    "official_schema_version": a.official_schema_version,
                    "is_active": a.is_active,
                    "invalidated_at": a.invalidated_at.isoformat() if a.invalidated_at else None,
                    "invalidation_reason": a.invalidation_reason,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                }
                for a in approvals
            ],
            "lifecycle_events": [
                {
                    "id": e.id,
                    "from_status": e.from_status,
                    "to_status": e.to_status,
                    "snapshot_version": e.snapshot_version,
                    "package_checksum": e.package_checksum,
                    "actor_name": e.actor_name,
                    "actor_role": e.actor_role,
                    "remarks": e.remarks,
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in events
            ],
            "acknowledgement": (
                {
                    "id": ack.id,
                    "acknowledgement_number": ack.acknowledgement_number,
                    "submission_date": ack.submission_date,
                    "submission_mode": ack.submission_mode,
                    "filing_type": ack.filing_type,
                    "verification_status": ack.verification_status,
                    "verification_mode": ack.verification_mode,
                    "verification_date": ack.verification_date,
                    "verification_deadline_date": deadline_iso,
                    "days_remaining_for_verification": days_rem,
                    "is_verification_overdue": is_ver_overdue,
                    "transaction_id": getattr(ack, "transaction_id", None),
                    "verified_by": getattr(ack, "verified_by", None),
                    "verified_by_id": getattr(ack, "verified_by_id", None),
                    "portal_outcome_confirmed": bool(getattr(ack, "portal_outcome_confirmed", False)),
                    "condonation_requested_at": getattr(ack, "condonation_requested_at", None),
                    "condonation_reason": getattr(ack, "condonation_reason", None),
                    "condonation_decision": getattr(ack, "condonation_decision", None),
                    "condonation_decision_date": getattr(ack, "condonation_decision_date", None),
                    "condonation_evidence_ref": getattr(ack, "condonation_evidence_ref", None),
                    "late_filing_consequences": getattr(ack, "late_filing_consequences", None),
                    "evidence_source": getattr(ack, "evidence_source", None),
                    "reviewed_by": getattr(ack, "reviewed_by", None),
                    "reviewed_at": getattr(ack, "reviewed_at", None),
                    "evidence_checksum": getattr(ack, "evidence_checksum", None),
                    "pdf_cross_check": json.loads(ack.pdf_cross_check_json) if getattr(ack, "pdf_cross_check_json", None) else None,
                    "is_manual_ca_attestation": True,
                    "defect_notice_ref": getattr(ack, "defect_notice_ref", None),
                    "verification_remarks": ack.verification_remarks,
                    "snapshot_version": ack.snapshot_version,
                    "package_checksum": ack.package_checksum,
                    "itrv_file_name": ack.itrv_file_name,
                    "itrv_file_sha256": ack.itrv_file_sha256,
                    "itrv_file_size": ack.itrv_file_size,
                    "recorded_by": ack.recorded_by,
                    "recorded_at": ack.recorded_at.isoformat() if ack.recorded_at else None,
                }
                if ack
                else None
            ),
        }

    @classmethod
    def validate_and_persist_package(
        cls,
        db: Session,
        firm_id: str,
        client_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
        force_refresh_sources: bool = True,
    ) -> Tuple[FilingPreparationPackage, Dict[str, Any]]:
        canon, tc, pkg, _ = _build_package_for_case(
            db,
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            force_refresh_sources=force_refresh_sources,
        )
        if canon.filing_status in SUBMITTED_OR_TERMINAL_STATES:
            raise LifecycleTransitionError(
                409,
                f"Cannot re-validate or alter filing package after external submission (current status: {canon.filing_status}).",
            )

        off_rep = pkg.official_schema_report
        assert off_rep is not None

        # Step through VALIDATION_PENDING if currently pre-validation
        cur_status = canon.filing_status or "DRAFT"
        if cur_status in ("DRAFT", "VALIDATION_FAILED", "REJECTED"):
            _transition_state(
                db,
                canon,
                "VALIDATION_PENDING",
                actor_id=actor_id,
                actor_name=actor_name,
                actor_role=actor_role,
                remarks=f"Running official CBDT schema validation ({off_rep.official_schema_version}) on snapshot v{canon.snapshot_version}.",
                package_checksum=pkg.package_checksum,
            )

        canon.last_validated_snapshot_version = canon.snapshot_version
        canon.last_validation_passed = bool(off_rep.passed)
        canon.last_validation_report_json = json.dumps(off_rep.model_dump())
        canon.last_package_version = pkg.package_version
        canon.last_package_checksum = pkg.package_checksum

        # Check if an existing CA Partner approval now mismatches checksum
        active_approval = (
            db.query(DBFilingApproval)
            .filter(
                DBFilingApproval.case_id == canon.case_id,
                DBFilingApproval.firm_id == firm_id,
                DBFilingApproval.is_active == True,  # noqa: E712
                DBFilingApproval.action == "APPROVED",
            )
            .first()
        )
        if active_approval and (
            active_approval.snapshot_version != canon.snapshot_version
            or active_approval.snapshot_hash != canon.snapshot_hash
            or active_approval.package_checksum != pkg.package_checksum
        ):
            invalidate_active_approvals_if_drifted(
                db,
                canon,
                actor_id=actor_id,
                actor_name=actor_name,
                actor_role=actor_role,
                reason="Package validation detected canonical/checksum change after prior Partner approval; fresh review required.",
            )

        # Target transition after validation
        if not off_rep.passed:
            _transition_state(
                db,
                canon,
                "VALIDATION_FAILED",
                actor_id=actor_id,
                actor_name=actor_name,
                actor_role=actor_role,
                remarks=off_rep.ca_readable_summary,
                package_checksum=pkg.package_checksum,
            )
        elif canon.filing_status in ("VALIDATION_PENDING", "DRAFT", "VALIDATION_FAILED"):
            _transition_state(
                db,
                canon,
                "READY_FOR_CA_REVIEW",
                actor_id=actor_id,
                actor_name=actor_name,
                actor_role=actor_role,
                remarks=f"Official schema & arithmetic validation passed ({off_rep.official_schema_version}). Package READY for Partner review.",
                package_checksum=pkg.package_checksum,
            )

        TaxpayerRepository(db).save_filing_package(
            pan=canon.client_pan,
            filing_package_data=pkg.model_dump(),
            client_id=canon.client_id,
            firm_id=firm_id,
            case_id=canon.case_id,
        )
        TaxpayerRepository(db).add_audit_log(
            firm_id=firm_id,
            case_id=canon.case_id,
            actor=f"{actor_name} ({actor_role})",
            action="OFFICIAL_SCHEMA_VALIDATED" if off_rep.passed else "OFFICIAL_SCHEMA_VALIDATION_FAILED",
            pan=canon.client_pan,
            details=off_rep.ca_readable_summary,
            category="Validation",
        )
        db.commit()
        return pkg, cls.get_governance_state(db, firm_id, canon.case_id)

    @classmethod
    def submit_for_partner_review(
        cls,
        db: Session,
        firm_id: str,
        client_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
        remarks: str = "Prepared return submitted for CA Partner review.",
    ) -> Dict[str, Any]:
        if actor_role not in ("CA_PARTNER", "CA_STAFF"):
            raise LifecycleTransitionError(403, "Only authorised CA staff or CA Partner can submit a return for Partner review.")

        pkg, gov = cls.validate_and_persist_package(
            db, firm_id=firm_id, client_id=client_id, case_id=case_id,
            actor_id=actor_id, actor_name=actor_name, actor_role=actor_role, force_refresh_sources=True,
        )
        off_rep = pkg.official_schema_report
        assert off_rep is not None
        if not off_rep.can_mark_ready:
            raise LifecycleTransitionError(
                422,
                f"Cannot submit package for CA Partner review while mandatory validations fail: {off_rep.ca_readable_summary}",
                payload={"validation_report": off_rep.model_dump(), "governance": gov},
            )

        canon = db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.case_id == case_id, DBCanonicalTaxCase.firm_id == firm_id).first()
        app_row = DBFilingApproval(
            id=f"app-{uuid.uuid4().hex[:14]}",
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            tax_year=canon.tax_year,
            selected_itr_form=canon.selected_itr_form,
            snapshot_version=canon.snapshot_version,
            snapshot_hash=canon.snapshot_hash or "",
            package_version=pkg.package_version,
            package_checksum=pkg.package_checksum,
            official_schema_version=off_rep.official_schema_version,
            official_schema_verified=off_rep.official_schema_verified,
            action="SUBMITTED_FOR_REVIEW",
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            remarks=(remarks or "Prepared return submitted for CA Partner review.").strip(),
            is_active=True,
        )
        db.add(app_row)
        db.commit()
        return cls.get_governance_state(db, firm_id, case_id)

    @classmethod
    def partner_approve(
        cls,
        db: Session,
        firm_id: str,
        client_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
        remarks: str,
    ) -> Dict[str, Any]:
        if actor_role != "CA_PARTNER":
            raise LifecycleTransitionError(403, "Governance Gate: Only an authorised CA Partner (`CA_PARTNER`) can sign off and approve a filing package.")

        clean_remarks = str(remarks or "").strip()
        if len(clean_remarks) < 5:
            raise LifecycleTransitionError(400, "Mandatory CA Partner approval remarks are required (minimum 5 characters).")

        canon, tc, pkg, _ = _build_package_for_case(
            db, firm_id=firm_id, client_id=client_id, case_id=case_id,
            actor_id=actor_id, actor_name=actor_name, actor_role=actor_role, force_refresh_sources=True,
        )
        if canon.filing_status in SUBMITTED_OR_TERMINAL_STATES:
            raise LifecycleTransitionError(409, f"Case is already in post-submission status '{canon.filing_status}'.")
        if canon.filing_status != "READY_FOR_CA_REVIEW":
            raise LifecycleTransitionError(
                400,
                f"Cannot approve from status '{canon.filing_status}'. Package must pass official CBDT schema validation and be in 'READY_FOR_CA_REVIEW'.",
            )

        off_rep = pkg.official_schema_report
        assert off_rep is not None
        if not off_rep.can_mark_ready or not off_rep.official_schema_verified:
            canon.last_validation_passed = False
            canon.last_validation_report_json = json.dumps(off_rep.model_dump())
            _transition_state(
                db, canon, "VALIDATION_FAILED",
                actor_id=actor_id, actor_name=actor_name, actor_role=actor_role,
                remarks="Approval blocked: live re-check failed official CBDT schema or arithmetic validations.",
                package_checksum=pkg.package_checksum,
            )
            db.commit()
            raise LifecycleTransitionError(
                422,
                f"Partner approval BLOCKED: {off_rep.ca_readable_summary}",
                payload={"validation_report": off_rep.model_dump()},
            )

        if (
            canon.last_validated_snapshot_version != canon.snapshot_version
            or canon.last_package_checksum != pkg.package_checksum
        ):
            raise LifecycleTransitionError(
                409,
                "Snapshot or package checksum changed since last validation. Re-run official validation before Partner approval.",
            )

        now = datetime.now(timezone.utc)
        # Deactivate prior approvals on this case
        prior = (
            db.query(DBFilingApproval)
            .filter(
                DBFilingApproval.case_id == canon.case_id,
                DBFilingApproval.firm_id == firm_id,
                DBFilingApproval.is_active == True,  # noqa: E712
            )
            .all()
        )
        for p in prior:
            p.is_active = False
            if p.action == "APPROVED" and not p.invalidated_at:
                p.invalidated_at = now
                p.invalidation_reason = "Superseded by newer Partner approval."

        app_row = DBFilingApproval(
            id=f"app-{uuid.uuid4().hex[:14]}",
            firm_id=firm_id,
            client_id=canon.client_id,
            case_id=canon.case_id,
            tax_year=canon.tax_year,
            selected_itr_form=canon.selected_itr_form,
            snapshot_version=canon.snapshot_version,
            snapshot_hash=canon.snapshot_hash or "",
            package_version=pkg.package_version,
            package_checksum=pkg.package_checksum,
            official_schema_version=off_rep.official_schema_version,
            official_schema_verified=True,
            action="APPROVED",
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            remarks=clean_remarks,
            is_active=True,
            created_at=now,
        )
        db.add(app_row)

        canon.approved_snapshot_version = canon.snapshot_version
        canon.approved_snapshot_hash = canon.snapshot_hash
        canon.approved_package_checksum = pkg.package_checksum
        canon.last_validation_passed = True
        canon.last_validation_report_json = json.dumps(off_rep.model_dump())

        _transition_state(
            db,
            canon,
            "CA_APPROVED",
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            remarks=clean_remarks,
            package_checksum=pkg.package_checksum,
            metadata={
                "approval_id": app_row.id,
                "snapshot_version": canon.snapshot_version,
                "snapshot_hash": canon.snapshot_hash,
                "package_checksum": pkg.package_checksum,
            },
        )

        # Sync DBTaxComputation & DBTaxCase cleanly
        comp = (
            db.query(DBTaxComputation)
            .filter(DBTaxComputation.case_id == canon.case_id, DBTaxComputation.firm_id == firm_id)
            .order_by(DBTaxComputation.created_at.desc())
            .first()
        )
        if comp:
            comp.is_ca_approved = True
            comp.ca_review_status = "APPROVED"
            comp.ca_approver = actor_name
            comp.approved_at = now
            comp.ca_sign_off_hash = pkg.package_checksum[:24]
            comp.ca_notes = clean_remarks
        tc.ca_review_status = "APPROVED"
        tc.workflow_status = "CA_APPROVED"

        TaxpayerRepository(db).add_audit_log(
            firm_id=firm_id,
            case_id=canon.case_id,
            actor=f"{actor_name} ({actor_role})",
            action="PARTNER_APPROVAL_GRANTED",
            pan=canon.client_pan,
            details=(
                f"CA Partner approved {canon.selected_itr_form} (AY {canon.tax_year}) "
                f"bound to snapshot v{canon.snapshot_version} / checksum {pkg.package_checksum[:12]}... Remarks: {clean_remarks}"
            ),
            category="Governance",
        )
        db.commit()
        return cls.get_governance_state(db, firm_id, canon.case_id)

    @classmethod
    def partner_return_or_reject(
        cls,
        db: Session,
        firm_id: str,
        client_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
        action: str,  # "RETURN" | "REJECT"
        remarks: str,
    ) -> Dict[str, Any]:
        if actor_role != "CA_PARTNER":
            raise LifecycleTransitionError(403, "Governance Gate: Only an authorised CA Partner (`CA_PARTNER`) can return or reject a filing package.")

        clean_remarks = str(remarks or "").strip()
        if len(clean_remarks) < 5:
            raise LifecycleTransitionError(400, f"Mandatory remarks are required when trying to {action.lower()} a return (minimum 5 characters).")

        canon = db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.case_id == case_id, DBCanonicalTaxCase.firm_id == firm_id).first()
        if not canon:
            raise LifecycleTransitionError(404, f"Canonical tax case '{case_id}' not found.")

        act_norm = action.upper().strip()
        if canon.filing_status in VERIFIED_TERMINAL_STATES:
            raise LifecycleTransitionError(409, f"Cannot return or reject an already verified filing ('{canon.filing_status}').")
        if act_norm == "RETURN" and canon.filing_status in (
            "EXTERNALLY_SUBMITTED",
            "AWAITING_VERIFICATION",
            "VERIFICATION_OVERDUE",
            "CONDONATION_PENDING",
        ):
            raise LifecycleTransitionError(409, "Cannot return an active submitted return to DRAFT. Record Defective Notice u/s 139(9), Invalid/Unverified, or Reject first.")

        now = datetime.now(timezone.utc)
        active_acks = (
            db.query(DBFilingAcknowledgement)
            .filter(
                DBFilingAcknowledgement.case_id == case_id,
                DBFilingAcknowledgement.firm_id == firm_id,
                DBFilingAcknowledgement.is_active == True,  # noqa: E712
            )
            .all()
        )
        for existing_ack in active_acks:
            existing_ack.is_active = False
        active = (
            db.query(DBFilingApproval)
            .filter(DBFilingApproval.case_id == case_id, DBFilingApproval.firm_id == firm_id, DBFilingApproval.is_active == True)  # noqa: E712
            .all()
        )
        for a in active:
            a.is_active = False
            if a.action == "APPROVED" and not a.invalidated_at:
                a.invalidated_at = now
                a.invalidation_reason = f"Partner {act_norm.lower()}ed return: {clean_remarks}"

        app_row = DBFilingApproval(
            id=f"app-{uuid.uuid4().hex[:14]}",
            firm_id=firm_id,
            client_id=canon.client_id,
            case_id=canon.case_id,
            tax_year=canon.tax_year,
            selected_itr_form=canon.selected_itr_form,
            snapshot_version=canon.snapshot_version,
            snapshot_hash=canon.snapshot_hash or "",
            package_version=canon.last_package_version or f"PKG-V{canon.snapshot_version}",
            package_checksum=canon.last_package_checksum or "",
            official_schema_version="CBDT",
            official_schema_verified=False,
            action="REJECTED" if act_norm == "REJECT" else "RETURNED",
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            remarks=clean_remarks,
            is_active=False,
            created_at=now,
        )
        db.add(app_row)

        canon.approved_snapshot_version = None
        canon.approved_snapshot_hash = None
        canon.approved_package_checksum = None
        target = "REJECTED" if act_norm == "REJECT" else "DRAFT"
        _transition_state(
            db, canon, target,
            actor_id=actor_id, actor_name=actor_name, actor_role=actor_role,
            remarks=clean_remarks,
        )

        comp = db.query(DBTaxComputation).filter(DBTaxComputation.case_id == canon.case_id, DBTaxComputation.firm_id == firm_id).order_by(DBTaxComputation.created_at.desc()).first()
        if comp:
            comp.is_ca_approved = False
            comp.ca_review_status = "REJECTED" if act_norm == "REJECT" else "RETURNED_FOR_CORRECTION"
            comp.ca_return_reason = clean_remarks if act_norm == "RETURN" else None
            comp.ca_notes = clean_remarks
        tc = db.query(DBTaxCase).filter(DBTaxCase.id == canon.case_id, DBTaxCase.firm_id == firm_id).first()
        if tc:
            tc.ca_review_status = "REJECTED" if act_norm == "REJECT" else "RETURNED_FOR_CORRECTION"
            if act_norm == "REJECT":
                tc.workflow_status = "REJECTED"

        TaxpayerRepository(db).add_audit_log(
            firm_id=firm_id,
            case_id=canon.case_id,
            actor=f"{actor_name} ({actor_role})",
            action=f"PARTNER_FILING_{act_norm}ED",
            pan=canon.client_pan,
            details=clean_remarks,
            category="Governance",
        )
        db.commit()
        return cls.get_governance_state(db, firm_id, canon.case_id)

    @classmethod
    def _assert_active_partner_approval(cls, db: Session, canon: DBCanonicalTaxCase) -> Tuple[DBFilingApproval, FilingPreparationPackage]:
        active = (
            db.query(DBFilingApproval)
            .filter(
                DBFilingApproval.case_id == canon.case_id,
                DBFilingApproval.firm_id == canon.firm_id,
                DBFilingApproval.is_active == True,  # noqa: E712
                DBFilingApproval.action == "APPROVED",
            )
            .first()
        )
        _, _, pkg, _ = _build_package_for_case(
            db, firm_id=canon.firm_id, client_id=canon.client_id, case_id=canon.case_id,
            actor_id="system-check", actor_name="Governance Gate", actor_role="SYSTEM", force_refresh_sources=True,
        )
        if not active:
            raise LifecycleTransitionError(400, "No active CA Partner approval exists for this filing package.")
        if (
            active.snapshot_version != canon.snapshot_version
            or active.snapshot_hash != canon.snapshot_hash
            or active.package_checksum != pkg.package_checksum
        ):
            invalidate_active_approvals_if_drifted(
                db, canon, actor_id="system-gate", actor_name="Governance Gate", actor_role="SYSTEM",
                reason="Detected snapshot or package checksum drift from approved version; approval automatically invalidated.",
            )
            db.commit()
            raise LifecycleTransitionError(
                409,
                "Canonical tax data or package checksum changed since Partner approval. Approval invalidated — re-validate and obtain fresh CA Partner sign-off.",
            )
        return active, pkg

    @classmethod
    def mark_ready_for_filing(
        cls,
        db: Session,
        firm_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
        remarks: str = "Released approved package for offline e-Filing preparation.",
    ) -> Dict[str, Any]:
        if actor_role not in ("CA_PARTNER", "CA_STAFF"):
            raise LifecycleTransitionError(403, "Only authorised CA staff or CA Partner can release an approved package for filing.")

        canon = db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.case_id == case_id, DBCanonicalTaxCase.firm_id == firm_id).first()
        if not canon:
            raise LifecycleTransitionError(404, f"Canonical tax case '{case_id}' not found.")
        if canon.filing_status != "CA_APPROVED":
            raise LifecycleTransitionError(400, f"Case must be in 'CA_APPROVED' state before releasing to 'READY_FOR_FILING' (current: {canon.filing_status}).")

        _, pkg = cls._assert_active_partner_approval(db, canon)
        _transition_state(
            db, canon, "READY_FOR_FILING",
            actor_id=actor_id, actor_name=actor_name, actor_role=actor_role,
            remarks=remarks, package_checksum=pkg.package_checksum,
        )
        TaxpayerRepository(db).add_audit_log(
            firm_id=firm_id,
            case_id=canon.case_id,
            actor=f"{actor_name} ({actor_role})",
            action="MARKED_READY_FOR_FILING",
            pan=canon.client_pan,
            details=f"Released approved package {pkg.package_version} ({pkg.package_checksum[:12]}...) to READY_FOR_FILING.",
            category="Filing Lifecycle",
        )
        db.commit()
        return cls.get_governance_state(db, firm_id, canon.case_id)

    @classmethod
    def export_offline_utility_json(
        cls,
        db: Session,
        firm_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
    ) -> Tuple[Dict[str, Any], str, str, Dict[str, Any]]:
        if actor_role not in ("CA_PARTNER", "CA_STAFF"):
            raise LifecycleTransitionError(403, "Only authorised CA staff or CA Partner can export official offline filing JSON.")

        canon = db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.case_id == case_id, DBCanonicalTaxCase.firm_id == firm_id).first()
        if not canon:
            raise LifecycleTransitionError(404, f"Canonical tax case '{case_id}' not found.")
        if canon.filing_status not in ("READY_FOR_FILING", "EXPORTED_FOR_OFFLINE_UTILITY"):
            raise LifecycleTransitionError(
                400,
                f"Official offline utility JSON export requires 'READY_FOR_FILING' status after CA Partner approval (current: {canon.filing_status}).",
            )

        _, pkg = cls._assert_active_partner_approval(db, canon)
        _transition_state(
            db, canon, "EXPORTED_FOR_OFFLINE_UTILITY",
            actor_id=actor_id, actor_name=actor_name, actor_role=actor_role,
            remarks=(
                "Downloaded official CBDT offline utility JSON package. "
                "NOTE: Download does NOT submit the return to incometax.gov.in."
            ),
            package_checksum=pkg.package_checksum,
        )
        TaxpayerRepository(db).add_audit_log(
            firm_id=firm_id,
            case_id=canon.case_id,
            actor=f"{actor_name} ({actor_role})",
            action="EXPORTED_FOR_OFFLINE_UTILITY",
            pan=canon.client_pan,
            details=f"Exported official CBDT JSON {pkg.package_version} ({pkg.package_checksum[:12]}...) for offline utility upload. Return NOT yet submitted.",
            category="Filing Lifecycle",
        )
        db.commit()
        form_short = canon.selected_itr_form.split(" ")[0]
        filename = f"{form_short}_{canon.client_pan}_AY{canon.tax_year}_OFFICIAL_PORTAL_V{canon.snapshot_version}.json"
        return pkg.official_cbdt_json, filename, pkg.package_checksum, cls.get_governance_state(db, firm_id, canon.case_id)

    @classmethod
    def record_external_submission(
        cls,
        db: Session,
        firm_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
        acknowledgement_number: str,
        submission_date: str,
        submission_mode: str = "INCOME_TAX_PORTAL_OFFLINE_JSON",
        filing_type: str = "ORIGINAL_139_1",
        remarks: str = "",
        move_to_awaiting_verification: bool = False,
    ) -> Dict[str, Any]:
        if actor_role not in ("CA_PARTNER", "CA_STAFF"):
            raise LifecycleTransitionError(403, "Only authorised CA Partner or assigned staff can record external portal submission details.")

        ack_clean = str(acknowledgement_number or "").strip()
        if not re.match(r"^[0-9]{15}$", ack_clean):
            raise LifecycleTransitionError(400, "Official CBDT Acknowledgement Number must be an exact 15-digit numeric string.")
        date_clean = str(submission_date or "").strip()
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_clean):
            raise LifecycleTransitionError(400, "Submission date must use ISO format YYYY-MM-DD.")

        canon = db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.case_id == case_id, DBCanonicalTaxCase.firm_id == firm_id).first()
        if not canon:
            raise LifecycleTransitionError(404, f"Canonical tax case '{case_id}' not found.")

        # Duplicate filing prevention checks (case level, PAN+AY level, and unique ack number)
        existing_for_case = (
            db.query(DBFilingAcknowledgement)
            .filter(
                DBFilingAcknowledgement.case_id == canon.case_id,
                DBFilingAcknowledgement.firm_id == firm_id,
                DBFilingAcknowledgement.is_active == True,  # noqa: E712
            )
            .first()
        )
        if existing_for_case:
            raise LifecycleTransitionError(
                409,
                f"Duplicate filing blocked: active submission Ack '{existing_for_case.acknowledgement_number}' already recorded for this case.",
            )
        existing_pan_ay = (
            db.query(DBFilingAcknowledgement)
            .filter(
                DBFilingAcknowledgement.firm_id == firm_id,
                DBFilingAcknowledgement.client_pan == canon.client_pan,
                DBFilingAcknowledgement.tax_year == canon.tax_year,
                DBFilingAcknowledgement.is_active == True,  # noqa: E712
            )
            .first()
        )
        if existing_pan_ay:
            raise LifecycleTransitionError(
                409,
                f"Duplicate filing blocked: PAN {canon.client_pan} already has active filing Ack '{existing_pan_ay.acknowledgement_number}' for AY {canon.tax_year}.",
            )
        dup_ack = db.query(DBFilingAcknowledgement).filter(DBFilingAcknowledgement.acknowledgement_number == ack_clean).first()
        if dup_ack:
            raise LifecycleTransitionError(409, f"Acknowledgement number '{ack_clean}' is already recorded on another filing.")

        if canon.filing_status not in ("READY_FOR_FILING", "EXPORTED_FOR_OFFLINE_UTILITY"):
            raise LifecycleTransitionError(
                400,
                f"Cannot record external portal submission from '{canon.filing_status}'. Package must first be approved and released ('READY_FOR_FILING' or 'EXPORTED_FOR_OFFLINE_UTILITY').",
            )

        _, pkg = cls._assert_active_partner_approval(db, canon)
        try:
            sub_dt = datetime.strptime(date_clean, "%Y-%m-%d").date()
        except ValueError:
            raise LifecycleTransitionError(400, f"Invalid calendar submission date '{date_clean}'.")
        deadline_date_str = (sub_dt + timedelta(days=VERIFICATION_DEADLINE_DAYS)).isoformat()

        ack_row = DBFilingAcknowledgement(
            id=f"ack-{uuid.uuid4().hex[:14]}",
            firm_id=firm_id,
            client_id=canon.client_id,
            case_id=canon.case_id,
            client_pan=canon.client_pan,
            tax_year=canon.tax_year,
            selected_itr_form=canon.selected_itr_form,
            snapshot_version=canon.snapshot_version,
            package_checksum=pkg.package_checksum,
            acknowledgement_number=ack_clean,
            submission_date=date_clean,
            submission_mode=submission_mode or "INCOME_TAX_PORTAL_OFFLINE_JSON",
            filing_type=filing_type or "ORIGINAL_139_1",
            verification_status="AWAITING_VERIFICATION",
            verification_deadline_date=deadline_date_str,
            recorded_by=f"{actor_name} ({actor_role})",
        )
        db.add(ack_row)

        note_txt = (remarks or "").strip() or f"External portal submission recorded: Ack {ack_clean} on {date_clean} via {ack_row.submission_mode}."
        _transition_state(
            db, canon, "EXTERNALLY_SUBMITTED",
            actor_id=actor_id, actor_name=actor_name, actor_role=actor_role,
            remarks=note_txt, package_checksum=pkg.package_checksum,
            metadata={"acknowledgement_number": ack_clean, "submission_date": date_clean},
        )
        if move_to_awaiting_verification:
            _transition_state(
                db, canon, "AWAITING_VERIFICATION",
                actor_id=actor_id, actor_name=actor_name, actor_role=actor_role,
                remarks=f"Return submitted externally; awaiting 30-day statutory e-Verification (Ack {ack_clean}).",
                package_checksum=pkg.package_checksum,
            )

        tc = db.query(DBTaxCase).filter(DBTaxCase.id == canon.case_id, DBTaxCase.firm_id == firm_id).first()
        if tc:
            tc.workflow_status = canon.filing_status

        TaxpayerRepository(db).add_audit_log(
            firm_id=firm_id,
            case_id=canon.case_id,
            actor=f"{actor_name} ({actor_role})",
            action="EXTERNAL_FILING_RECORDED",
            pan=canon.client_pan,
            details=note_txt,
            category="Filing Lifecycle",
        )
        db.commit()
        return cls.get_governance_state(db, firm_id, canon.case_id)

    @classmethod
    def attach_acknowledgement_pdf(
        cls,
        db: Session,
        firm_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
        filename: str,
        file_bytes: bytes,
    ) -> Dict[str, Any]:
        if actor_role not in ("CA_PARTNER", "CA_STAFF"):
            raise LifecycleTransitionError(403, "Only authorised CA staff or CA Partner can upload ITR-V acknowledgement PDFs.")
        if not file_bytes or len(file_bytes) > 10 * 1024 * 1024:
            raise LifecycleTransitionError(400, "ITR-V acknowledgement file must be between 1 byte and 10 MB.")
        if not file_bytes[:5].startswith(b"%PDF-"):
            raise LifecycleTransitionError(400, "Invalid ITR-V evidence file: uploaded file must be a genuine PDF document (%PDF- header required).")

        ack = (
            db.query(DBFilingAcknowledgement)
            .filter(
                DBFilingAcknowledgement.case_id == case_id,
                DBFilingAcknowledgement.firm_id == firm_id,
                DBFilingAcknowledgement.is_active == True,  # noqa: E712
            )
            .first()
        )
        if not ack:
            raise LifecycleTransitionError(
                400,
                "Record external submission details (15-digit Acknowledgement No & date) before attaching the ITR-V PDF receipt.",
            )

        cross_check = _cross_check_acknowledgement_pdf(
            file_bytes,
            expected_pan=ack.client_pan,
            expected_ack_no=ack.acknowledgement_number,
            expected_ay=ack.tax_year,
            expected_submission_date=ack.submission_date,
        )

        safe_name = sanitize_filename(filename or "ITRV_Acknowledgement.pdf")
        try:
            from .storage_service import get_firm_retention_policy
            firm_policy = get_firm_retention_policy(db, firm_id)
            storage_meta = PrivateStorageService.save_private_file(
                data=file_bytes,
                firm_id=firm_id,
                client_id=ack.client_id or ack.client_pan,
                case_id=case_id,
                bucket="acknowledgements",
                filename=f"{ack.acknowledgement_number}_{safe_name}",
                assessment_year=ack.tax_year,
                document_category="ITR_V_ACKNOWLEDGEMENT",
                firm_policy=firm_policy,
            )
        except StorageIntegrityError as exc:
            raise LifecycleTransitionError(exc.status_code, exc.detail)

        now_iso = datetime.now(timezone.utc).isoformat()
        sha256 = storage_meta["sha256"]
        ack.itrv_file_name = safe_name
        ack.itrv_file_sha256 = sha256
        ack.itrv_file_size = storage_meta["size_bytes"]
        ack.itrv_storage_path = storage_meta["storage_path"]
        ack.storage_encrypted = bool(storage_meta["storage_encrypted"])
        ack.retention_until = storage_meta["retention_until"]
        ack.evidence_checksum = sha256
        ack.evidence_source = "CA_UPLOADED_ITRV_PDF"
        ack.reviewed_by = f"{actor_name} ({actor_role})"
        ack.reviewed_at = now_iso
        ack.pdf_cross_check_json = json.dumps(cross_check)
        ack.updated_at = datetime.now(timezone.utc)

        TaxpayerRepository(db).add_audit_log(
            firm_id=firm_id,
            case_id=case_id,
            actor=f"{actor_name} ({actor_role})",
            action="ITRV_ACKNOWLEDGEMENT_ATTACHED",
            pan=ack.client_pan,
            details=(
                f"Attached ITR-V evidence PDF '{safe_name}' (SHA-256: {sha256}, "
                f"CrossCheck={cross_check.get('status')}, Encrypted={ack.storage_encrypted}) for Ack {ack.acknowledgement_number}."
            ),
            category="Filing Evidence",
        )
        db.commit()
        return cls.get_governance_state(db, firm_id, case_id)

    @classmethod
    def read_acknowledgement_pdf(
        cls,
        db: Session,
        firm_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
    ) -> Tuple[bytes, DBFilingAcknowledgement]:
        ack = (
            db.query(DBFilingAcknowledgement)
            .filter(
                DBFilingAcknowledgement.case_id == case_id,
                DBFilingAcknowledgement.firm_id == firm_id,
                DBFilingAcknowledgement.is_active == True,  # noqa: E712
            )
            .first()
        )
        if not ack or not ack.itrv_storage_path:
            raise LifecycleTransitionError(404, "No ITR-V acknowledgement PDF attached to this tax case.")

        try:
            pdf_bytes = PrivateStorageService.read_private_file(
                storage_path=ack.itrv_storage_path,
                expected_sha256=ack.itrv_file_sha256,
                is_encrypted=bool(getattr(ack, "storage_encrypted", False)),
            )
        except StorageIntegrityError as exc:
            raise LifecycleTransitionError(exc.status_code, exc.detail)

        TaxpayerRepository(db).add_audit_log(
            firm_id=firm_id,
            case_id=case_id,
            actor=f"{actor_name} ({actor_role})",
            action="ITRV_ACKNOWLEDGEMENT_DOWNLOADED",
            pan=ack.client_pan,
            details=f"Downloaded ITR-V PDF receipt '{ack.itrv_file_name}' (Ack {ack.acknowledgement_number}) after SHA-256 verification.",
            category="Filing Evidence",
        )
        db.commit()
        return pdf_bytes, ack

    @classmethod
    def record_verification_status(
        cls,
        db: Session,
        firm_id: str,
        case_id: str,
        actor_id: str,
        actor_name: str,
        actor_role: str,
        target_status: str,  # AWAITING_VERIFICATION | VERIFIED_ON_TIME | VERIFIED_LATE | VERIFICATION_OVERDUE | CONDONATION_PENDING | DEFECTIVE_RETURN | INVALID_UNVERIFIED | REJECTED
        verification_mode: str = "AADHAAR_OTP",
        verification_date: Optional[str] = None,
        transaction_id: Optional[str] = None,
        portal_outcome_confirmed: bool = False,
        evidence_source: str = "CA_REVIEWED_PORTAL_RECEIPT",
        evidence_checksum: Optional[str] = None,
        late_filing_consequences: Optional[str] = None,
        condonation_approved: bool = False,
        condonation_reason: Optional[str] = None,
        condonation_decision: Optional[str] = None,
        condonation_decision_date: Optional[str] = None,
        condonation_evidence_ref: Optional[str] = None,
        defect_notice_ref: Optional[str] = None,
        remarks: str = "",
    ) -> Dict[str, Any]:
        if actor_role not in ("CA_PARTNER", "CA_STAFF"):
            raise LifecycleTransitionError(403, "Only authorised CA Partner or staff can update filing e-verification status.")

        t_stat = str(target_status or "").upper().strip()
        if t_stat == "VERIFIED":
            raise LifecycleTransitionError(
                400,
                "Use explicit status 'VERIFIED_ON_TIME' (verified <= 30 days) or 'VERIFIED_LATE' (> 30 days with recorded late-filing consequences or condonation). Manual attestation is not automatic portal verification.",
            )

        allowed_targets = (
            "AWAITING_VERIFICATION",
            "VERIFIED_ON_TIME",
            "VERIFIED_LATE",
            "VERIFICATION_OVERDUE",
            "CONDONATION_PENDING",
            "DEFECTIVE_RETURN",
            "INVALID_UNVERIFIED",
            "REJECTED",
        )
        if t_stat not in allowed_targets:
            raise LifecycleTransitionError(
                400,
                f"Target verification status must be one of {', '.join(allowed_targets)}.",
            )

        canon = db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.case_id == case_id, DBCanonicalTaxCase.firm_id == firm_id).first()
        if not canon:
            raise LifecycleTransitionError(404, f"Canonical tax case '{case_id}' not found.")

        ack = (
            db.query(DBFilingAcknowledgement)
            .filter(
                DBFilingAcknowledgement.case_id == canon.case_id,
                DBFilingAcknowledgement.firm_id == firm_id,
                DBFilingAcknowledgement.is_active == True,  # noqa: E712
            )
            .first()
        )
        if not ack and (canon.filing_status or "") in (
            "DEFECTIVE_RETURN",
            "INVALID_UNVERIFIED",
            "VERIFICATION_OVERDUE",
            "CONDONATION_PENDING",
        ):
            ack = (
                db.query(DBFilingAcknowledgement)
                .filter(
                    DBFilingAcknowledgement.case_id == canon.case_id,
                    DBFilingAcknowledgement.firm_id == firm_id,
                )
                .order_by(DBFilingAcknowledgement.recorded_at.desc())
                .first()
            )
        if not ack:
            raise LifecycleTransitionError(400, "Cannot record e-verification status without an active recorded portal submission.")

        clean_remarks = str(remarks or "").strip()
        clean_tx_id = str(transaction_id or "").strip()
        clean_cond_reason = str(condonation_reason or ack.condonation_reason or "").strip()
        clean_cond_dec = str(condonation_decision or ("APPROVED" if condonation_approved else ack.condonation_decision or "")).upper().strip() or None
        clean_cond_dec_date = str(condonation_decision_date or ack.condonation_decision_date or "").strip()[:10] or None
        clean_cond_ev_ref = str(condonation_evidence_ref or ack.condonation_evidence_ref or "").strip() or None
        clean_conseq = str(late_filing_consequences or ack.late_filing_consequences or "").strip()
        clean_defect_ref = str(defect_notice_ref or "").strip()
        clean_ev_source = str(evidence_source or "").strip() or (
            "CA_REVIEWED_ITRV_PDF_AND_PORTAL_RECEIPT" if ack.itrv_file_sha256 else "CA_REVIEWED_PORTAL_RECEIPT"
        )
        eff_ver_date = (verification_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")).strip()[:10]

        try:
            ver_dt = datetime.strptime(eff_ver_date, "%Y-%m-%d").date()
        except ValueError:
            raise LifecycleTransitionError(400, "verification_date must be a valid YYYY-MM-DD date.")

        sub_dt = None
        if ack.submission_date:
            try:
                sub_dt = datetime.strptime(str(ack.submission_date)[:10], "%Y-%m-%d").date()
            except ValueError:
                sub_dt = None
        if sub_dt and ver_dt < sub_dt:
            raise LifecycleTransitionError(400, f"Status/verification date ({eff_ver_date}) cannot precede portal submission date ({sub_dt.isoformat()}).")

        deadline_iso, days_rem, _is_ver_overdue = _compute_verification_deadline_info(ack, canon.filing_status or "DRAFT")
        if sub_dt:
            deadline_dt = sub_dt + timedelta(days=VERIFICATION_DEADLINE_DAYS)
            deadline_iso = deadline_dt.isoformat()
        elif deadline_iso:
            try:
                deadline_dt = datetime.strptime(deadline_iso[:10], "%Y-%m-%d").date()
            except ValueError:
                deadline_dt = None
        else:
            deadline_dt = None

        if deadline_dt and not ack.verification_deadline_date:
            ack.verification_deadline_date = deadline_dt.isoformat()

        days_elapsed = (ver_dt - sub_dt).days if sub_dt else 0
        past_30d_for_date = bool(deadline_dt and ver_dt > deadline_dt)

        if t_stat in ("VERIFIED_ON_TIME", "VERIFIED_LATE"):
            if not ack.acknowledgement_number:
                raise LifecycleTransitionError(400, "Cannot record verification outcome without an Income Tax Portal acknowledgement number.")
            if not portal_outcome_confirmed:
                raise LifecycleTransitionError(
                    400,
                    "Explicit CA review confirmation (`portal_outcome_confirmed=true`) of actual portal outcome is required. Manual attestation is never treated as automatic portal verification.",
                )
            if len(clean_tx_id) < 4:
                raise LifecycleTransitionError(
                    400,
                    "Recorded e-Verification Transaction ID / CPC Receipt Reference (`transaction_id`, min 4 chars) is required.",
                )

        if t_stat == "VERIFIED_ON_TIME":
            if past_30d_for_date:
                raise LifecycleTransitionError(
                    409,
                    f"30-day e-verification deadline ({deadline_iso}) expired (day {days_elapsed} > 30). Cannot record VERIFIED_ON_TIME; record VERIFIED_LATE (with late-filing consequences or separate approved condonation), CONDONATION_PENDING, or INVALID_UNVERIFIED.",
                )
        elif t_stat == "VERIFIED_LATE":
            if not past_30d_for_date:
                raise LifecycleTransitionError(
                    400,
                    f"Verification date ({eff_ver_date}, day {days_elapsed}) is within the 30-day window (<= {deadline_iso}); record as VERIFIED_ON_TIME.",
                )
            has_approved_condonation = bool(condonation_approved or clean_cond_dec == "APPROVED")
            if has_approved_condonation:
                if len(clean_cond_reason) < 5 or not clean_cond_ev_ref or not clean_cond_dec_date:
                    raise LifecycleTransitionError(
                        400,
                        "When late verification is condoned u/s 119(2)(b), record `condonation_reason`, `condonation_decision_date`, and `condonation_evidence_ref`.",
                    )
                if not clean_conseq:
                    clean_conseq = f"Late verification (>30d, day {days_elapsed}) condoned u/s 119(2)(b) per {clean_cond_ev_ref} on {clean_cond_dec_date}; original furnishing date preserved."
            else:
                if len(clean_conseq) < 10:
                    raise LifecycleTransitionError(
                        400,
                        "For post-30-day portal verification without condonation, record `late_filing_consequences` (>= 10 chars, e.g. effective date of furnishing shifted to verification date u/s 139(4), Sec 234F fee, Sec 234A interest, or loss carry-forward impact).",
                    )
        elif t_stat == "CONDONATION_PENDING":
            if len(clean_cond_reason or clean_remarks) < 5:
                raise LifecycleTransitionError(
                    400,
                    "Please record `condonation_reason` (min 5 chars) describing the portal delay condonation request u/s 119(2)(b).",
                )
            ack.condonation_requested_at = ack.condonation_requested_at or datetime.now(timezone.utc).isoformat()
            ack.condonation_reason = clean_cond_reason or clean_remarks
            ack.condonation_decision = clean_cond_dec or "PENDING"
            if clean_cond_dec_date:
                ack.condonation_decision_date = clean_cond_dec_date
            if clean_cond_ev_ref:
                ack.condonation_evidence_ref = clean_cond_ev_ref
        elif t_stat == "DEFECTIVE_RETURN":
            if len(clean_defect_ref or clean_remarks) < 4:
                raise LifecycleTransitionError(
                    400,
                    "Please record Sec 139(9) defect notice reference (`defect_notice_ref`) or defect remarks.",
                )
            ack.defect_notice_ref = clean_defect_ref or clean_remarks
        elif t_stat == "INVALID_UNVERIFIED":
            if len(clean_remarks) < 5 and not (clean_cond_dec == "REJECTED" and clean_cond_ev_ref):
                raise LifecycleTransitionError(
                    400,
                    "Remarks or rejected condonation evidence (`condonation_decision='REJECTED'` + reference) are required when marking INVALID_UNVERIFIED.",
                )
            if clean_cond_dec:
                ack.condonation_decision = clean_cond_dec
            if clean_cond_dec_date:
                ack.condonation_decision_date = clean_cond_dec_date
            if clean_cond_ev_ref:
                ack.condonation_evidence_ref = clean_cond_ev_ref

        now_iso = datetime.now(timezone.utc).isoformat()
        ev_digest_input = f"{ack.client_pan}|{ack.acknowledgement_number}|{t_stat}|{verification_mode}|{eff_ver_date}|{clean_tx_id}|{clean_ev_source}"
        computed_ev_sha = str(evidence_checksum or "").strip() or ack.itrv_file_sha256 or hashlib.sha256(ev_digest_input.encode("utf-8")).hexdigest()

        _transition_state(
            db, canon, t_stat,
            actor_id=actor_id, actor_name=actor_name, actor_role=actor_role,
            remarks=clean_remarks or f"Filing verification outcome recorded as {t_stat} via {verification_mode} (manual CA attestation).",
            package_checksum=canon.last_package_checksum,
            metadata={
                "verification_mode": verification_mode,
                "verification_date": eff_ver_date,
                "days_elapsed_from_submission": days_elapsed,
                "transaction_id": clean_tx_id or None,
                "portal_outcome_confirmed": bool(portal_outcome_confirmed),
                "evidence_source": clean_ev_source,
                "evidence_checksum": computed_ev_sha,
                "reviewed_by": f"{actor_name} ({actor_role})",
                "reviewed_at": now_iso,
                "attestation_nature": "MANUAL_CA_REVIEWED_EVIDENCE_NOT_AUTOMATIC_PORTAL_VERIFICATION",
                "verification_deadline_date": ack.verification_deadline_date or deadline_iso,
                "condonation_decision": clean_cond_dec,
                "condonation_decision_date": clean_cond_dec_date,
                "condonation_evidence_ref": clean_cond_ev_ref,
                "late_filing_consequences": clean_conseq or None,
                "defect_notice_ref": ack.defect_notice_ref,
            },
        )
        ack.verification_status = t_stat
        ack.verification_mode = verification_mode
        ack.verification_date = eff_ver_date
        if clean_tx_id:
            ack.transaction_id = clean_tx_id
        ack.portal_outcome_confirmed = bool(portal_outcome_confirmed)
        ack.evidence_source = clean_ev_source
        ack.evidence_checksum = computed_ev_sha
        ack.reviewed_by = f"{actor_name} ({actor_role})"
        ack.reviewed_at = now_iso
        ack.verification_remarks = clean_remarks or ack.verification_remarks
        if t_stat in VERIFIED_TERMINAL_STATES:
            ack.verified_by = f"{actor_name} ({actor_role})"
            ack.verified_by_id = actor_id
        if t_stat == "VERIFIED_LATE":
            ack.late_filing_consequences = clean_conseq
            if clean_cond_dec:
                ack.condonation_decision = clean_cond_dec
            if clean_cond_dec_date:
                ack.condonation_decision_date = clean_cond_dec_date
            if clean_cond_ev_ref:
                ack.condonation_evidence_ref = clean_cond_ev_ref
            if clean_cond_reason:
                ack.condonation_reason = clean_cond_reason
        if t_stat in ("REJECTED", "INVALID_UNVERIFIED", "DEFECTIVE_RETURN"):
            # Deactivate superseded filing so rectified/re-filed return receives a clean active submission slot
            ack.is_active = False

        tc = db.query(DBTaxCase).filter(DBTaxCase.id == canon.case_id, DBTaxCase.firm_id == firm_id).first()
        if tc:
            tc.workflow_status = t_stat

        TaxpayerRepository(db).add_audit_log(
            firm_id=firm_id,
            case_id=canon.case_id,
            actor=f"{actor_name} ({actor_role})",
            action=f"FILING_VERIFICATION_{t_stat}",
            pan=canon.client_pan,
            details=(
                f"CA reviewed evidence outcome set to {t_stat} ({verification_mode}, source={clean_ev_source}, checksum={computed_ev_sha[:12]}...) "
                f"for Ack {ack.acknowledgement_number} (day {days_elapsed} from submission)."
            ),
            category="Filing Lifecycle",
        )
        db.commit()
        return cls.get_governance_state(db, firm_id, canon.case_id)

    @classmethod
    def get_portal_lifecycle_summary(cls, db: Session, firm_id: str, case_id: str) -> Optional[Dict[str, Any]]:
        """Client-safe summary exposing filing progress and acknowledgement without internal CA remarks."""
        canon = (
            db.query(DBCanonicalTaxCase)
            .filter(DBCanonicalTaxCase.case_id == case_id, DBCanonicalTaxCase.firm_id == firm_id)
            .first()
        )
        if not canon:
            return None
        ack = (
            db.query(DBFilingAcknowledgement)
            .filter(
                DBFilingAcknowledgement.case_id == canon.case_id,
                DBFilingAcknowledgement.firm_id == firm_id,
                DBFilingAcknowledgement.is_active == True,  # noqa: E712
            )
            .first()
        )
        if not ack and (canon.filing_status or "") in (
            "DEFECTIVE_RETURN",
            "INVALID_UNVERIFIED",
            "VERIFICATION_OVERDUE",
            "CONDONATION_PENDING",
        ):
            ack = (
                db.query(DBFilingAcknowledgement)
                .filter(
                    DBFilingAcknowledgement.case_id == canon.case_id,
                    DBFilingAcknowledgement.firm_id == firm_id,
                )
                .order_by(DBFilingAcknowledgement.recorded_at.desc())
                .first()
            )
        deadline_iso, days_rem, is_ver_overdue = _compute_verification_deadline_info(ack, canon.filing_status or "DRAFT")
        val_rep = {}
        if canon.last_validation_report_json:
            try:
                val_rep = json.loads(canon.last_validation_report_json)
            except Exception:
                val_rep = {}
        st = canon.filing_status or "DRAFT"
        return {
            "case_id": canon.case_id,
            "tax_year": canon.tax_year,
            "selected_itr_form": canon.selected_itr_form,
            "filing_status": st,
            "client_status_label": PORTAL_STATE_LABELS.get(st, st),
            "official_schema_verified": bool(val_rep.get("official_schema_verified", False))
            and (canon.last_validated_snapshot_version == canon.snapshot_version),
            "acknowledgement_number": ack.acknowledgement_number if ack else None,
            "submission_date": ack.submission_date if ack else None,
            "submission_mode": ack.submission_mode if ack else None,
            "verification_status": ack.verification_status if ack else None,
            "verification_mode": ack.verification_mode if ack else None,
            "verification_date": ack.verification_date if ack else None,
            "transaction_id": ack.transaction_id if ack else None,
            "verification_deadline_date": deadline_iso,
            "days_remaining_for_verification": days_rem,
            "is_verification_overdue": is_ver_overdue,
            "defect_notice_ref": ack.defect_notice_ref if ack else None,
            "condonation_reason": ack.condonation_reason if ack else None,
            "condonation_decision": getattr(ack, "condonation_decision", None) if ack else None,
            "condonation_decision_date": getattr(ack, "condonation_decision_date", None) if ack else None,
            "late_filing_consequences": getattr(ack, "late_filing_consequences", None) if ack else None,
            "evidence_source": getattr(ack, "evidence_source", None) if ack else None,
            "reviewed_by": getattr(ack, "reviewed_by", None) if ack else None,
            "reviewed_at": getattr(ack, "reviewed_at", None) if ack else None,
            "evidence_checksum": getattr(ack, "evidence_checksum", None) if ack else None,
            "is_manual_ca_attestation": True,
            "itrv_attached": bool(ack and ack.itrv_file_name),
        }
