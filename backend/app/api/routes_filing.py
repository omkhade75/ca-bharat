"""
ITR Filing Preparation & Package Generation API Routes
Governed by Rule 12 of the Income-tax Rules, 1962 and CBDT e-Filing Portal Specs
Produces structured schedule-mapped ITR packages, schema validation reports,
and downloadable JSON filing payloads with statutory demo disclaimers.
"""

from datetime import datetime, timezone
import json
import os
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, File, Query, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db.models import DBTaxCase
from ..db.session import get_db
from ..db.repository import TaxpayerRepository
from ..registry.official_schema_registry import OfficialSchemaRegistry
from ..services.filing_preparation import (
    FilingPreparationService,
    FilingPreparationPackage,
    FilingValidationReport,
)
from ..services.filing_lifecycle import (
    FilingGovernanceLifecycleService,
    LifecycleTransitionError,
)
from ..services.canonical_service import CanonicalTaxCaseService
from ..services.case_manager import case_manager
from ..services.tenant_resolver import resolve_authorized_client
from ..api.routes_calculate import _compute_and_persist_from_validated_db
from .auth_context import (
    ActorContext,
    require_authenticated_actor,
    assert_client_case_access,
)

router = APIRouter(prefix="/api/filing", tags=["ITR Filing Preparation & Packaging"])


class ReleaseForFilingRequest(BaseModel):
    remarks: str = "Approved package released for offline portal utility upload."


class RecordExternalSubmissionRequest(BaseModel):
    acknowledgement_number: str
    submission_date: str
    submission_mode: str = "INCOME_TAX_PORTAL_OFFLINE_JSON"
    filing_type: str = "ORIGINAL_139_1"
    remarks: str = ""
    move_to_awaiting_verification: bool = False


class RecordVerificationRequest(BaseModel):
    target_status: str  # AWAITING_VERIFICATION | VERIFIED_ON_TIME | VERIFIED_LATE | VERIFICATION_OVERDUE | CONDONATION_PENDING | DEFECTIVE_RETURN | INVALID_UNVERIFIED | REJECTED
    verification_mode: str = "AADHAAR_OTP"
    verification_date: Optional[str] = None
    transaction_id: Optional[str] = None
    portal_outcome_confirmed: bool = False
    evidence_source: str = "CA_REVIEWED_PORTAL_RECEIPT"
    evidence_checksum: Optional[str] = None
    late_filing_consequences: Optional[str] = None
    condonation_approved: bool = False
    condonation_reason: Optional[str] = None
    condonation_decision: Optional[str] = None
    condonation_decision_date: Optional[str] = None
    condonation_evidence_ref: Optional[str] = None
    defect_notice_ref: Optional[str] = None
    remarks: str = ""


def _authorize_filing_case(
    db: Session,
    actor: ActorContext,
    case_id: str,
    require_ca_role: bool = True,
) -> DBTaxCase:
    tc = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tc:
        raise HTTPException(status_code=404, detail=f"Tax case '{case_id}' not found.")
    assert_client_case_access(
        actor,
        target_client_id=tc.client_id,
        target_case_id=tc.id,
        target_firm_id=tc.firm_id,
        require_ca_role=require_ca_role,
    )
    return tc


@router.get("/schemas")
def list_official_cbdt_schemas(
    assessment_year: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
):
    """Lists versioned official CBDT ITR schema artifacts, source URLs, release dates & SHA-256 verification status."""
    schemas = OfficialSchemaRegistry.list_schemas(assessment_year=assessment_year)
    unsupported_published = [
        OfficialSchemaRegistry.get_schema_metadata(frm, assessment_year or "2026-27").model_dump()
        for frm in ("ITR-5", "ITR-6", "ITR-7")
    ]
    return {
        "total": len(schemas),
        "schemas": [s.model_dump() for s in schemas],
        "published_unsupported_forms": unsupported_published,
    }


@router.get("/client/{client_id}/package", response_model=FilingPreparationPackage)
def get_filing_preparation_package(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates structured schedule-mapped ITR filing package from validated & reconciled backend records."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client {client_id} not found.")

    repo = TaxpayerRepository(db)
    resolved_tc = CanonicalTaxCaseService.resolve_tax_case(
        db=db, firm_id=actor.firm_id, client_id=client.id, case_id=case_id
    )
    eff_case_id = resolved_tc.id if resolved_tc else case_id
    ay = (resolved_tc.assessment_year if resolved_tc else None) or case_manager.get_client_assessment_year(client.pan, eff_case_id).replace("AY ", "")

    # Sync and read from single authoritative Canonical Tax Case Snapshot
    canon = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=actor.firm_id,
        client_id=client.id,
        case_id=eff_case_id,
        actor_id=actor.actor_id,
        actor_name=actor.actor_name,
        actor_role=actor.role,
        force_refresh_sources=True,
    )
    canon_payload = json.loads(canon.canonical_payload_json or "{}")
    canon_tc = canon_payload.get("tax_computation") or {}

    comp_obj = (
        (repo.get_tax_computation_by_client_id(client.id, firm_id=actor.firm_id, case_id=case_id) if case_id else None)
        or repo.get_tax_computation_by_client_id(client.id, firm_id=actor.firm_id, case_id=eff_case_id)
        or repo.get_tax_computation_by_pan(client.pan, firm_id=actor.firm_id)
    )
    gate = json.loads(comp_obj.validation_gate_json) if (comp_obj and comp_obj.validation_gate_json) else {}
    tax_comp_dict = {
        "is_ca_approved": bool(comp_obj.is_ca_approved) if comp_obj else bool(canon_tc.get("is_ca_approved", False)),
        "ca_approver": (comp_obj.ca_approver if comp_obj else None) or canon_tc.get("ca_approver"),
        "ca_approval_timestamp": (comp_obj.approved_at.isoformat() if (comp_obj and comp_obj.approved_at) else canon_tc.get("ca_approval_timestamp")),
        "verification_hash": (comp_obj.ca_sign_off_hash if comp_obj else None) or canon_tc.get("verification_hash"),
        "recommended_regime": canon.recommended_regime or canon_tc.get("recommended_regime", "NEW_REGIME_115BAC"),
        "selected_itr_form": canon.selected_itr_form or (comp_obj.selected_itr_form if comp_obj else "ITR-1 (Sahaj)"),
        "tds_credits": (canon_payload.get("taxes_paid") or {}).get("total_taxes_paid", comp_obj.tds_credits if comp_obj else 0.0),
        "new_regime": canon_tc.get("new_regime", {}),
        "old_regime": canon_tc.get("old_regime", {}),
        "income_summary": canon_payload.get("income_summary", {}),
        "deductions_summary": canon_payload.get("deductions_summary", {}),
        "taxes_paid": canon_payload.get("taxes_paid", {}),
        "validation_gate": gate,
        "canonical_snapshot_version": canon.snapshot_version,
        "canonical_snapshot_hash": canon.snapshot_hash,
    }

    canon_bank = canon_payload.get("bank_details") or {}
    effective_bank = (
        canon_bank
        if (canon_bank.get("ifsc_code") and canon_bank.get("account_number"))
        else client.model_dump().get("bank_details")
    )
    client_snapshot_dict = {
        **client.model_dump(),
        **(canon_payload.get("personal_info") or {}),
        "bank_details": effective_bank,
    }

    # Load reconciled items scoped strictly to firm & case
    recon_rows = (
        repo.get_reconciliation_items_by_client_id(client.id, case_id=case_id, firm_id=actor.firm_id)
        if case_id
        else []
    ) or repo.get_reconciliation_items_by_client_id(client.id, case_id=eff_case_id, firm_id=actor.firm_id)
    recon_dicts = [
        {
            "field_name": r.field_name,
            "resolved_value": r.resolved_value,
            "status": r.status,
            "match_status": r.match_status,
        }
        for r in recon_rows
    ]

    package = FilingPreparationService.generate_filing_package(
        client_dict=client_snapshot_dict,
        tax_comp_dict=tax_comp_dict,
        reconciled_rows=recon_dicts,
        assessment_year=ay,
        canonical_payload=canon_payload,
    )

    # Persist filing package to DB scoped strictly to firm & case
    repo.save_filing_package(
        pan=client.pan,
        filing_package_data=package.model_dump(),
        client_id=client.id,
        firm_id=actor.firm_id,
        case_id=eff_case_id,
    )

    return package


@router.post("/client/{client_id}/validate", response_model=FilingValidationReport)
def validate_filing_package_endpoint(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Executes validation rules on current filing package and returns error/warning summary."""
    pkg = get_filing_preparation_package(client_id, case_id=case_id, actor=actor, db=db)
    return pkg.validation_report


@router.get("/client/{client_id}/download-json")
def download_filing_package_json(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Serves the structured ITR filing JSON (official CBDT payload when validated/available) with canonical headers."""
    client = resolve_authorized_client(db=db, actor=actor, client_id=client_id, case_id=case_id, require_ca_role=False)
    if not client:
        raise HTTPException(status_code=404, detail=f"Client {client_id} not found.")
    if getattr(client, "is_synthetic_demo", False) or str(getattr(client, "pan", "") or "").upper().startswith("ZZZ"):
        raise HTTPException(
            status_code=403,
            detail="Synthetic demo profiles are blocked from live government CBDT JSON download. Use Excel Workpaper or CA Preparation PDF.",
        )
    pkg = get_filing_preparation_package(client_id, case_id=case_id, actor=actor, db=db)
    payload_to_send = pkg.official_cbdt_json or pkg.itr_json_payload
    content = json.dumps(payload_to_send, indent=2)
    filename = f"{pkg.selected_itr_form.split(' ')[0]}_{pkg.client_pan}_AY{pkg.assessment_year}_FILING_PACK.json"

    repo = TaxpayerRepository(db)
    repo.add_audit_log(
        firm_id=actor.firm_id,
        case_id=case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="ITR_FILING_JSON_DOWNLOADED",
        details=f"Downloaded filing preparation JSON for {pkg.client_name} ({pkg.client_pan}). Form: {pkg.selected_itr_form}.",
        client_name=pkg.client_name,
        pan=pkg.client_pan,
        category="Deliverable Generation",
    )

    return Response(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/cases/{case_id}/lifecycle")
def get_case_filing_lifecycle(
    case_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Returns full 11-state filing lifecycle, validation report, Partner approvals & acknowledgement status."""
    tc = _authorize_filing_case(db, actor, case_id)
    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db, firm_id=tc.firm_id, client_id=tc.client_id, case_id=tc.id,
        actor_id=actor.actor_id, actor_name=actor.actor_name, actor_role=actor.role, force_refresh_sources=False,
    )
    try:
        return FilingGovernanceLifecycleService.get_governance_state(db, tc.firm_id, tc.id)
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.post("/cases/{case_id}/validate")
def validate_case_official_schema(
    case_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Validates canonical case snapshot against official CBDT Draft-04 schema & statutory rules."""
    tc = _authorize_filing_case(db, actor, case_id)
    try:
        pkg, gov = FilingGovernanceLifecycleService.validate_and_persist_package(
            db=db, firm_id=tc.firm_id, client_id=tc.client_id, case_id=tc.id,
            actor_id=actor.actor_id, actor_name=actor.actor_name, actor_role=actor.role, force_refresh_sources=True,
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return {
        "governance": gov,
        "package_version": pkg.package_version,
        "package_checksum": pkg.package_checksum,
        "official_schema_verified": pkg.official_schema_verified,
        "validation_report": pkg.official_schema_report.model_dump() if pkg.official_schema_report else None,
        "official_cbdt_json": pkg.official_cbdt_json,
    }


@router.post("/cases/{case_id}/ready-for-filing")
def mark_case_ready_for_filing(
    case_id: str,
    payload: Optional[ReleaseForFilingRequest] = None,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Transitions CA_APPROVED case to READY_FOR_FILING after verifying snapshot & checksum lock."""
    tc = _authorize_filing_case(db, actor, case_id)
    try:
        return FilingGovernanceLifecycleService.mark_ready_for_filing(
            db=db, firm_id=tc.firm_id, case_id=tc.id,
            actor_id=actor.actor_id, actor_name=actor.actor_name, actor_role=actor.role,
            remarks=(payload.remarks if payload else "") or "Released for offline portal utility upload.",
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.post("/cases/{case_id}/export-offline-json")
def export_case_offline_utility_json(
    case_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Downloads strict official CBDT Draft-04 JSON for offline utility / portal upload and moves
    state to EXPORTED_FOR_OFFLINE_UTILITY (NEVER falsely marks submitted or verified).
    """
    tc = _authorize_filing_case(db, actor, case_id)
    if getattr(tc, "is_synthetic_demo", False):
        raise HTTPException(
            status_code=403,
            detail="Synthetic investor demo cases cannot be exported to live CBDT offline utility JSON or submitted to the portal.",
        )
    try:
        official_json, filename, checksum, gov = FilingGovernanceLifecycleService.export_offline_utility_json(
            db=db, firm_id=tc.firm_id, case_id=tc.id,
            actor_id=actor.actor_id, actor_name=actor.actor_name, actor_role=actor.role,
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    return Response(
        content=json.dumps(official_json, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Filing-Lifecycle-Status": gov.get("filing_status", "EXPORTED_FOR_OFFLINE_UTILITY"),
            "X-Package-Checksum": checksum,
        },
    )


@router.post("/cases/{case_id}/record-submission")
def record_case_external_submission(
    case_id: str,
    payload: RecordExternalSubmissionRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Records genuine external government portal filing details (15-digit Ack No, date, mode)."""
    tc = _authorize_filing_case(db, actor, case_id)
    if getattr(tc, "is_synthetic_demo", False):
        raise HTTPException(
            status_code=403,
            detail="Synthetic investor demo cases cannot record live external government acknowledgements.",
        )
    try:
        return FilingGovernanceLifecycleService.record_external_submission(
            db=db,
            firm_id=tc.firm_id,
            case_id=tc.id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            acknowledgement_number=payload.acknowledgement_number,
            submission_date=payload.submission_date,
            submission_mode=payload.submission_mode,
            filing_type=payload.filing_type,
            remarks=payload.remarks,
            move_to_awaiting_verification=payload.move_to_awaiting_verification,
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.post("/cases/{case_id}/upload-acknowledgement")
async def upload_case_acknowledgement_pdf(
    case_id: str,
    file: UploadFile = File(...),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Uploads ITR-V / portal acknowledgement PDF evidence and stores its SHA-256 hash."""
    tc = _authorize_filing_case(db, actor, case_id)
    raw = await file.read()
    try:
        return FilingGovernanceLifecycleService.attach_acknowledgement_pdf(
            db=db,
            firm_id=tc.firm_id,
            case_id=tc.id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            filename=file.filename or "ITRV_Acknowledgement.pdf",
            file_bytes=raw,
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.get("/cases/{case_id}/acknowledgement/download")
def download_case_acknowledgement_pdf(
    case_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Downloads verified ITR-V acknowledgement PDF from private storage (accessible by authorized firm & client)."""
    tc = _authorize_filing_case(db, actor, case_id, require_ca_role=False)
    try:
        pdf_bytes, ack = FilingGovernanceLifecycleService.read_acknowledgement_pdf(
            db=db,
            firm_id=tc.firm_id,
            case_id=tc.id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    safe_name = ack.itrv_file_name or f"ITRV_{ack.acknowledgement_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "X-Content-Type-Options": "nosniff",
            "X-File-SHA256": ack.itrv_file_sha256 or "",
            "Cache-Control": "no-store, private",
        },
    )


@router.post("/cases/{case_id}/record-verification")
def record_case_verification_status(
    case_id: str,
    payload: RecordVerificationRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Tracks e-Verification / ITR-V status with 30-day statutory deadline, transaction ID & explicit portal confirmation."""
    tc = _authorize_filing_case(db, actor, case_id)
    try:
        return FilingGovernanceLifecycleService.record_verification_status(
            db=db,
            firm_id=tc.firm_id,
            case_id=tc.id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            target_status=payload.target_status,
            verification_mode=payload.verification_mode,
            verification_date=payload.verification_date,
            transaction_id=payload.transaction_id,
            portal_outcome_confirmed=payload.portal_outcome_confirmed,
            evidence_source=payload.evidence_source,
            evidence_checksum=payload.evidence_checksum,
            late_filing_consequences=payload.late_filing_consequences,
            condonation_approved=payload.condonation_approved,
            condonation_reason=payload.condonation_reason,
            condonation_decision=payload.condonation_decision,
            condonation_decision_date=payload.condonation_decision_date,
            condonation_evidence_ref=payload.condonation_evidence_ref,
            defect_notice_ref=payload.defect_notice_ref,
            remarks=payload.remarks,
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


# ==============================================================================
# PHASE 05 — OFFICIAL ITR-1 FIELD INVENTORY, PREPARATION & FILLED FORM ENDPOINTS
# ==============================================================================


class PrepareITR1Request(BaseModel):
    case_id: Optional[str] = None
    assessment_year: Optional[str] = "2026-27"
    itr_form: Optional[str] = None


@router.get("/itr-inventory")
@router.get("/itr1-inventory")
def get_official_itr1_field_inventory(
    assessment_year: str = Query("2026-27"),
    itr_form: str = Query("ITR-1"),
    actor: ActorContext = Depends(require_authenticated_actor),
):
    """Returns the complete official CBDT Draft-04 schema field inventory for ITR-1..ITR-4."""
    from ..registry.itr_schedule_registry import build_complete_itr_field_inventory

    try:
        return build_complete_itr_field_inventory(itr_form=itr_form, assessment_year=assessment_year)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/client/{client_id}/prepare")
@router.post("/client/{client_id}/prepare-itr1")
def prepare_client_itr1_outputs(
    client_id: str,
    req: Optional[PrepareITR1Request] = None,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Generates & locally stores ITR_<N>_Prepared.pdf, ITR_<N>_Preparation.json,
    ITR_<N>_Filing_Worksheet.xlsx, ITR_<N>_Validation_Report.json, and ITR_<N>_CA_Preparation_Report.md
    inside customer `07_itr_preparation/`.
    """
    from ..services.itr_preparation_service import ITRPreparationService

    case_id = req.case_id if req else None
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=True,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client {client_id} not found.")

    try:
        return ITRPreparationService.generate_and_persist_preparation(
            db=db,
            firm_id=actor.firm_id,
            client_id=client.id,
            case_id=case_id,
            assessment_year=(req.assessment_year if req and req.assessment_year else None),
            target_form=(req.itr_form if req and req.itr_form else None),
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _serve_prepared_itr1_artifact(
    *,
    client_id: str,
    case_id: Optional[str],
    artifact_type: str,
    media_type: str,
    default_filename: str,
    actor: ActorContext,
    db: Session,
) -> Response:
    from ..services.itr_preparation_service import ITR1PreparationService

    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client {client_id} not found.")

    resolved_tc = CanonicalTaxCaseService.resolve_tax_case(
        db=db, firm_id=actor.firm_id, client_id=client.id, case_id=case_id
    )
    eff_case_id = resolved_tc.id if resolved_tc else case_id
    repo = TaxpayerRepository(db)
    art = repo.get_latest_generated_artifact(
        firm_id=actor.firm_id,
        client_id=client.id,
        artifact_type=artifact_type,
        case_id=eff_case_id,
    )
    if not art or not os.path.exists(art.storage_path):
        target_f = "ITR-4" if artifact_type.startswith("ITR4") else ("ITR-2" if artifact_type.startswith("ITR2") else ("ITR-3" if artifact_type.startswith("ITR3") else "ITR-1"))
        try:
            from ..services.itr_preparation_service import ITRPreparationService
            ITRPreparationService.generate_and_persist_preparation(
                db=db,
                firm_id=actor.firm_id,
                client_id=client.id,
                case_id=eff_case_id,
                target_form=target_f,
                actor_id=actor.actor_id,
                actor_name=actor.actor_name,
                actor_role=actor.role,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        art = repo.get_latest_generated_artifact(
            firm_id=actor.firm_id,
            client_id=client.id,
            artifact_type=artifact_type,
            case_id=eff_case_id,
        )
    if not art or not os.path.exists(art.storage_path):
        raise HTTPException(status_code=404, detail=f"Prepared ITR artifact '{default_filename}' not available.")

    with open(art.storage_path, "rb") as fh:
        content = fh.read()
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{art.filename or default_filename}"',
            "X-File-SHA256": art.sha256 or "",
            "X-Snapshot-Version": str(art.canonical_snapshot_version or 1),
        },
    )


@router.get("/client/{client_id}/itr1-prepared-pdf")
def download_itr1_prepared_pdf(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Serves locally stored ITR_1_Prepared.pdf."""
    return _serve_prepared_itr1_artifact(
        client_id=client_id,
        case_id=case_id,
        artifact_type="ITR1_PREPARED_PDF",
        media_type="application/pdf",
        default_filename="ITR_1_Prepared.pdf",
        actor=actor,
        db=db,
    )


@router.get("/client/{client_id}/itr1-preparation-json")
def download_itr1_preparation_json(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Serves locally stored ITR_1_Preparation.json."""
    return _serve_prepared_itr1_artifact(
        client_id=client_id,
        case_id=case_id,
        artifact_type="ITR1_PREPARATION_JSON",
        media_type="application/json",
        default_filename="ITR_1_Preparation.json",
        actor=actor,
        db=db,
    )


@router.get("/client/{client_id}/itr1-worksheet")
def download_itr1_filing_worksheet(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Serves locally stored ITR_1_Filing_Worksheet.xlsx."""
    return _serve_prepared_itr1_artifact(
        client_id=client_id,
        case_id=case_id,
        artifact_type="ITR1_FILING_WORKSHEET_EXCEL",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        default_filename="ITR_1_Filing_Worksheet.xlsx",
        actor=actor,
        db=db,
    )


@router.get("/client/{client_id}/itr1-validation-report")
def download_itr1_validation_report(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Serves locally stored ITR_1_Validation_Report.json."""
    return _serve_prepared_itr1_artifact(
        client_id=client_id,
        case_id=case_id,
        artifact_type="ITR1_VALIDATION_REPORT_JSON",
        media_type="application/json",
        default_filename="ITR_1_Validation_Report.json",
        actor=actor,
        db=db,
    )


@router.get("/client/{client_id}/prepared-pdf")
def download_form_prepared_pdf(
    client_id: str,
    case_id: Optional[str] = Query(None),
    itr_form: str = Query("ITR-1"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Serves locally stored ITR_<N>_Prepared.pdf for ITR-1..ITR-4."""
    from ..registry.itr_schedule_registry import normalize_itr_form_code

    fc = normalize_itr_form_code(itr_form)
    fnum = fc.split("-")[-1]
    ftok = fc.replace("-", "")
    art = _serve_prepared_itr1_artifact(
        client_id=client_id,
        case_id=case_id,
        artifact_type=f"{ftok}_PREPARED_PDF",
        media_type="application/pdf",
        default_filename=f"ITR_{fnum}_Prepared.pdf",
        actor=actor,
        db=db,
    )
    return art


@router.get("/client/{client_id}/filing-worksheet-excel")
def download_form_filing_worksheet_excel(
    client_id: str,
    case_id: Optional[str] = Query(None),
    itr_form: str = Query("ITR-1"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Serves locally stored ITR_<N>_Filing_Worksheet.xlsx for ITR-1..ITR-4."""
    from ..registry.itr_schedule_registry import normalize_itr_form_code

    fc = normalize_itr_form_code(itr_form)
    fnum = fc.split("-")[-1]
    ftok = fc.replace("-", "")
    return _serve_prepared_itr1_artifact(
        client_id=client_id,
        case_id=case_id,
        artifact_type=f"{ftok}_FILING_WORKSHEET_EXCEL",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        default_filename=f"ITR_{fnum}_Filing_Worksheet.xlsx",
        actor=actor,
        db=db,
    )


@router.get("/client/{client_id}/document-coverage")
@router.get("/document-coverage")
def get_document_coverage_registry(actor: ActorContext = Depends(require_authenticated_actor)):
    """Returns the authoritative 20-category document support & limitation matrix."""
    from ..registry.document_coverage_registry import get_document_coverage_matrix
    return get_document_coverage_matrix()


@router.get("/itr-support-matrix")
def get_official_itr_support_matrix(actor: ActorContext = Depends(require_authenticated_actor)):
    """Returns the authoritative ITR-1..ITR-7 support, schedule & utility matrix."""
    from ..registry.itr_support_matrix import get_itr_support_matrix
    return get_itr_support_matrix()


@router.post("/statutory-resources/verify-local")
def verify_local_statutory_resources(
    assessment_year: str = Query("2026-27"),
    actor: ActorContext = Depends(require_authenticated_actor),
):
    """
    Offline SHA-256 verification of locally installed CBDT JSON schemas & rules PDFs.
    Performs zero outbound network calls and transmits zero taxpayer data.
    """
    schemas = [s.model_dump() for s in OfficialSchemaRegistry.list_schemas(assessment_year=assessment_year)]
    return {
        "verification_mode": "LOCAL_OFFLINE_SHA256_ONLY",
        "external_network_transmission": False,
        "assessment_year": assessment_year,
        "total_schemas": len(schemas),
        "verified_schemas": sum(1 for s in schemas if s.get("checksum_verified")),
        "schemas": schemas,
    }


@router.get("/client/{client_id}/finalization-gate")
def get_client_finalization_gate(
    client_id: str,
    case_id: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Evaluates all mandatory Phase 08 Section 11 Finalization Gate prerequisites."""
    from ..services.finalization_gate import evaluate_finalization_gate
    client = resolve_authorized_client(db=db, actor=actor, client_id=client_id, case_id=case_id, require_ca_role=False)
    if not client:
        raise HTTPException(status_code=404, detail=f"Client {client_id} not found.")
    return evaluate_finalization_gate(db=db, firm_id=actor.firm_id, client_id=client.id, case_id=case_id)
