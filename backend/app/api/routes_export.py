"""
Export Services API Routes
Generates 7-Sheet Excel Workpaper (.xlsx) & Official CBDT ITR JSON
Consumes validated DB documents, reconciliation matrices, and tax computations,
enforcing authentication and client ownership validation.
"""

import os
import json
import tempfile
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..db.repository import TaxpayerRepository
from ..services.cbdt_json_generator import CBDTJsonGenerator
from ..services.canonical_service import CanonicalTaxCaseService
from ..services.financial_persistence_service import (
    json_dumps_strict,
    persist_consolidated_json_and_excel,
)
from ..services.official_schema_validator import OfficialCBDTPayloadBuilder, OfficialSchemaValidator
from ..services.storage_service import PrivateStorageService, StorageIntegrityError, sanitize_filename
from ..registry.statutory_versions import UnsupportedStatutoryPeriodError
from ..services.case_manager import case_manager
from ..services.document_validation import resolve_client_documents_for_engine
from ..services.tenant_resolver import resolve_authorized_client
from .routes_reconcile import _reconstruct_matrix_from_db
from .auth_context import (
    ActorContext,
    require_authenticated_actor,
    assert_client_case_access,
)

router = APIRouter(prefix="/api/export", tags=["Export & Deliverables"])


def _load_validated_export_bundle(db: Session, client, firm_id: str, case_id: str | None = None):
    resolved_tc = CanonicalTaxCaseService.resolve_tax_case(
        db=db, firm_id=firm_id, client_id=client.id, case_id=case_id
    )
    eff_case_id = resolved_tc.id if resolved_tc else case_id
    canon = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db, firm_id=firm_id, client_id=client.id, case_id=eff_case_id, force_refresh_sources=True
    )
    canon_payload = json.loads(canon.canonical_payload_json or "{}")

    bundle = resolve_client_documents_for_engine(
        db=db, client_id=client.id, client_pan=client.pan, case_id=eff_case_id
    )
    f16_data = bundle.get("f16_data")
    f26as_data = bundle.get("f26as_data")
    ais_data = bundle.get("ais_data")

    # Fallback ONLY if DB lacks parsed rows (e.g. unit fixtures in case_manager within default firm)
    if not (f16_data or f26as_data or ais_data) and firm_id == "firm-sharma-01":
        docs = case_manager.documents.get(client.pan.upper(), [])
        f16_data = next((d["extracted_data"] for d in docs if d["document_type"] == "FORM_16"), None)
        f26as_data = next((d["extracted_data"] for d in docs if d["document_type"] == "FORM_26AS"), None)
        ais_data = next((d["extracted_data"] for d in docs if d["document_type"] == "AIS_TIS"), None)

    recon = (
        _reconstruct_matrix_from_db(
            db=db,
            client_id=client.id,
            client_pan=client.pan,
            client_name=client.name,
            case_id=eff_case_id,
            assessment_year=canon.tax_year,
            firm_id=firm_id,
        )
        or (case_manager.reconciliations.get(client.pan.upper()) if firm_id == "firm-sharma-01" else None)
    )
    canon_tc = canon_payload.get("tax_computation") or {}
    calc_dict = {
        **(canon_tc),
        "assessment_year": canon.tax_year,
        "recommended_regime": canon.recommended_regime,
        "selected_itr_form": canon.selected_itr_form,
        "income_summary": canon_payload.get("income_summary") or {},
        "deductions_summary": canon_payload.get("deductions_summary") or {},
        "taxes_paid": canon_payload.get("taxes_paid") or {},
        "canonical_snapshot_version": canon.snapshot_version,
        "canonical_snapshot_hash": canon.snapshot_hash,
    }
    client_merged = {
        **client.model_dump(),
        **(canon_payload.get("personal_info") or {}),
        "bank_details": canon_payload.get("bank_details") or client.model_dump().get("bank_details"),
    }
    return f16_data, f26as_data, ais_data, recon, calc_dict, client_merged, canon.tax_year, canon_payload, eff_case_id


def _remove_temp_export_file(path: str) -> None:
    try:
        from ..services.storage_service import secure_delete_file
        secure_delete_file(path)
    except OSError:
        pass


@router.get("/workpaper/{pan}")
def export_excel_workpaper(
    pan: str,
    case_id: str | None = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates and permanently persists multi-sheet CA Excel workpaper + consolidated JSON in customer stage folders."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        pan=pan,
        case_id=case_id,
        require_ca_role=True,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client with PAN {pan.upper()} not found.")

    resolved_tc = CanonicalTaxCaseService.resolve_tax_case(
        db=db, firm_id=actor.firm_id, client_id=client.id, case_id=case_id
    )
    eff_case_id = resolved_tc.id if resolved_tc else case_id
    res = persist_consolidated_json_and_excel(
        db=db,
        firm_id=actor.firm_id,
        client_id=client.id,
        case_id=eff_case_id,
        actor_label=f"{actor.actor_name} ({actor.role})",
    )
    xl_art = res["excel_artifact"]
    ay = res["assessment_year"]
    xl_bytes = PrivateStorageService.read_private_file(
        storage_path=xl_art.storage_path,
        expected_sha256=xl_art.sha256,
        is_encrypted=False,
    )

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        case_id=eff_case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="EXCEL_WORKPAPER_EXPORTED",
        client_name=client.name,
        pan=pan,
        details=f"Persisted and exported consolidated Excel workpaper '{xl_art.filename}' v{xl_art.version_number} for {pan.upper()}.",
        category="Deliverable Generation",
    )
    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="EXCEL_WORKPAPER_EXPORTED",
        details=f"Exported consolidated CA Excel audit workpaper v{xl_art.version_number} for {pan.upper()}.",
        pan=pan,
    )

    return Response(
        content=xl_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="CA_Audit_Workpaper_{pan.upper()}_AY{ay}.xlsx"',
            "X-Content-Type-Options": "nosniff",
            "X-Artifact-ID": xl_art.id,
            "X-Artifact-Version": str(xl_art.version_number),
            "X-Artifact-SHA256": xl_art.sha256,
            "X-Review-Locked": "true" if xl_art.review_locked else "false",
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/consolidated-json/{client_id}")
def export_consolidated_customer_json(
    client_id: str,
    case_id: str | None = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates, validates, persists, and serves consolidated customer JSON (02_extracted_json/)."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=True,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found.")
    res = persist_consolidated_json_and_excel(
        db=db,
        firm_id=actor.firm_id,
        client_id=client.id,
        case_id=case_id,
        actor_label=f"{actor.actor_name} ({actor.role})",
    )
    json_art = res["json_artifact"]
    raw_bytes = PrivateStorageService.read_private_file(
        storage_path=json_art.storage_path,
        expected_sha256=json_art.sha256,
        is_encrypted=False,
    )
    clean_name = sanitize_filename(json_art.filename)
    return Response(
        content=raw_bytes,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{clean_name}"',
            "X-Content-Type-Options": "nosniff",
            "X-Artifact-ID": json_art.id,
            "X-Artifact-Version": str(json_art.version_number),
            "X-Artifact-SHA256": json_art.sha256,
            "X-Review-Locked": "true" if json_art.review_locked else "false",
            "Cache-Control": "no-store, private",
        },
    )


def _serve_case_stage_json_artifact(
    *,
    db: Session,
    actor: ActorContext,
    client_id: str,
    case_id: str | None,
    artifact_type: str,
    default_filename: str,
    ensure_kind: str,
):
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=True,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found.")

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
    if not art or not art.storage_path or not os.path.exists(art.storage_path):
        ay = (resolved_tc.assessment_year if resolved_tc else None) or getattr(client, "assessment_year", None) or "2026-27"
        if ensure_kind in ("VALIDATION", "RECONCILIATION"):
            from .routes_reconcile import _execute_reconciliation_for_client

            _execute_reconciliation_for_client(
                db=db,
                actor=actor,
                client_id=client.id,
                client_pan=client.pan,
                client_name=client.name,
                case_id=eff_case_id,
                assessment_year=str(ay).replace("AY ", "").strip(),
            )
        elif ensure_kind == "TAX_COMPUTATION":
            from .routes_calculate import ClientTaxCalculateRequest, calculate_client_tax

            calculate_client_tax(
                client_id=client.id,
                req=ClientTaxCalculateRequest(case_id=eff_case_id, assessment_year=str(ay).replace("AY ", "").strip()),
                actor=actor,
                db=db,
            )
        art = repo.get_latest_generated_artifact(
            firm_id=actor.firm_id,
            client_id=client.id,
            artifact_type=artifact_type,
            case_id=eff_case_id,
        )
    if not art or not art.storage_path or not os.path.exists(art.storage_path):
        raise HTTPException(status_code=404, detail=f"Stage artifact '{default_filename}' is not generated yet.")

    try:
        raw_bytes = PrivateStorageService.read_private_file(
            storage_path=art.storage_path,
            expected_sha256=art.sha256,
            is_encrypted=False,
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    clean_name = sanitize_filename(art.filename or default_filename)
    return Response(
        content=raw_bytes,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{clean_name}"',
            "X-Content-Type-Options": "nosniff",
            "X-Artifact-ID": art.id,
            "X-Artifact-Version": str(art.version_number),
            "X-Artifact-SHA256": art.sha256,
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/validation-report/{client_id}")
def export_validation_report(
    client_id: str,
    case_id: str | None = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Downloads the locally persisted financial validation report (04_validation/)."""
    return _serve_case_stage_json_artifact(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        artifact_type="VALIDATION_REPORT_JSON",
        default_filename=f"validation_{client_id}.json",
        ensure_kind="VALIDATION",
    )


@router.get("/reconciliation-report/{client_id}")
def export_reconciliation_report(
    client_id: str,
    case_id: str | None = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Downloads the locally persisted 3-way reconciliation report (05_reconciliation/)."""
    return _serve_case_stage_json_artifact(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        artifact_type="RECONCILIATION_MATRIX_JSON",
        default_filename=f"reconciliation_{client_id}.json",
        ensure_kind="RECONCILIATION",
    )


@router.get("/tax-computation-report/{client_id}")
def export_tax_computation_report(
    client_id: str,
    case_id: str | None = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Downloads the locally persisted deterministic tax computation report (06_tax_computation/)."""
    return _serve_case_stage_json_artifact(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        artifact_type="TAX_COMPUTATION_JSON",
        default_filename=f"tax_computation_{client_id}.json",
        ensure_kind="TAX_COMPUTATION",
    )


@router.get("/artifacts/client/{client_id}")
def list_client_generated_artifacts(
    client_id: str,
    case_id: str | None = Query(None),
    artifact_type: str | None = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Lists all persisted JSON & Excel generated artifacts recorded in SQLite for the authorized client."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=True,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found.")
    arts = TaxpayerRepository(db).list_generated_artifacts(
        firm_id=actor.firm_id,
        client_id=client.id,
        case_id=case_id,
        artifact_type=artifact_type,
    )
    return [
        {
            "id": a.id,
            "firm_id": a.firm_id,
            "client_id": a.client_id,
            "case_id": a.case_id,
            "source_document_id": a.source_document_id,
            "artifact_type": a.artifact_type,
            "stage_folder": a.stage_folder,
            "filename": a.filename,
            "storage_path": a.storage_path,
            "sha256": a.sha256,
            "size_bytes": a.size_bytes,
            "version_number": int(a.version_number or 1),
            "is_latest": bool(a.is_latest),
            "is_reviewed_snapshot": bool(a.is_reviewed_snapshot),
            "review_locked": bool(a.review_locked),
            "supersedes_artifact_id": a.supersedes_artifact_id,
            "canonical_snapshot_version": a.canonical_snapshot_version,
            "canonical_snapshot_hash": a.canonical_snapshot_hash,
            "created_by": a.created_by,
            "created_at": a.created_at.isoformat() if a.created_at else None,
            "exists_on_disk": bool(a.storage_path and os.path.exists(a.storage_path)),
        }
        for a in arts
    ]


@router.get("/artifacts/{artifact_id}/download")
def download_persisted_artifact(
    artifact_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Downloads a persisted generated artifact by ID after strict RBAC & SHA-256 tamper verification."""
    repo = TaxpayerRepository(db)
    art = repo.get_generated_artifact_by_id(artifact_id)
    if not art:
        raise HTTPException(status_code=404, detail=f"Artifact '{artifact_id}' not found.")
    assert_client_case_access(
        actor,
        target_client_id=art.client_id,
        target_case_id=art.case_id,
        require_ca_role=True,
        target_firm_id=art.firm_id,
    )
    try:
        raw_bytes = PrivateStorageService.read_private_file(
            storage_path=art.storage_path,
            expected_sha256=art.sha256,
            is_encrypted=False,
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    clean_name = sanitize_filename(art.filename)
    media = (
        "application/json"
        if clean_name.lower().endswith(".json")
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    repo.add_audit_log(
        firm_id=art.firm_id,
        case_id=art.case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="GENERATED_ARTIFACT_DOWNLOADED",
        details=f"Downloaded artifact '{clean_name}' v{art.version_number} ({art.id}).",
        category="Deliverable Generation",
    )
    return Response(
        content=raw_bytes,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="{clean_name}"',
            "X-Content-Type-Options": "nosniff",
            "X-Artifact-ID": art.id,
            "X-Artifact-Version": str(art.version_number),
            "X-Artifact-SHA256": art.sha256,
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/cbdt-json/{pan}")
def export_cbdt_json(
    pan: str,
    case_id: str | None = Query(None),
    official: bool = Query(True, description="True = Official CBDT Draft-04 schema JSON (default); False = legacy debug preview"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates official CBDT filing schema JSON from the canonical tax case snapshot."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        pan=pan,
        case_id=case_id,
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client with PAN {pan.upper()} not found.")

    f16_data, f26as_data, _, _, calc_dict, client_merged, ay, canon_payload, _ = _load_validated_export_bundle(
        db, client, actor.firm_id, case_id=case_id
    )

    headers = {"Cache-Control": "no-store, private", "X-Content-Type-Options": "nosniff"}
    headers["X-Canonical-Snapshot-Version"] = str(calc_dict.get("canonical_snapshot_version") or 1)
    headers["X-Canonical-Snapshot-Hash"] = str(calc_dict.get("canonical_snapshot_hash") or "")

    if official:
        if getattr(client, "is_synthetic_demo", False):
            raise HTTPException(
                status_code=403,
                detail="Synthetic investor demo identities cannot be exported as live statutory CBDT portal JSON. Use Excel Workpaper or ITR Preparation PDF.",
            )
        itr_form = calc_dict.get("selected_itr_form")
        try:
            json_payload = OfficialCBDTPayloadBuilder.build_official_json(
                client_dict=client_merged,
                tax_comp_dict=calc_dict,
                canonical_payload=canon_payload,
                assessment_year=ay,
                itr_form=itr_form,
            )
            rep = OfficialSchemaValidator.validate_official_payload(
                official_payload=json_payload,
                itr_form=itr_form,
                assessment_year=ay,
                canonical_payload=canon_payload,
            )
        except UnsupportedStatutoryPeriodError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        headers["X-CBDT-Official-Schema-Verified"] = "true" if rep.official_schema_verified else "false"
        headers["X-CBDT-Schema-Version"] = str(rep.official_schema_version or "")
        headers["X-CBDT-Validation-Passed"] = "true" if rep.passed else "false"
        headers["X-CBDT-Schema-Compliance"] = "true" if rep.schema_compliance_passed else "false"
        headers["X-CBDT-Strict-CreationInfo-Passed"] = "true" if rep.strict_portal_creation_info_passed else "false"
        headers["X-CBDT-Category-A-Local"] = "true" if rep.category_a_validation_passed else "false"
        headers["X-CBDT-Software-ID-Registered"] = "true" if rep.software_id_registered else "false"
        headers["X-CBDT-Portal-Acceptance-Tested"] = "false"
    else:
        json_payload = CBDTJsonGenerator.generate_itr1_json(
            client=client_merged,
            tax_computation=calc_dict,
            f16_data=f16_data or {},
            f26as_data=f26as_data or {},
            assessment_year=ay,
        )
        headers["X-CBDT-Official-Schema-Verified"] = "false"
        headers["X-CBDT-Format"] = "LEGACY_PROTOTYPE_PREVIEW_NOT_FOR_PORTAL"

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        case_id=case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="CBDT_JSON_EXPORTED",
        client_name=client.name,
        pan=pan,
        details=f"Generated CBDT JSON snapshot v{calc_dict.get('canonical_snapshot_version')} (official={official}) for {pan.upper()}.",
        category="Deliverable Generation",
    )
    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="CBDT_JSON_EXPORTED",
        details=f"Generated CBDT JSON schema (official={official}) for {pan.upper()}.",
        pan=pan,
    )

    return JSONResponse(content=json_payload, headers=headers)
