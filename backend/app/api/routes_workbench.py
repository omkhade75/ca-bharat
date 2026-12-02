"""
CA ITR Preparation Workbench API Routes (/api/workbench)
Provides schedule-by-schedule auto-populated ITR drafts driven by the Canonical Tax Data Model
and the Version-Controlled ITR Schedule Mapping Registry.
Strictly restricted to CA_PARTNER and assigned CA_STAFF; never accessible to CLIENT role.
"""

import tempfile
import uuid
from datetime import datetime, timezone
from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from ..db.models import DBTaxCase, DBClientClarification, DBClientProfile
from ..db.repository import TaxpayerRepository
from ..db.session import get_db
from ..models.canonical_models import ITRWorkbenchResponse, ClientClarificationCAView
from ..registry.itr_schedule_registry import ITRScheduleRegistry
from ..registry.statutory_versions import UnsupportedStatutoryPeriodError, list_supported_statutory_versions
from ..services.canonical_service import CanonicalTaxCaseService, _json_dumps, _json_loads
from ..services.filing_lifecycle import FilingGovernanceLifecycleService, LifecycleTransitionError
from .auth_context import ActorContext, assert_client_case_access, require_authenticated_actor

router = APIRouter(prefix="/api/workbench", tags=["CA ITR Preparation Workbench"])


class WorkbenchFieldActionRequest(BaseModel):
    field_path: str = Field(..., min_length=2, max_length=128)
    action: str = Field("CORRECT")  # CORRECT | VERIFY
    value: Optional[Any] = None
    reason: Optional[str] = None


class PartnerGovernanceRemarksRequest(BaseModel):
    remarks: str = ""


class CreateClarificationRequest(BaseModel):
    field_path: str = Field(..., min_length=2, max_length=128)
    question_title: str = Field(..., min_length=3, max_length=200)
    question_prompt: str = Field(..., min_length=5, max_length=2000)
    ca_internal_notes: Optional[str] = Field(None, max_length=2000)


class AcceptClarificationRequest(BaseModel):
    apply_value: Optional[Any] = None
    ca_internal_notes: Optional[str] = Field(None, max_length=2000)


def _authorize_workbench_case(db: Session, actor: ActorContext, case_id: Optional[str], client_id: Optional[str] = None) -> DBTaxCase:
    tc: Optional[DBTaxCase] = None
    if case_id:
        tc = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
        if tc:
            assert_client_case_access(
                actor,
                target_client_id=tc.client_id,
                target_case_id=tc.id,
                target_firm_id=tc.firm_id,
                require_ca_role=True,
            )
            return tc
        if not client_id:
            raise HTTPException(status_code=404, detail=f"Tax case '{case_id}' not found.")

    if client_id:
        assert_client_case_access(
            actor,
            target_client_id=client_id,
            require_ca_role=True,
        )
        tc = CanonicalTaxCaseService.resolve_tax_case(db=db, firm_id=actor.firm_id, client_id=client_id)
        if not tc:
            raise HTTPException(status_code=404, detail=f"Tax case for client '{client_id}' not found.")
        assert_client_case_access(
            actor,
            target_client_id=tc.client_id,
            target_case_id=tc.id,
            target_firm_id=tc.firm_id,
            require_ca_role=True,
        )
        return tc

    raise HTTPException(status_code=400, detail="Either case_id or client_id must be specified.")


@router.get("/registry/versions")
def list_statutory_versions(actor: ActorContext = Depends(require_authenticated_actor)):
    """Lists supported Tax Year / Assessment Year statutory rule sets."""
    if actor.role not in ("CA_PARTNER", "CA_STAFF"):
        raise HTTPException(status_code=403, detail="CA authority required to inspect statutory rule versions.")
    return {"versions": list_supported_statutory_versions()}


@router.get("/registry/schedules")
def get_registry_schedule_definitions(
    itr_form: str = Query("ITR-1"),
    assessment_year: str = Query("2025-26"),
    actor: ActorContext = Depends(require_authenticated_actor),
):
    """Returns version-controlled ITR Schedule Mapping Registry definitions for an ITR form & AY."""
    if actor.role not in ("CA_PARTNER", "CA_STAFF"):
        raise HTTPException(status_code=403, detail="CA authority required to inspect schedule registry.")
    try:
        spec = ITRScheduleRegistry.get_schema_spec(itr_form, assessment_year)
    except UnsupportedStatutoryPeriodError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    schedules = ITRScheduleRegistry.get_schedules_for_form(itr_form, assessment_year)
    return {
        "schema_spec": spec.model_dump(),
        "schedules": [s.model_dump() for s in schedules],
    }


@router.get("/client/{client_id}", response_model=ITRWorkbenchResponse)
def get_workbench_by_client(
    client_id: str,
    case_id: Optional[str] = Query(None),
    itr_form: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Compiles the schedule-by-schedule ITR Preparation Workbench for a client's active case."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id, client_id=client_id)
    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        actor_id=actor.actor_id,
        actor_name=actor.actor_name,
        actor_role=actor.role,
        force_refresh_sources=True,
    )
    return CanonicalTaxCaseService.compile_workbench_view(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        itr_form_override=itr_form,
    )


@router.get("/cases/{case_id}", response_model=ITRWorkbenchResponse)
def get_workbench_by_case(
    case_id: str,
    itr_form: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Compiles the schedule-by-schedule ITR Preparation Workbench directly by case_id."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        actor_id=actor.actor_id,
        actor_name=actor.actor_name,
        actor_role=actor.role,
        force_refresh_sources=True,
    )
    return CanonicalTaxCaseService.compile_workbench_view(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        itr_form_override=itr_form,
    )


@router.patch("/cases/{case_id}/fields", response_model=ITRWorkbenchResponse)
def update_workbench_canonical_field(
    case_id: str,
    payload: WorkbenchFieldActionRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Allows CA Partner or assigned CA Staff to correct (with mandatory reason) or verify a canonical field.
    Preserves immutable original extracted values and triggers immediate tax/schedule recalculation.
    """
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        actor_id=actor.actor_id,
        actor_name=actor.actor_name,
        actor_role=actor.role,
        force_refresh_sources=True,
    )
    try:
        CanonicalTaxCaseService.apply_ca_field_action(
            db=db,
            firm_id=tc.firm_id,
            case_id=tc.id,
            field_path=payload.field_path,
            action=payload.action,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            corrected_value=payload.value,
            reason=payload.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return CanonicalTaxCaseService.compile_workbench_view(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
    )


@router.post("/cases/{case_id}/recalculate", response_model=ITRWorkbenchResponse)
def recalculate_workbench_case(
    case_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Re-synchronizes canonical snapshot from validated documents and recalculates all schedules."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    canon = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        actor_id=actor.actor_id,
        actor_name=actor.actor_name,
        actor_role=actor.role,
        force_refresh_sources=True,
    )
    CanonicalTaxCaseService.recompute_canonical_case(
        db=db,
        canonical_case=canon,
        actor_name=actor.actor_name,
        actor_role=actor.role,
        bump_version=True,
    )
    return CanonicalTaxCaseService.compile_workbench_view(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
    )


@router.post("/cases/{case_id}/clarifications", response_model=ClientClarificationCAView)
def create_client_clarification_request(
    case_id: str,
    payload: CreateClarificationRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Creates a client-facing missing-info / mismatch clarification task linked to a canonical field."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    clar = DBClientClarification(
        id=f"clr-{uuid.uuid4().hex[:10]}",
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        field_path=payload.field_path.strip(),
        question_title=payload.question_title.strip(),
        question_prompt=payload.question_prompt.strip(),
        status="OPEN",
        requested_by=f"{actor.actor_name} ({actor.role})",
        requested_at=datetime.now(timezone.utc),
        ca_internal_notes=payload.ca_internal_notes.strip() if payload.ca_internal_notes else None,
    )
    db.add(clar)
    db.commit()
    db.refresh(clar)

    TaxpayerRepository(db).add_audit_log(
        firm_id=tc.firm_id,
        case_id=tc.id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="CLIENT_CLARIFICATION_REQUESTED",
        pan=tc.client_pan,
        details=f"Created client clarification task '{clar.question_title}' for field '{clar.field_path}'.",
        category="Client Outreach",
    )

    return ClientClarificationCAView(
        id=clar.id,
        field_path=clar.field_path,
        question_title=clar.question_title,
        question_prompt=clar.question_prompt,
        status=clar.status,
        requested_by=clar.requested_by,
        requested_at=clar.requested_at.isoformat() if clar.requested_at else "",
        client_response_text=clar.client_response_text,
        client_submitted_value=_json_loads(clar.client_submitted_value_json),
        responded_by=clar.responded_by,
        responded_at=clar.responded_at.isoformat() if clar.responded_at else None,
        reviewed_by=clar.reviewed_by,
        reviewed_at=clar.reviewed_at.isoformat() if clar.reviewed_at else None,
        ca_internal_notes=clar.ca_internal_notes,
    )


@router.post("/cases/{case_id}/clarifications/{clarification_id}/accept", response_model=ITRWorkbenchResponse)
def accept_client_clarification_answer(
    case_id: str,
    clarification_id: str,
    payload: Optional[AcceptClarificationRequest] = None,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """CA accepts a client's clarification response and applies it cleanly into the canonical snapshot."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    clar = (
        db.query(DBClientClarification)
        .filter(
            DBClientClarification.id == clarification_id,
            DBClientClarification.case_id == tc.id,
            DBClientClarification.firm_id == tc.firm_id,
        )
        .first()
    )
    if not clar:
        raise HTTPException(status_code=404, detail="Clarification task not found.")

    submitted = payload.apply_value if (payload and payload.apply_value is not None) else _json_loads(clar.client_submitted_value_json)
    if submitted is None and clar.client_response_text:
        submitted = clar.client_response_text

    if payload and payload.ca_internal_notes:
        clar.ca_internal_notes = payload.ca_internal_notes.strip()

    clar.status = "CA_ACCEPTED"
    clar.reviewed_by = f"{actor.actor_name} ({actor.role})"
    clar.reviewed_at = datetime.now(timezone.utc)
    db.flush()

    if submitted is not None:
        CanonicalTaxCaseService.ensure_and_sync_canonical_case(
            db=db,
            firm_id=tc.firm_id,
            client_id=tc.client_id,
            case_id=tc.id,
            force_refresh_sources=False,
        )
        CanonicalTaxCaseService.apply_client_clarification_or_confirmation(
            db=db,
            firm_id=tc.firm_id,
            case_id=tc.id,
            field_path=clar.field_path,
            submitted_value=submitted,
            actor_id=actor.actor_id,
            actor_name=clar.responded_by or "Client Portal User",
            action_name="CLARIFICATION_APPLIED",
            reason=f"Accepted by {actor.actor_name}: {clar.question_title}",
        )
    else:
        db.commit()

    return CanonicalTaxCaseService.compile_workbench_view(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
    )


@router.post("/cases/{case_id}/validate-package")
def validate_workbench_filing_package(
    case_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Runs official CBDT Draft-04 schema, statutory, and cross-schedule arithmetic checks."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    try:
        pkg, gov = FilingGovernanceLifecycleService.validate_and_persist_package(
            db=db,
            firm_id=tc.firm_id,
            client_id=tc.client_id,
            case_id=tc.id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            force_refresh_sources=True,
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


@router.post("/cases/{case_id}/submit-for-review")
def submit_workbench_case_for_partner_review(
    case_id: str,
    payload: Optional[PartnerGovernanceRemarksRequest] = None,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Validates and submits a prepared return to CA Partner review (`READY_FOR_CA_REVIEW`)."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    try:
        gov = FilingGovernanceLifecycleService.submit_for_partner_review(
            db=db,
            firm_id=tc.firm_id,
            client_id=tc.client_id,
            case_id=tc.id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            remarks=(payload.remarks if payload else "") or "Prepared return submitted for Partner review.",
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return {"governance": gov, "workbench": CanonicalTaxCaseService.compile_workbench_view(db, tc.firm_id, tc.client_id, tc.id)}


@router.post("/cases/{case_id}/approve")
def partner_approve_workbench_case(
    case_id: str,
    payload: PartnerGovernanceRemarksRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Partner-only sign-off strictly binding approval to canonical snapshot & package SHA-256 checksum."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    try:
        gov = FilingGovernanceLifecycleService.partner_approve(
            db=db,
            firm_id=tc.firm_id,
            client_id=tc.client_id,
            case_id=tc.id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            remarks=payload.remarks,
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return {"governance": gov, "workbench": CanonicalTaxCaseService.compile_workbench_view(db, tc.firm_id, tc.client_id, tc.id)}


@router.post("/cases/{case_id}/return")
def partner_return_workbench_case(
    case_id: str,
    payload: PartnerGovernanceRemarksRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Partner-only return to preparer/client for corrections (`DRAFT`) with mandatory remarks."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    try:
        gov = FilingGovernanceLifecycleService.partner_return_or_reject(
            db=db,
            firm_id=tc.firm_id,
            client_id=tc.client_id,
            case_id=tc.id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            action="RETURN",
            remarks=payload.remarks,
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return {"governance": gov, "workbench": CanonicalTaxCaseService.compile_workbench_view(db, tc.firm_id, tc.client_id, tc.id)}


@router.post("/cases/{case_id}/reject")
def partner_reject_workbench_case(
    case_id: str,
    payload: PartnerGovernanceRemarksRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Partner-only formal rejection (`REJECTED`) with mandatory remarks."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    try:
        gov = FilingGovernanceLifecycleService.partner_return_or_reject(
            db=db,
            firm_id=tc.firm_id,
            client_id=tc.client_id,
            case_id=tc.id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            action="REJECT",
            remarks=payload.remarks,
        )
    except LifecycleTransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return {"governance": gov, "workbench": CanonicalTaxCaseService.compile_workbench_view(db, tc.firm_id, tc.client_id, tc.id)}


def _cleanup_temp_pdf(path: str) -> None:
    try:
        from ..services.storage_service import secure_delete_file
        secure_delete_file(path)
    except OSError:
        pass


@router.get("/cases/{case_id}/preparation-pdf")
def download_itr_preparation_pdf(
    case_id: str,
    itr_form: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates downloadable Final CA ITR Preparation Reference PDF strictly from canonical snapshot."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        actor_id=actor.actor_id,
        actor_name=actor.actor_name,
        actor_role=actor.role,
        force_refresh_sources=True,
    )
    wb_view = CanonicalTaxCaseService.compile_workbench_view(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        itr_form_override=itr_form,
    )
    client_row = db.query(DBClientProfile).filter(DBClientProfile.id == tc.client_id, DBClientProfile.firm_id == tc.firm_id).first()
    from .routes_reconcile import _reconstruct_matrix_from_db
    recon = _reconstruct_matrix_from_db(
        db=db,
        client_id=tc.client_id,
        client_pan=wb_view.client_pan,
        client_name=wb_view.client_name,
        case_id=tc.id,
        assessment_year=wb_view.assessment_year,
        firm_id=tc.firm_id,
    )
    from ..services.document_validation import resolve_client_documents_for_engine
    doc_bundle = resolve_client_documents_for_engine(
        db=db, client_id=tc.client_id, client_pan=wb_view.client_pan, case_id=tc.id
    )
    from ..services.prep_pdf_generator import CAITRPreparationPDFGenerator
    with tempfile.NamedTemporaryFile(
        prefix=f"ca_prep_{tc.firm_id[:8]}_{wb_view.client_pan}_",
        suffix=".pdf",
        delete=False,
    ) as tmp_f:
        pdf_path = tmp_f.name

    CAITRPreparationPDFGenerator.generate_pdf(
        output_path=pdf_path,
        workbench=wb_view.model_dump(),
        reconciliation=recon.model_dump() if recon else None,
        client_profile={
            "name": client_row.name if client_row else wb_view.client_name,
            "pan": client_row.pan if client_row else wb_view.client_pan,
            "legal_type": client_row.legal_type if client_row else "INDIVIDUAL",
            "occupation_profile": client_row.occupation_profile if client_row else "-",
            "category": client_row.category if client_row else "-",
            "is_synthetic_demo": bool(getattr(client_row, "is_synthetic_demo", False)) if client_row else False,
            "synthetic_case_key": getattr(client_row, "synthetic_case_key", None) if client_row else None,
            "email": client_row.email if client_row else None,
            "phone": client_row.mobile if client_row else None,
            "address": client_row.address_line if client_row else None,
        },
        documents=doc_bundle.get("source_documents") or [],
        extracted_line_items=doc_bundle.get("line_items") or [],
    )
    TaxpayerRepository(db).add_audit_log(
        firm_id=tc.firm_id,
        case_id=tc.id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="PREPARATION_PDF_EXPORTED",
        client_name=wb_view.client_name,
        pan=wb_view.client_pan,
        details=f"Generated Final CA ITR Preparation Reference PDF for {wb_view.selected_itr_form} (v{wb_view.snapshot_version}).",
        category="Deliverable Generation",
    )
    return FileResponse(
        path=pdf_path,
        filename=f"CA_ITR_Preparation_Report_{wb_view.client_pan}_AY{wb_view.assessment_year}.pdf",
        media_type="application/pdf",
        background=BackgroundTask(_cleanup_temp_pdf, pdf_path),
    )


@router.get("/cases/{case_id}/filing-worksheet-pdf")
def download_filing_worksheet_pdf(
    case_id: str,
    itr_form: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates downloadable Concise Field-by-Field Portal Filing Worksheet PDF."""
    tc = _authorize_workbench_case(db, actor, case_id=case_id)
    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        actor_id=actor.actor_id,
        actor_name=actor.actor_name,
        actor_role=actor.role,
        force_refresh_sources=True,
    )
    wb_view = CanonicalTaxCaseService.compile_workbench_view(
        db=db,
        firm_id=tc.firm_id,
        client_id=tc.client_id,
        case_id=tc.id,
        itr_form_override=itr_form,
    )
    client_row = db.query(DBClientProfile).filter(DBClientProfile.id == tc.client_id, DBClientProfile.firm_id == tc.firm_id).first()
    from .routes_reconcile import _reconstruct_matrix_from_db
    recon = _reconstruct_matrix_from_db(
        db=db,
        client_id=tc.client_id,
        client_pan=wb_view.client_pan,
        client_name=wb_view.client_name,
        case_id=tc.id,
        assessment_year=wb_view.assessment_year,
        firm_id=tc.firm_id,
    )
    from ..services.prep_pdf_generator import CAITRPreparationPDFGenerator
    with tempfile.NamedTemporaryFile(
        prefix=f"ca_fw_{tc.firm_id[:8]}_{wb_view.client_pan}_",
        suffix=".pdf",
        delete=False,
    ) as tmp_f:
        pdf_path = tmp_f.name

    CAITRPreparationPDFGenerator.generate_filing_worksheet_pdf(
        output_path=pdf_path,
        workbench=wb_view.model_dump(),
        reconciliation=recon.model_dump() if recon else None,
        client_profile={
            "name": client_row.name if client_row else wb_view.client_name,
            "pan": client_row.pan if client_row else wb_view.client_pan,
            "legal_type": client_row.legal_type if client_row else "INDIVIDUAL",
            "occupation_profile": client_row.occupation_profile if client_row else "-",
            "category": client_row.category if client_row else "-",
            "is_synthetic_demo": bool(getattr(client_row, "is_synthetic_demo", False)) if client_row else False,
            "synthetic_case_key": getattr(client_row, "synthetic_case_key", None) if client_row else None,
        },
    )
    TaxpayerRepository(db).add_audit_log(
        firm_id=tc.firm_id,
        case_id=tc.id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="FILING_WORKSHEET_PDF_EXPORTED",
        client_name=wb_view.client_name,
        pan=wb_view.client_pan,
        details=f"Generated Concise Field-by-Field Portal Filing Worksheet PDF for {wb_view.selected_itr_form} (v{wb_view.snapshot_version}).",
        category="Deliverable Generation",
    )
    return FileResponse(
        path=pdf_path,
        filename=f"Filing_Worksheet_{wb_view.client_pan}_AY{wb_view.assessment_year}.pdf",
        media_type="application/pdf",
        background=BackgroundTask(_cleanup_temp_pdf, pdf_path),
    )



