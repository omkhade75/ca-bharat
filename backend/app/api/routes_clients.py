"""
Client Master & Taxpayer Discovery API Routes
Enforces multi-firm tenancy, Bearer authentication, role checks, and client/case ownership validation.
Persists all client records cleanly to DB via TaxpayerRepository + creates TaxCase automatically.
"""

import json
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends
from typing import List
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..db.models import DBTaxCase, DBCaseAssignment
from ..db.repository import TaxpayerRepository
from ..models.client_models import ClientProfile, DPDPConsentRecord
from ..services.case_manager import case_manager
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

    profiles = [db_client_to_profile(c, db) for c in db_clients]
    if actor.firm_id == DEFAULT_FIRM_ID:
        for p in profiles:
            mem = case_manager.get_client_by_id(p.id)
            if mem and mem.intake_discovery and not p.intake_discovery:
                p.intake_discovery = mem.intake_discovery
            case_manager.clients[p.pan] = p
    return profiles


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
        assert_client_case_access(actor, target_client_id=client.id, require_ca_role=True)

    repo = TaxpayerRepository(db)
    existing_same_firm = repo.get_client_by_pan(client.pan, firm_id=actor.firm_id)
    if existing_same_firm and actor.role == "CA_STAFF" and existing_same_firm.id not in actor.assigned_client_ids:
        raise HTTPException(status_code=403, detail="Access denied: CA staff not assigned to this existing client.")

    bank_no = client.bank_details.account_number if client.bank_details else None
    bank_ifsc = client.bank_details.ifsc_code if client.bank_details else None
    bank_name = client.bank_details.bank_name if client.bank_details else None

    db_payload = {
        "id": existing_same_firm.id if existing_same_firm else (client.id or f"cli-{uuid.uuid4().hex[:10]}"),
        "firm_id": actor.firm_id,
        "pan": client.pan.upper(),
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
        "is_synthetic_demo": False,
        "synthetic_case_key": None,
    }
    saved_db = repo.create_or_update_client(db_payload)

    effective_ay = getattr(client, "assessment_year", None) or "2026-27"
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
        is_synthetic_demo=False,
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
