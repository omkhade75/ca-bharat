"""
Client Master & Taxpayer Discovery API Routes
Enforces multi-firm tenancy, Bearer authentication, role checks, and client/case ownership validation.
Persists all client records cleanly to DB via TaxpayerRepository + creates TaxCase automatically.
"""

import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..db.models import (
    DBUser,
    DBClientProfile,
    DBTaxCase,
    DBCaseAssignment,
    DBClientInvitation,
    DBUploadedDocument,
    DBReconciliationItem,
    DBTaxComputation,
    DBDPDPConsent,
    DBCanonicalTaxCase,
    DBCanonicalFieldEntry,
    DBCanonicalFieldAudit,
    DBClientClarification,
    DBFilingApproval,
    DBFilingLifecycleEvent,
    DBFilingAcknowledgement,
    DBDocumentVersion,
    DBExtractionJob,
    DBGeneratedArtifact,
)
from ..db.repository import TaxpayerRepository
from ..models.client_models import ClientProfile, DPDPConsentRecord
from ..services.case_manager import case_manager
from ..services.storage_service import get_storage_root, secure_delete_file
from ..services.tenant_resolver import (
    db_client_to_profile,
    resolve_authorized_client,
    ensure_tax_case_for_client,
)
from .auth_context import (
    ActorContext,
    DEFAULT_FIRM_ID,
    require_authenticated_actor,
    assert_client_case_access,
)

router = APIRouter(prefix="/api/clients", tags=["Client Master"])


@router.get("", response_model=List[ClientProfile])
def list_clients(
    q: Optional[str] = Query(None, description="Optional case-insensitive filter on customer name, PAN, email, mobile, or storage folder"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Returns taxpayer profiles scoped to actor.firm_id and actor assignment permissions."""
    repo = TaxpayerRepository(db)
    db_clients = repo.get_all_clients(firm_id=actor.firm_id)

    if actor.role == "CLIENT" or actor.role == "CA_STAFF":
        allowed = set(actor.assigned_client_ids)
        db_clients = [c for c in db_clients if c.id in allowed]
    elif actor.assigned_client_ids:
        allowed = set(actor.assigned_client_ids)
        db_clients = [c for c in db_clients if c.id in allowed]

    if q and q.strip():
        needle = q.strip().lower()
        db_clients = [
            c for c in db_clients
            if needle in str(c.name or "").lower()
            or needle in str(c.pan or "").lower()
            or needle in str(c.email or "").lower()
            or needle in str(c.mobile or "").lower()
            or needle in str(getattr(c, "storage_folder_slug", "") or "").lower()
        ]

    profiles = [db_client_to_profile(c, db) for c in db_clients]
    if actor.firm_id == DEFAULT_FIRM_ID:
        for p in profiles:
            mem = case_manager.get_client_by_id(p.id)
            if mem and mem.intake_discovery and not p.intake_discovery:
                p.intake_discovery = mem.intake_discovery
            case_manager.clients[p.pan] = p
    return profiles


@router.get("/by-name/{customer_name}/documents")
def get_customer_documents_by_name(
    customer_name: str,
    case_id: Optional[str] = Query(None),
    assessment_year: Optional[str] = Query(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Retrieves every matching customer by name (exact or partial, case-insensitive) within actor.firm_id,
    together with all database uploaded documents and all stored stage artifacts in their named folder.
    """
    from pathlib import Path
    from ..services.storage_service import CUSTOMER_STAGE_FOLDERS, PrivateStorageService

    query_name = (customer_name or "").strip().lower()
    if not query_name:
        raise HTTPException(status_code=400, detail="Customer name query must not be empty.")

    repo = TaxpayerRepository(db)
    db_clients = repo.get_all_clients(firm_id=actor.firm_id)
    if actor.role in ("CLIENT", "CA_STAFF") or actor.assigned_client_ids:
        allowed = set(actor.assigned_client_ids)
        db_clients = [c for c in db_clients if c.id in allowed]

    matched = [
        c for c in db_clients
        if query_name in str(c.name or "").lower()
        or query_name in str(getattr(c, "storage_folder_slug", "") or "").lower()
    ]
    # Prefer exact matches first if any exist
    exact = [c for c in matched if str(c.name or "").strip().lower() == query_name]
    ordered = exact if exact else matched
    if not ordered:
        raise HTTPException(status_code=404, detail=f"No customer matching name '{customer_name}' found.")

    results = []
    for c in ordered:
        docs_q = db.query(DBUploadedDocument).filter(
            DBUploadedDocument.firm_id == actor.firm_id,
            DBUploadedDocument.client_id == c.id,
            DBUploadedDocument.archived_at.is_(None),
        )
        if case_id:
            docs_q = docs_q.filter(DBUploadedDocument.case_id == case_id)
        if assessment_year:
            docs_q = docs_q.filter(DBUploadedDocument.assessment_year.contains(assessment_year.replace("AY ", "").strip()))
        docs = docs_q.order_by(DBUploadedDocument.uploaded_at.desc()).all()

        cases = db.query(DBTaxCase).filter(DBTaxCase.client_id == c.id, DBTaxCase.firm_id == actor.firm_id).all()
        eff_ay = assessment_year or (cases[0].assessment_year if cases else "2026-27")
        dir_meta = PrivateStorageService.ensure_customer_case_directories(
            firm_id=actor.firm_id,
            client_id=c.id,
            customer_name=c.name,
            assessment_year=eff_ay,
            existing_folder_slug=getattr(c, "storage_folder_slug", None),
        )
        stage_files = {}
        for st in CUSTOMER_STAGE_FOLDERS:
            st_dir = Path(dir_meta["stage_paths"][st])
            if st_dir.exists():
                stage_files[st] = [
                    {
                        "filename": p.name,
                        "size_bytes": p.stat().st_size,
                        "path": str(p),
                    }
                    for p in sorted(st_dir.iterdir())
                    if p.is_file()
                ]
            else:
                stage_files[st] = []

        results.append(
            {
                "client_id": c.id,
                "name": c.name,
                "pan": c.pan,
                "storage_folder_slug": dir_meta["folder_slug"],
                "storage_folder_path": dir_meta["customer_folder_path"],
                "case_folder_path": dir_meta["case_folder_path"],
                "cases": [
                    {"case_id": tc.id, "assessment_year": tc.assessment_year, "selected_itr_form": tc.selected_itr_form}
                    for tc in cases
                ],
                "documents_count": len(docs),
                "documents": [
                    {
                        "id": d.id,
                        "case_id": d.case_id,
                        "assessment_year": d.assessment_year,
                        "filename": d.filename,
                        "original_filename": getattr(d, "original_filename", None) or d.filename,
                        "category": d.category,
                        "processing_status": d.processing_status,
                        "ca_review_status": d.ca_review_status,
                        "version_number": d.version_number,
                        "is_latest_version": bool(d.is_latest_version),
                        "storage_path": d.storage_path,
                        "extracted_json_path": d.extracted_json_path,
                    }
                    for d in docs
                ],
                "stage_files": stage_files,
            }
        )

    return {
        "query": customer_name,
        "matches_count": len(results),
        "customers": results,
    }


@router.get("/{pan}", response_model=ClientProfile)
def get_client(
    pan: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Retrieves single taxpayer client by PAN within actor.firm_id after verifying ownership."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        pan=pan.upper(),
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Taxpayer with PAN {pan.upper()} not found.")
    return client


@router.post("", response_model=ClientProfile)
def onboard_taxpayer(
    client: ClientProfile,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Onboards a new taxpayer profile in actor.firm_id; restricted to CA_PARTNER / CA_STAFF roles."""
    # For new onboarding inside actor's firm, verify CA role; assign staff automatically if CA_STAFF onboards
    if actor.role not in ("CA_PARTNER", "CA_STAFF"):
        assert_client_case_access(actor, target_client_id=client.id or "", require_ca_role=True)

    repo = TaxpayerRepository(db)
    existing_same_firm = repo.get_client_by_pan(client.pan, firm_id=actor.firm_id)
    if existing_same_firm and actor.role == "CA_STAFF" and existing_same_firm.id not in actor.assigned_client_ids:
        raise HTTPException(status_code=403, detail="Access denied: CA staff not assigned to this existing client.")

    bank_no = client.bank_details.account_number if client.bank_details else None
    bank_ifsc = client.bank_details.ifsc_code if client.bank_details else None
    bank_name = client.bank_details.bank_name if client.bank_details else None

    from ..services.storage_service import PrivateStorageService

    raw_cid = (client.id or "").strip()
    pan_upper = client.pan.upper()
    # Generate a unique opaque customer ID when caller omitted id; directory slug always scrubs any PAN/Aadhaar
    if existing_same_firm:
        resolved_client_id = existing_same_firm.id
    elif not raw_cid:
        resolved_client_id = f"cli-{uuid.uuid4().hex[:10]}"
    else:
        pk_collision = (
            db.query(DBClientProfile)
            .filter(DBClientProfile.id == raw_cid, DBClientProfile.firm_id != actor.firm_id)
            .first()
        )
        resolved_client_id = f"cli-{uuid.uuid4().hex[:10]}" if pk_collision else raw_cid

    effective_ay = getattr(client, "assessment_year", None) or "2026-27"
    dir_meta = PrivateStorageService.ensure_customer_case_directories(
        firm_id=actor.firm_id,
        client_id=resolved_client_id,
        customer_name=client.name,
        assessment_year=effective_ay,
        existing_folder_slug=getattr(existing_same_firm, "storage_folder_slug", None) if existing_same_firm else None,
    )

    db_payload = {
        "id": resolved_client_id,
        "firm_id": actor.firm_id,
        "pan": pan_upper,
        "name": client.name,
        "legal_type": client.legal_type.value if hasattr(client.legal_type, "value") else str(client.legal_type or "INDIVIDUAL"),
        "occupation_profile": client.occupation_profile.value if getattr(client, "occupation_profile", None) and hasattr(client.occupation_profile, "value") else client.occupation_profile,
        "residential_status": client.residential_status.value if hasattr(client.residential_status, "value") else str(client.residential_status or "RESIDENT"),
        "dob_or_doi": client.dob_or_doi,
        "category": client.category or "Individual - Salaried",
        "tier": client.advisory_tier or "Gold",
        "recommended_itr": client.recommended_itr or "ITR-1",
        "email": client.email,
        "mobile": client.mobile,
        "employer_or_trade_name": client.employer_or_trade_name,
        "tan": client.tan,
        "karta_name": client.karta_name,
        "karta_pan": client.karta_pan,
        "huf_deed_date": client.huf_deed_date,
        "entity_reg_no": client.entity_reg_no,
        "registered_office_address": client.registered_office_address,
        "responsible_person_name": client.responsible_person_name,
        "responsible_person_pan": client.responsible_person_pan,
        "responsible_person_designation": client.responsible_person_designation,
        "discovery_json": json.dumps(client.intake_discovery) if client.intake_discovery is not None else None,
        "bank_account_no": bank_no,
        "bank_ifsc": bank_ifsc,
        "bank_name": bank_name,
        "status": client.workflow_status or "DOCUMENTS_PENDING",
        "is_synthetic_demo": bool(getattr(client, "is_synthetic_demo", False)),
        "synthetic_case_key": None,
        "storage_folder_slug": dir_meta["folder_slug"],
        "storage_folder_path": dir_meta["customer_folder_path"],
    }
    saved_db = repo.create_or_update_client(db_payload)
    if not client.consent:
        consent = DPDPConsentRecord(
            consent_id=f"cst-{saved_db.pan.lower()}-auto",
            pan=saved_db.pan,
            client_name=saved_db.name,
            assessment_year=effective_ay,
            granted_at=datetime.now(timezone.utc).isoformat(),
            status="ACTIVE",
        )
    else:
        consent = client.consent

    tc = ensure_tax_case_for_client(
        db=db,
        client_id=saved_db.id,
        client_pan=saved_db.pan,
        firm_id=actor.firm_id,
        selected_itr_form=saved_db.recommended_itr or "ITR-1",
        assessment_year=effective_ay,
        is_synthetic_demo=bool(getattr(client, "is_synthetic_demo", False)),
    )

    if actor.role == "CA_STAFF":
        exists_assign = (
            db.query(DBCaseAssignment)
            .filter(DBCaseAssignment.case_id == tc.id, DBCaseAssignment.user_id == actor.actor_id)
            .first()
        )
        if not exists_assign:
            db.add(
                DBCaseAssignment(
                    id=f"assign-{uuid.uuid4().hex[:10]}",
                    firm_id=actor.firm_id,
                    case_id=tc.id,
                    client_id=saved_db.id,
                    user_id=actor.actor_id,
                    assignment_role="STAFF",
                    assigned_by=actor.actor_name,
                )
            )
            db.commit()

    saved = db_client_to_profile(saved_db, db)
    if not saved.consent:
        saved.consent = consent

    if actor.firm_id == DEFAULT_FIRM_ID:
        case_manager.clients[saved.pan] = saved

    repo.add_audit_log(
        firm_id=actor.firm_id,
        case_id=tc.id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="TAXPAYER_ONBOARDED",
        client_name=saved.name,
        pan=saved.pan,
        details=f"Onboarded {saved.name} ({saved.pan}) as {saved.legal_type.value if hasattr(saved.legal_type, 'value') else saved.legal_type} ({saved.category}).",
        category="Client Master",
    )
    return saved


@router.get("/{pan}/intake")
def get_taxpayer_intake(
    pan: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Retrieves 5-head income discovery, prior year info, and tax intake data with tenant & ownership validation."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        pan=pan.upper(),
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Taxpayer with PAN {pan.upper()} not found.")
    return {
        "client_id": client.id,
        "pan": client.pan,
        "name": client.name,
        "legal_type": client.legal_type,
        "occupation_profile": client.occupation_profile,
        "intake_discovery": client.intake_discovery or {},
    }


@router.put("/{pan}/intake")
def update_taxpayer_intake(
    pan: str,
    intake_data: dict,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Updates 5-head income discovery, prior year benchmark, and deduction claims with ownership validation."""
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        pan=pan.upper(),
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Taxpayer with PAN {pan.upper()} not found.")

    repo = TaxpayerRepository(db)
    db_client = repo.get_client_by_id(client.id, firm_id=actor.firm_id)
    if db_client:
        existing_disc = {}
        if db_client.discovery_json:
            try:
                existing_disc = json.loads(db_client.discovery_json)
            except Exception:
                existing_disc = {}
        merged = {**existing_disc, **intake_data}
        db_client.discovery_json = json.dumps(merged)
        db_client.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(db_client)
        updated = db_client_to_profile(db_client, db)
    else:
        updated = case_manager.update_client_intake(pan, intake_data)

    if actor.firm_id == DEFAULT_FIRM_ID:
        case_manager.update_client_intake(pan, intake_data)

    repo.add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="INTAKE_DISCOVERY_UPDATED",
        client_name=updated.name,
        pan=updated.pan,
        details=f"Updated tax discovery questionnaire and checklist for {updated.name} ({updated.pan}).",
        category="Intake Discovery",
    )
    return {"status": "SUCCESS", "client_id": updated.id, "pan": updated.pan, "intake_discovery": updated.intake_discovery}


def _purge_clients_and_records(db: Session, firm_id: str, client_rows: List[DBClientProfile]) -> int:
    if not client_rows:
        return 0
    client_ids = [c.id for c in client_rows]
    client_pans = [c.pan for c in client_rows if c.pan]
    case_ids = [
        tc.id
        for tc in db.query(DBTaxCase)
        .filter(DBTaxCase.firm_id == firm_id, DBTaxCase.client_id.in_(client_ids))
        .all()
    ]
    # Remove linked CLIENT portal users completely, and safely clear any stray links
    portal_client_users = (
        db.query(DBUser)
        .filter(DBUser.linked_client_id.in_(client_ids), DBUser.role == "CLIENT")
        .all()
    )
    portal_user_ids = [u.id for u in portal_client_users]
    if portal_user_ids:
        db.query(DBUser).filter(DBUser.id.in_(portal_user_ids)).delete(synchronize_session=False)
    db.query(DBUser).filter(DBUser.linked_client_id.in_(client_ids)).update(
        {"linked_client_id": None}, synchronize_session=False
    )
    db.query(DBClientInvitation).filter(DBClientInvitation.client_id.in_(client_ids)).delete(synchronize_session=False)

    docs = db.query(DBUploadedDocument).filter(DBUploadedDocument.client_id.in_(client_ids)).all()
    doc_ids = [d.id for d in docs]
    for d in docs:
        if d.storage_path:
            secure_delete_file(d.storage_path)
        if getattr(d, "extracted_json_path", None):
            secure_delete_file(d.extracted_json_path)

    # Also unlink all generated artifacts (Excel workbooks, prepared ITRs, reports), versions & acks from local disk
    artifacts_to_purge = db.query(DBGeneratedArtifact).filter(
        (DBGeneratedArtifact.client_id.in_(client_ids))
        | (DBGeneratedArtifact.source_document_id.in_(doc_ids) if doc_ids else False)
    ).all()
    for art in artifacts_to_purge:
        if getattr(art, "storage_path", None):
            secure_delete_file(art.storage_path)

    versions_to_purge = db.query(DBDocumentVersion).filter(
        (DBDocumentVersion.client_id.in_(client_ids))
        | (DBDocumentVersion.document_id.in_(doc_ids) if doc_ids else False)
    ).all()
    for ver in versions_to_purge:
        if getattr(ver, "storage_path", None):
            secure_delete_file(ver.storage_path)

    acks_to_purge = db.query(DBFilingAcknowledgement).filter(
        (DBFilingAcknowledgement.client_id.in_(client_ids))
        | (DBFilingAcknowledgement.case_id.in_(case_ids) if case_ids else False)
    ).all()
    for ack in acks_to_purge:
        if getattr(ack, "ack_pdf_path", None):
            secure_delete_file(ack.ack_pdf_path)

    if doc_ids:
        db.query(DBExtractionJob).filter(DBExtractionJob.document_id.in_(doc_ids)).delete(synchronize_session=False)
        db.query(DBDocumentVersion).filter(DBDocumentVersion.document_id.in_(doc_ids)).delete(synchronize_session=False)
        db.query(DBGeneratedArtifact).filter(DBGeneratedArtifact.source_document_id.in_(doc_ids)).delete(synchronize_session=False)
    db.query(DBExtractionJob).filter(DBExtractionJob.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBDocumentVersion).filter(DBDocumentVersion.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBGeneratedArtifact).filter(DBGeneratedArtifact.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBUploadedDocument).filter(DBUploadedDocument.client_id.in_(client_ids)).delete(synchronize_session=False)

    canon_ids = [
        cn.id
        for cn in db.query(DBCanonicalTaxCase)
        .filter((DBCanonicalTaxCase.client_id.in_(client_ids)) | (DBCanonicalTaxCase.case_id.in_(case_ids) if case_ids else False))
        .all()
    ]
    if canon_ids:
        db.query(DBCanonicalFieldAudit).filter(DBCanonicalFieldAudit.canonical_case_id.in_(canon_ids)).delete(synchronize_session=False)
        db.query(DBCanonicalFieldEntry).filter(DBCanonicalFieldEntry.canonical_case_id.in_(canon_ids)).delete(synchronize_session=False)
    db.query(DBCanonicalFieldAudit).filter(DBCanonicalFieldAudit.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBCanonicalFieldEntry).filter(DBCanonicalFieldEntry.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBClientClarification).filter(DBClientClarification.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBFilingApproval).filter(DBFilingApproval.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBFilingLifecycleEvent).filter(DBFilingLifecycleEvent.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBFilingAcknowledgement).filter(DBFilingAcknowledgement.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBCaseAssignment).filter(DBCaseAssignment.client_id.in_(client_ids)).delete(synchronize_session=False)
    if case_ids:
        db.query(DBClientClarification).filter(DBClientClarification.case_id.in_(case_ids)).delete(synchronize_session=False)
        db.query(DBFilingApproval).filter(DBFilingApproval.case_id.in_(case_ids)).delete(synchronize_session=False)
        db.query(DBFilingLifecycleEvent).filter(DBFilingLifecycleEvent.case_id.in_(case_ids)).delete(synchronize_session=False)
        db.query(DBFilingAcknowledgement).filter(DBFilingAcknowledgement.case_id.in_(case_ids)).delete(synchronize_session=False)
        db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.case_id.in_(case_ids)).delete(synchronize_session=False)
        db.query(DBCaseAssignment).filter(DBCaseAssignment.case_id.in_(case_ids)).delete(synchronize_session=False)

    db.query(DBReconciliationItem).filter(DBReconciliationItem.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBTaxComputation).filter(DBTaxComputation.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBDPDPConsent).filter(DBDPDPConsent.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.query(DBTaxCase).filter(DBTaxCase.firm_id == firm_id, DBTaxCase.client_id.in_(client_ids)).delete(synchronize_session=False)
    db.flush()

    # Collect local customer directories confined inside get_storage_root() before removing rows
    storage_root = get_storage_root()
    candidate_dirs = set()
    for c in client_rows:
        slug = getattr(c, "storage_folder_slug", None)
        explicit_dir = getattr(c, "storage_folder_path", None)
        if explicit_dir:
            candidate_dirs.add(Path(explicit_dir))
        if slug:
            candidate_dirs.add(storage_root / firm_id / slug)
        if c.id:
            candidate_dirs.add(storage_root / firm_id / c.id)

    db.query(DBClientProfile).filter(
        DBClientProfile.firm_id == firm_id, DBClientProfile.id.in_(client_ids)
    ).delete(synchronize_session=False)
    db.commit()

    # Remove the local customer directories strictly inside storage_root
    for folder in candidate_dirs:
        try:
            resolved = folder.resolve()
            if resolved != storage_root and resolved != (storage_root / firm_id).resolve() and resolved.is_relative_to(storage_root) and resolved.exists():
                shutil.rmtree(resolved, ignore_errors=True)
        except OSError:
            pass

    if firm_id == DEFAULT_FIRM_ID:
        for pan in client_pans:
            case_manager.clients.pop(pan, None)
    return len(client_ids)


@router.delete("")
def clear_firm_clients(
    demo_mode: bool = Query(False, description="Clear synthetic demo clients when True, or real clients when False"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Deletes all clients (real or demo) inside actor.firm_id. Restricted to CA_PARTNER."""
    if actor.role != "CA_PARTNER":
        raise HTTPException(status_code=403, detail="Only a CA Partner can clear the client directory.")
    rows = (
        db.query(DBClientProfile)
        .filter(
            DBClientProfile.firm_id == actor.firm_id,
            DBClientProfile.is_synthetic_demo == bool(demo_mode),
        )
        .all()
    )
    deleted_count = _purge_clients_and_records(db, actor.firm_id, rows)
    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="CLEAR_ALL_CLIENTS",
        details=f"Cleared {deleted_count} client profile(s) ({'sample demo' if demo_mode else 'firm directory'}) from database.",
        category="Firm Administration",
    )
    return {"status": "CLEARED", "deleted_count": deleted_count}


@router.delete("/{client_id}")
def delete_single_client(
    client_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Deletes one client and all associated tax records inside actor.firm_id."""
    if actor.role not in ("CA_PARTNER", "CA_STAFF"):
        raise HTTPException(status_code=403, detail="CA role required to remove client records.")
    row = (
        db.query(DBClientProfile)
        .filter(
            DBClientProfile.firm_id == actor.firm_id,
            (DBClientProfile.id == client_id) | (DBClientProfile.pan == client_id.upper()),
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Client profile not found in firm directory.")
    if actor.role == "CA_STAFF" and actor.assigned_client_ids and row.id not in actor.assigned_client_ids:
        raise HTTPException(status_code=403, detail="Access denied for unassigned client record.")
    name, pan = row.name, row.pan
    _purge_clients_and_records(db, actor.firm_id, [row])
    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="CLIENT_DELETED",
        client_name=name,
        pan=pan,
        details=f"Deleted client profile {name} ({pan}) from database.",
        category="Firm Administration",
    )
    return {"status": "DELETED", "client_id": client_id}
