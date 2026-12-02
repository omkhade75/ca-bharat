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
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..db.repository import TaxpayerRepository
from ..services.excel_generator import CAWorkpaperExcelGenerator
from ..services.cbdt_json_generator import CBDTJsonGenerator
from ..services.canonical_service import CanonicalTaxCaseService
from ..services.official_schema_validator import OfficialCBDTPayloadBuilder, OfficialSchemaValidator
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
    """Generates complete 7-sheet ICAI-standard Excel workpaper from canonical snapshot; restricted to CA Partner & Staff."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        pan=pan,
        case_id=case_id,
        require_ca_role=True,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client with PAN {pan.upper()} not found.")

    f16_data, f26as_data, ais_data, recon, calc_dict, client_merged, ay, canon_payload, eff_case_id = _load_validated_export_bundle(
        db, client, actor.firm_id, case_id=case_id
    )

    doc_bundle = resolve_client_documents_for_engine(
        db=db, client_id=client.id, client_pan=client.pan, case_id=eff_case_id
    )
    wb_view = CanonicalTaxCaseService.compile_workbench_view(
        db=db, firm_id=actor.firm_id, client_id=client.id, case_id=eff_case_id
    )
    wb_dict = wb_view.model_dump()
    val_findings = (canon_payload.get("financial_validation") or {}).get("findings") or []
    src_docs = doc_bundle.get("source_documents") or doc_bundle.get("validated_documents") or canon_payload.get("source_documents") or []
    ext_items = doc_bundle.get("line_items") or []
    ca_corr = [ev.model_dump() for ev in (wb_view.recent_field_audits or [])]

    repo = TaxpayerRepository(db)
    db_logs = repo.get_all_audit_logs(limit=25, firm_id=actor.firm_id)
    relevant_logs = [
        {
            "id": l.id,
            "timestamp": str(l.timestamp or ""),
            "actor": l.actor,
            "action": l.action,
            "details": l.details,
            "snapshot_ref": f"v{calc_dict.get('canonical_snapshot_version') or 1}",
        }
        for l in db_logs
        if (l.case_id == eff_case_id) or (l.pan and l.pan.upper() == pan.upper())
    ]

    with tempfile.NamedTemporaryFile(
        prefix=f"ca_wp_{actor.firm_id[:8]}_{pan.upper()}_AY{ay}_",
        suffix=".xlsx",
        delete=False,
    ) as tmp_f:
        file_path = tmp_f.name

    CAWorkpaperExcelGenerator.generate_workpaper(
        client=client_merged,
        f16_data=f16_data,
        f26as_data=f26as_data,
        ais_data=ais_data,
        reconciliation=recon.model_dump() if recon else None,
        tax_comp=calc_dict,
        output_path=file_path,
        audit_events=relevant_logs,
        canon_payload=canon_payload,
        documents=src_docs,
        extracted_line_items=ext_items,
        validation_findings=val_findings,
        workbench_view=wb_dict,
        ca_corrections=ca_corr,
    )

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        case_id=case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="EXCEL_WORKPAPER_EXPORTED",
        client_name=client.name,
        pan=pan,
        details=f"Exported 19-sheet CA + 7-sheet statutory Excel workpaper v{calc_dict.get('canonical_snapshot_version')} for {pan.upper()}.",
        category="Deliverable Generation",
    )
    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="EXCEL_WORKPAPER_EXPORTED",
        details=f"Exported 19-sheet CA + 7-sheet statutory Excel audit workpaper for {pan.upper()}.",
        pan=pan,
    )

    return FileResponse(
        path=file_path,
        filename=f"CA_Audit_Workpaper_{pan.upper()}_AY{ay}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        background=BackgroundTask(_remove_temp_export_file, file_path),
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
