"""
Firm Administration, Staff RBAC Assignment & Client Portal Invitation Routes (/api/firm)
Enforces multi-firm tenancy and Partner-only administrative controls.
"""

import uuid
import json
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..db.models import (
    DBFirm,
    DBUser,
    DBClientProfile,
    DBTaxCase,
    DBCanonicalTaxCase,
    DBUploadedDocument,
    DBDPDPConsent,
    DBClientClarification,
    DBCaseAssignment,
    DBClientInvitation,
    DBReconciliationItem,
)
from ..db.repository import TaxpayerRepository
from ..services.document_completeness import compute_case_document_completeness
from .auth_context import (
    ActorContext,
    CA_PRIVILEGED_ROLES,
    hash_password,
    require_authenticated_actor,
    assert_client_case_access,
)

router = APIRouter(prefix="/api/firm", tags=["Firm Administration & Cases"])


class CreateFirmUserRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=128)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = "CA_STAFF"  # CA_STAFF | CA_PARTNER
    icai_membership_no: Optional[str] = None
    phone: Optional[str] = None


class UpdateFirmUserRequest(BaseModel):
    is_active: Optional[bool] = None
    role: Optional[str] = None
    full_name: Optional[str] = None
    icai_membership_no: Optional[str] = None
    phone: Optional[str] = None


class CreateTaxCaseRequest(BaseModel):
    client_id: str
    assessment_year: str = "2025-26"
    period_type: str = "ASSESSMENT_YEAR"
    statutory_version_id: str = "1961_AY2025_26"
    assigned_staff_id: Optional[str] = None


class AssignStaffRequest(BaseModel):
    staff_user_id: str
    assignment_role: str = "STAFF"  # STAFF | PARTNER


class InviteClientRequest(BaseModel):
    email: Optional[str] = None
    case_id: Optional[str] = None
    expires_hours: int = 168  # 7 days default


@router.get("")
def get_firm_profile(
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Returns firm summary for authenticated CA Partner / CA Staff (denies CLIENT)."""
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(status_code=403, detail="Firm workspace is restricted to CA Partner and CA Staff.")
    firm = db.query(DBFirm).filter(DBFirm.id == actor.firm_id).first()
    if not firm:
        raise HTTPException(status_code=404, detail="Firm profile not found.")
    return {
        "id": firm.id,
        "name": firm.name,
        "icai_frn": firm.icai_frn,
        "pan": firm.pan,
        "head_office_address": firm.head_office_address,
        "is_active": firm.is_active,
    }


@router.get("/users")
def list_firm_users(
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Lists CA Partners and CA Staff belonging strictly to the actor's firm (never password hashes)."""
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(status_code=403, detail="Only firm members can view the firm roster.")
    users = (
        db.query(DBUser)
        .filter(DBUser.firm_id == actor.firm_id, DBUser.role.in_(["CA_PARTNER", "CA_STAFF"]))
        .order_by(DBUser.role.asc(), DBUser.full_name.asc())
        .all()
    )
    assignments = db.query(DBCaseAssignment).filter(DBCaseAssignment.firm_id == actor.firm_id).all()
    counts = {}
    for a in assignments:
        counts[a.user_id] = counts.get(a.user_id, 0) + 1

    return [
        {
            "id": u.id,
            "firm_id": u.firm_id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "icai_membership_no": u.icai_membership_no,
            "phone": u.phone,
            "is_active": u.is_active,
            "assigned_cases_count": counts.get(u.id, 0),
        }
        for u in users
    ]


@router.post("/users")
def create_firm_user(
    payload: CreateFirmUserRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """CA Partner adds a new CA Staff (or co-Partner) account inside their firm."""
    assert_client_case_access(actor, target_client_id=None, require_ca_role=True, require_partner_role=True)

    role_upper = payload.role.strip().upper()
    if role_upper not in ("CA_STAFF", "CA_PARTNER"):
        raise HTTPException(status_code=400, detail="Role must be CA_STAFF or CA_PARTNER.")

    clean_email = payload.email.strip().lower()
    if db.query(DBUser).filter(DBUser.email == clean_email).first():
        raise HTTPException(status_code=409, detail="Email is already registered.")

    try:
        pw_hash = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    user = DBUser(
        id=f"usr-staff-{uuid.uuid4().hex[:10]}",
        firm_id=actor.firm_id,
        email=clean_email,
        full_name=payload.full_name.strip(),
        password_hash=pw_hash,
        role=role_upper,
        icai_membership_no=payload.icai_membership_no.strip() if payload.icai_membership_no else None,
        phone=payload.phone.strip() if payload.phone else None,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="FIRM_STAFF_ADDED",
        details=f"Added {user.full_name} ({user.email}) with role {user.role}.",
        category="Firm Administration",
    )

    return {
        "id": user.id,
        "firm_id": user.firm_id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "icai_membership_no": user.icai_membership_no,
        "phone": user.phone,
        "is_active": user.is_active,
        "assigned_cases_count": 0,
    }


@router.patch("/users/{user_id}")
def update_firm_user(
    user_id: str,
    payload: UpdateFirmUserRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """CA Partner enables, disables, or updates a staff user within the same firm."""
    assert_client_case_access(actor, target_client_id=None, require_ca_role=True, require_partner_role=True)
    target = db.query(DBUser).filter(DBUser.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Firm user not found.")
    if target.firm_id != actor.firm_id:
        raise HTTPException(status_code=403, detail="Access denied: cross-firm user modification blocked.")
    if target.id == actor.actor_id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="Partner cannot deactivate their own active session.")

    if payload.is_active is not None:
        target.is_active = payload.is_active
    if payload.role and payload.role.strip().upper() in ("CA_STAFF", "CA_PARTNER"):
        if target.id == actor.actor_id and payload.role.strip().upper() != "CA_PARTNER":
            raise HTTPException(status_code=400, detail="Partner cannot downgrade their own active role.")
        target.role = payload.role.strip().upper()
    if payload.full_name and payload.full_name.strip():
        target.full_name = payload.full_name.strip()
    if payload.icai_membership_no is not None:
        target.icai_membership_no = payload.icai_membership_no.strip() or None
    if payload.phone is not None:
        target.phone = payload.phone.strip() or None

    db.commit()
    db.refresh(target)
    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="FIRM_STAFF_UPDATED",
        details=f"Updated firm member {target.full_name} ({target.email}) -> role={target.role}, active={target.is_active}.",
        category="Firm Administration",
    )
    return {
        "id": target.id,
        "firm_id": target.firm_id,
        "email": target.email,
        "full_name": target.full_name,
        "role": target.role,
        "icai_membership_no": target.icai_membership_no,
        "phone": target.phone,
        "is_active": target.is_active,
    }


@router.delete("/users/{user_id}")
def delete_firm_user(
    user_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """CA Partner deletes a staff/co-partner user from the firm cleanly while safeguarding firm continuity."""
    assert_client_case_access(actor, target_client_id=None, require_ca_role=True, require_partner_role=True)
    target = db.query(DBUser).filter(DBUser.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Firm user not found.")
    if target.firm_id != actor.firm_id:
        raise HTTPException(status_code=403, detail="Access denied: cross-firm user deletion blocked.")
    if target.id == actor.actor_id:
        raise HTTPException(status_code=400, detail="Partner cannot delete their own currently active session user.")
    if target.role == "CA_PARTNER":
        other_active_partners = (
            db.query(DBUser)
            .filter(
                DBUser.firm_id == actor.firm_id,
                DBUser.role == "CA_PARTNER",
                DBUser.is_active == True,  # noqa: E712
                DBUser.id != target.id,
            )
            .count()
        )
        if other_active_partners == 0:
            raise HTTPException(status_code=400, detail="Firm must retain at least one active CA Partner.")

    target_name, target_email, target_role = target.full_name, target.email, target.role
    db.query(DBCaseAssignment).filter(DBCaseAssignment.user_id == target.id).delete(synchronize_session=False)
    db.delete(target)
    db.commit()

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="FIRM_STAFF_DELETED",
        details=f"Removed firm member {target_name} ({target_email}, {target_role}) and cleared case assignments.",
        category="Firm Administration",
    )
    return {"status": "DELETED", "user_id": user_id}


@router.get("/cases")
def list_firm_tax_cases(
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Lists active tax cases:
    - CA_PARTNER sees all tax cases in actor.firm_id.
    - CA_STAFF sees ONLY tax cases explicitly assigned in DBCaseAssignment.
    - CLIENT gets 403 (must use /api/portal/*).
    """
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(status_code=403, detail="CA case queue is restricted to firm partners and staff.")

    query = db.query(DBTaxCase).filter(DBTaxCase.firm_id == actor.firm_id)
    if actor.role == "CA_STAFF":
        if not actor.allowed_case_ids:
            return []
        query = query.filter(DBTaxCase.id.in_(actor.allowed_case_ids))

    cases = query.order_by(DBTaxCase.created_at.desc()).all()
    clients = {
        c.id: c
        for c in db.query(DBClientProfile).filter(DBClientProfile.firm_id == actor.firm_id).all()
    }
    staff_users = {
        u.id: u.full_name
        for u in db.query(DBUser).filter(DBUser.firm_id == actor.firm_id).all()
    }
    assignments = db.query(DBCaseAssignment).filter(DBCaseAssignment.firm_id == actor.firm_id).all()
    staff_map = {}
    for a in assignments:
        if a.assignment_role == "STAFF":
            staff_map[a.case_id] = {"user_id": a.user_id, "name": staff_users.get(a.user_id, "Assigned Staff")}

    out = []
    for tc in cases:
        cli = clients.get(tc.client_id)
        staff_info = staff_map.get(tc.id)
        out.append(
            {
                "id": tc.id,
                "firm_id": tc.firm_id,
                "client_id": tc.client_id,
                "client_name": cli.name if cli else tc.client_pan,
                "client_pan": tc.client_pan,
                "assessment_year": tc.assessment_year,
                "period_type": tc.period_type,
                "statutory_version_id": tc.statutory_version_id,
                "selected_itr_form": tc.selected_itr_form,
                "workflow_status": tc.workflow_status,
                "ca_review_status": tc.ca_review_status,
                "is_locked": tc.is_locked,
                "assigned_staff_id": staff_info["user_id"] if staff_info else tc.assigned_staff_id,
                "assigned_staff_name": staff_info["name"] if staff_info else None,
            }
        )
    return out


@router.post("/cases")
def create_tax_case(
    payload: CreateTaxCaseRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Creates a tax case under actor.firm_id for a firm client."""
    assert_client_case_access(actor, target_client_id=payload.client_id, require_ca_role=True, require_partner_role=True)

    client = db.query(DBClientProfile).filter(DBClientProfile.id == payload.client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Taxpayer client not found.")
    if client.firm_id != actor.firm_id:
        raise HTTPException(status_code=403, detail="Access denied: cross-firm client reference.")

    ay_clean = payload.assessment_year.replace("AY ", "").strip()
    case_id = f"case-{client.id}-{ay_clean.lower().replace('-', '')}-{uuid.uuid4().hex[:6]}"
    tax_case = DBTaxCase(
        id=case_id,
        firm_id=actor.firm_id,
        client_id=client.id,
        client_pan=client.pan,
        assessment_year=ay_clean,
        period_type=payload.period_type,
        statutory_version_id=payload.statutory_version_id,
        selected_itr_form=client.recommended_itr or "ITR-1 (Sahaj)",
        workflow_status="DOCUMENTS_PENDING",
        ca_review_status="PENDING_CA_REVIEW",
        assigned_partner_id=actor.actor_id,
        assigned_staff_id=payload.assigned_staff_id,
    )
    db.add(tax_case)
    db.flush()

    if payload.assigned_staff_id:
        staff_user = db.query(DBUser).filter(
            DBUser.id == payload.assigned_staff_id,
            DBUser.firm_id == actor.firm_id,
        ).first()
        if not staff_user:
            raise HTTPException(status_code=404, detail="Assigned staff user not found in firm.")
        db.add(
            DBCaseAssignment(
                id=f"assign-{uuid.uuid4().hex[:10]}",
                firm_id=actor.firm_id,
                case_id=tax_case.id,
                client_id=client.id,
                user_id=staff_user.id,
                assignment_role="STAFF",
                assigned_by=actor.actor_name,
            )
        )

    db.commit()
    db.refresh(tax_case)
    return {
        "id": tax_case.id,
        "firm_id": tax_case.firm_id,
        "client_id": tax_case.client_id,
        "client_pan": tax_case.client_pan,
        "assessment_year": tax_case.assessment_year,
        "statutory_version_id": tax_case.statutory_version_id,
        "workflow_status": tax_case.workflow_status,
    }


@router.post("/cases/{case_id}/assign")
def assign_staff_to_case(
    case_id: str,
    payload: AssignStaffRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """CA Partner assigns a CA Staff member to a firm's tax case."""
    assert_client_case_access(actor, target_client_id=None, require_ca_role=True, require_partner_role=True)

    tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tax_case:
        raise HTTPException(status_code=404, detail="Tax case not found.")
    if tax_case.firm_id != actor.firm_id:
        raise HTTPException(status_code=403, detail="Access denied: cross-firm case assignment blocked.")

    staff = db.query(DBUser).filter(DBUser.id == payload.staff_user_id).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff user not found.")
    if staff.firm_id != actor.firm_id:
        raise HTTPException(status_code=403, detail="Access denied: cannot assign user from another firm.")
    if staff.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(status_code=400, detail="Only CA_STAFF or CA_PARTNER can be assigned to tax cases.")

    existing = (
        db.query(DBCaseAssignment)
        .filter(DBCaseAssignment.case_id == case_id, DBCaseAssignment.user_id == staff.id)
        .first()
    )
    if not existing:
        db.add(
            DBCaseAssignment(
                id=f"assign-{uuid.uuid4().hex[:10]}",
                firm_id=actor.firm_id,
                case_id=case_id,
                client_id=tax_case.client_id,
                user_id=staff.id,
                assignment_role=payload.assignment_role.upper(),
                assigned_by=actor.actor_name,
            )
        )
    if payload.assignment_role.upper() == "STAFF":
        tax_case.assigned_staff_id = staff.id

    db.commit()
    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        case_id=case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="CASE_STAFF_ASSIGNED",
        pan=tax_case.client_pan,
        details=f"Assigned {staff.full_name} ({staff.role}) to tax case {case_id}.",
        category="Firm Administration",
    )

    return {
        "status": "ASSIGNED",
        "case_id": case_id,
        "client_id": tax_case.client_id,
        "staff_user_id": staff.id,
        "staff_name": staff.full_name,
    }


@router.post("/clients/{client_id}/invite")
def invite_client_to_portal(
    client_id: str,
    payload: InviteClientRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates a single-use signed Client Portal onboarding invitation token."""
    assert_client_case_access(actor, target_client_id=client_id, require_ca_role=True, require_partner_role=True)

    client = db.query(DBClientProfile).filter(DBClientProfile.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Taxpayer client not found.")
    if client.firm_id != actor.firm_id:
        raise HTTPException(status_code=403, detail="Access denied: cross-firm client invitation blocked.")

    invited_email = (payload.email or client.email or "").strip().lower()
    if not invited_email or "@" not in invited_email:
        raise HTTPException(status_code=400, detail="Valid client email address is required for portal invite.")

    case_id = payload.case_id
    if not case_id:
        latest_case = (
            db.query(DBTaxCase)
            .filter(DBTaxCase.client_id == client.id, DBTaxCase.firm_id == actor.firm_id)
            .order_by(DBTaxCase.created_at.desc())
            .first()
        )
        case_id = latest_case.id if latest_case else None

    bounded_hours = min(max(1, int(payload.expires_hours or 168)), 720)
    raw_token = secrets.token_urlsafe(24)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=bounded_hours)

    # Revoke any lingering PENDING invites for this client in the firm
    db.query(DBClientInvitation).filter(
        DBClientInvitation.firm_id == actor.firm_id,
        DBClientInvitation.client_id == client.id,
        DBClientInvitation.status == "PENDING",
    ).update({"status": "REVOKED"}, synchronize_session=False)

    invite = DBClientInvitation(
        id=f"inv-{uuid.uuid4().hex[:10]}",
        firm_id=actor.firm_id,
        client_id=client.id,
        case_id=case_id,
        invited_email=invited_email,
        client_name=client.name,
        token_hash=token_hash,
        status="PENDING",
        expires_at=expires_at,
        created_by=actor.actor_name,
    )
    db.add(invite)
    db.commit()

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        case_id=case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="CLIENT_PORTAL_INVITE_CREATED",
        client_name=client.name,
        pan=client.pan,
        details=f"Issued Client Portal invite for {invited_email} (Expires: {expires_at.isoformat()}).",
        category="Client Onboarding",
    )

    return {
        "invitation_id": invite.id,
        "client_id": client.id,
        "case_id": case_id,
        "invited_email": invited_email,
        "invite_token": raw_token,
        "invite_path": f"/invite/{raw_token}",
        "expires_at": expires_at.isoformat(),
    }


@router.post("/clients/{client_id}/upload-link")
def create_client_upload_link(
    client_id: str,
    payload: Optional[InviteClientRequest] = None,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Generates a client-isolated secure multi-file upload link (/client-upload/{token}) stored locally in private vault."""
    assert_client_case_access(actor, target_client_id=client_id, require_ca_role=True)

    client = db.query(DBClientProfile).filter(DBClientProfile.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Taxpayer client not found.")
    if client.firm_id != actor.firm_id:
        raise HTTPException(status_code=403, detail="Access denied: cross-firm client upload link blocked.")

    case_id = payload.case_id if payload else None
    if not case_id:
        latest_case = (
            db.query(DBTaxCase)
            .filter(DBTaxCase.client_id == client.id, DBTaxCase.firm_id == actor.firm_id)
            .order_by(DBTaxCase.created_at.desc())
            .first()
        )
        case_id = latest_case.id if latest_case else None

    bounded_hours = min(max(1, int((payload.expires_hours if payload else None) or 168)), 720)
    raw_token = secrets.token_urlsafe(24)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=bounded_hours)

    # Revoke prior active upload links for this client to keep one clean active link
    db.query(DBClientInvitation).filter(
        DBClientInvitation.firm_id == actor.firm_id,
        DBClientInvitation.client_id == client.id,
        DBClientInvitation.status == "UPLOAD_LINK",
    ).update({"status": "REVOKED"}, synchronize_session=False)

    upload_link = DBClientInvitation(
        id=f"upl-{uuid.uuid4().hex[:10]}",
        firm_id=actor.firm_id,
        client_id=client.id,
        case_id=case_id,
        invited_email=(client.email or "client@local.vault").strip().lower(),
        client_name=client.name,
        token_hash=token_hash,
        status="UPLOAD_LINK",
        expires_at=expires_at,
        created_by=actor.actor_name,
    )
    db.add(upload_link)
    db.commit()

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        case_id=case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="CLIENT_UPLOAD_LINK_CREATED",
        client_name=client.name,
        pan=client.pan,
        details=f"Created isolated document upload link for {client.name} (Expires: {expires_at.isoformat()}).",
        category="Client Onboarding",
    )

    return {
        "link_id": upload_link.id,
        "client_id": client.id,
        "client_name": client.name,
        "case_id": case_id,
        "upload_token": raw_token,
        "upload_path": f"/client-upload/{raw_token}",
        "expires_at": expires_at.isoformat(),
    }


@router.get("/operations/queue")
def get_firm_operations_queue(
    demo_mode: Optional[bool] = Query(None, description="When set, filters queue to synthetic demo cases (true) or real clients (false)"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Returns an operational work queue across active firm tax cases (pending consent, missing docs,
    open/answered clarifications, awaiting Partner review, awaiting e-verification).
    - CA_PARTNER: sees all firm tax cases.
    - CA_STAFF: strictly scoped to DB-assigned client/case IDs.
    - CLIENT: rejected with 403.
    """
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Firm operational work queue is restricted to Chartered Accountant partners and staff.",
        )

    case_query = db.query(DBTaxCase).filter(DBTaxCase.firm_id == actor.firm_id)
    if demo_mode is True:
        case_query = case_query.filter(
            DBTaxCase.is_synthetic_demo == True,
            DBTaxCase.synthetic_case_key.isnot(None),
        )
    elif demo_mode is False:
        case_query = case_query.filter(
            (DBTaxCase.is_synthetic_demo == False)
            | (DBTaxCase.is_synthetic_demo.is_(None))
            | (DBTaxCase.synthetic_case_key.is_(None))
        )
    if actor.role == "CA_STAFF":
        if not actor.allowed_case_ids and not actor.assigned_client_ids:
            return {"firm_id": actor.firm_id, "summary": {"total_cases": 0}, "items": []}
        if actor.allowed_case_ids:
            case_query = case_query.filter(DBTaxCase.id.in_(actor.allowed_case_ids))
        elif actor.assigned_client_ids:
            case_query = case_query.filter(DBTaxCase.client_id.in_(actor.assigned_client_ids))

    cases = case_query.order_by(DBTaxCase.updated_at.desc()).all()
    if not cases:
        recent_logs = [
            {
                "id": al.id,
                "timestamp": str(al.timestamp or ""),
                "actor": al.actor,
                "action": al.action,
                "client_name": al.client_name,
                "pan": al.pan,
                "details": al.details,
                "category": al.category,
            }
            for al in TaxpayerRepository(db).get_all_audit_logs(limit=8, firm_id=actor.firm_id)
        ]
        cust_q = db.query(DBClientProfile).filter(DBClientProfile.firm_id == actor.firm_id)
        if demo_mode is True:
            cust_q = cust_q.filter(
                DBClientProfile.is_synthetic_demo == True,
                DBClientProfile.synthetic_case_key.isnot(None),
            )
        elif demo_mode is False:
            cust_q = cust_q.filter(
                (DBClientProfile.is_synthetic_demo == False)
                | (DBClientProfile.is_synthetic_demo.is_(None))
                | (DBClientProfile.synthetic_case_key.is_(None))
            )
        if actor.role == "CA_STAFF" and actor.assigned_client_ids:
            cust_q = cust_q.filter(DBClientProfile.id.in_(actor.assigned_client_ids))
        return {
            "firm_id": actor.firm_id,
            "summary": {
                "total_customers": cust_q.count(),
                "total_cases": 0,
                "active_tax_cases": 0,
                "docs_awaiting_extraction": 0,
                "cases_with_missing_docs": 0,
                "cases_with_no_docs": 0,
                "cases_with_partial_docs": 0,
                "cases_requiring_doc_review_or_replacement": 0,
                "cases_with_all_required_docs": 0,
                "cases_with_recon_discrepancies": 0,
                "cases_with_prepared_workpapers": 0,
                "awaiting_consent": 0,
                "awaiting_documents": 0,
                "open_clarifications": 0,
                "answered_clarifications": 0,
                "awaiting_partner_review": 0,
                "awaiting_verification": 0,
                "verified_filed": 0,
            },
            "recent_activity": recent_logs,
            "items": [],
        }

    client_q = db.query(DBClientProfile).filter(DBClientProfile.firm_id == actor.firm_id)
    if demo_mode is True:
        client_q = client_q.filter(
            DBClientProfile.is_synthetic_demo == True,
            DBClientProfile.synthetic_case_key.isnot(None),
        )
    elif demo_mode is False:
        client_q = client_q.filter(
            (DBClientProfile.is_synthetic_demo == False)
            | (DBClientProfile.is_synthetic_demo.is_(None))
            | (DBClientProfile.synthetic_case_key.is_(None))
        )
    client_map = {
        c.id: c
        for c in client_q.all()
    }
    canon_map = {
        cn.case_id: cn
        for cn in db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.firm_id == actor.firm_id).all()
    }
    docs = (
        db.query(DBUploadedDocument)
        .filter(DBUploadedDocument.firm_id == actor.firm_id, DBUploadedDocument.archived_at.is_(None))
        .all()
    )
    consents = (
        db.query(DBDPDPConsent)
        .filter(DBDPDPConsent.firm_id == actor.firm_id, DBDPDPConsent.status == "ACTIVE")
        .all()
    )
    clarifs = (
        db.query(DBClientClarification)
        .filter(DBClientClarification.firm_id == actor.firm_id)
        .all()
    )
    invites = (
        db.query(DBClientInvitation)
        .filter(DBClientInvitation.firm_id == actor.firm_id)
        .all()
    )
    recon_items_all = (
        db.query(DBReconciliationItem)
        .filter(DBReconciliationItem.firm_id == actor.firm_id)
        .all()
    )
    assignments_all = (
        db.query(DBCaseAssignment)
        .filter(DBCaseAssignment.firm_id == actor.firm_id)
        .all()
    )
    users_by_id = {
        u.id: u.full_name
        for u in db.query(DBUser).filter(DBUser.firm_id == actor.firm_id).all()
    }

    items = []
    docs_awaiting_ext_total = 0
    cases_with_recon_disc = 0
    cases_with_workpapers = 0
    total_customers_count = len(
        [c for c in client_map.values() if actor.role != "CA_STAFF" or not actor.assigned_client_ids or c.id in actor.assigned_client_ids]
    )
    summary = {
        "total_customers": total_customers_count,
        "total_cases": len(cases),
        "active_tax_cases": len(cases),
        "docs_awaiting_extraction": 0,
        "cases_with_missing_docs": 0,
        "cases_with_no_docs": 0,
        "cases_with_partial_docs": 0,
        "cases_requiring_doc_review_or_replacement": 0,
        "cases_with_all_required_docs": 0,
        "cases_with_recon_discrepancies": 0,
        "cases_with_prepared_workpapers": 0,
        "awaiting_consent": 0,
        "awaiting_documents": 0,
        "open_clarifications": 0,
        "answered_clarifications": 0,
        "awaiting_partner_review": 0,
        "awaiting_verification": 0,
        "verified_filed": 0,
    }

    for tc in cases:
        cli = client_map.get(tc.client_id)
        canon = canon_map.get(tc.id)
        case_docs = [
            d for d in docs
            if d.client_id == tc.client_id and (d.case_id == tc.id or d.case_id is None)
        ]
        pending_doc_review = sum(1 for d in case_docs if d.ca_review_status == "PENDING_REVIEW")
        verified_docs = sum(1 for d in case_docs if d.ca_review_status == "VERIFIED")
        pending_doc_ext = sum(
            1
            for d in case_docs
            if (d.processing_status or d.status or "").upper() in ("UPLOADED", "PENDING", "PROCESSING", "OCR_REVIEW", "FAILED", "UNSUPPORTED_FORMAT")
        )
        docs_awaiting_ext_total += pending_doc_ext

        case_recons = [
            ri for ri in recon_items_all
            if (ri.case_id == tc.id or (ri.case_id is None and ri.client_id == tc.client_id))
        ]
        unresolved_recons = sum(
            1 for ri in case_recons if not bool(ri.is_accepted) or (ri.match_status or "").upper() != "MATCHED"
        )
        if unresolved_recons > 0:
            cases_with_recon_disc += 1

        has_wp = bool(canon) and (
            len(case_docs) > 0
            or tc.workflow_status in ("WORKPAPER_GENERATED", "CA_REVIEW", "READY_TO_FILE", "FILED")
        )
        if has_wp:
            cases_with_workpapers += 1

        discovery_dict = {}
        if cli and cli.discovery_json:
            try:
                discovery_dict = json.loads(cli.discovery_json) or {}
            except Exception:
                discovery_dict = {}
        doc_comp = compute_case_document_completeness(cli, case_docs, discovery_dict)
        comp_state = doc_comp["document_completeness_status"]
        if comp_state == "NONE_RECEIVED":
            summary["cases_with_no_docs"] += 1
        elif comp_state == "REPLACEMENT_OR_REVIEW_REQUIRED":
            summary["cases_requiring_doc_review_or_replacement"] += 1
        elif comp_state == "PARTIALLY_RECEIVED":
            summary["cases_with_partial_docs"] += 1
        else:
            summary["cases_with_all_required_docs"] += 1

        case_assigns = [a for a in assignments_all if a.case_id == tc.id]
        assigned_staff_name = (
            users_by_id.get(case_assigns[0].user_id)
            if case_assigns and case_assigns[0].user_id in users_by_id
            else None
        )
        has_consent = any(
            cs.pan == tc.client_pan and (cs.case_id == tc.id or cs.case_id is None)
            for cs in consents
        )
        case_clarifs = [cl for cl in clarifs if cl.case_id == tc.id]
        open_cl = sum(1 for cl in case_clarifs if cl.status == "OPEN")
        ans_cl = sum(1 for cl in case_clarifs if cl.status == "CLIENT_ANSWERED")
        invite_accepted = any(inv.client_id == tc.client_id and inv.status == "ACCEPTED" for inv in invites)

        filing_status = (canon.filing_status if canon and canon.filing_status else "DRAFT")
        selected_form = (canon.selected_itr_form if canon and canon.selected_itr_form else tc.selected_itr_form) or "ITR-1 (Sahaj)"

        if not has_consent:
            summary["awaiting_consent"] += 1
        if doc_comp["has_missing_docs"]:
            summary["awaiting_documents"] += 1
        summary["open_clarifications"] += open_cl
        summary["answered_clarifications"] += ans_cl
        if filing_status == "READY_FOR_CA_REVIEW":
            summary["awaiting_partner_review"] += 1
        elif filing_status in (
            "EXTERNALLY_SUBMITTED",
            "AWAITING_VERIFICATION",
            "VERIFICATION_OVERDUE",
            "CONDONATION_PENDING",
        ):
            summary["awaiting_verification"] += 1
        elif filing_status in ("VERIFIED_ON_TIME", "VERIFIED_LATE"):
            summary["verified_filed"] += 1

        if not has_consent:
            next_action = "Invite client or record DPDP Act digital consent"
            priority_bucket = "ONBOARDING"
        elif comp_state == "NONE_RECEIVED":
            next_action = f"Collect {doc_comp['required_docs_total']} required taxpayer document(s) via Client Portal"
            priority_bucket = "COLLECTION"
        elif comp_state == "REPLACEMENT_OR_REVIEW_REQUIRED":
            next_action = f"Review or replace {doc_comp['docs_requiring_replacement_count']} flagged document(s)"
            priority_bucket = "DOC_REVIEW"
        elif comp_state == "PARTIALLY_RECEIVED":
            next_action = (
                f"Partially collected ({doc_comp['required_docs_received']}/{doc_comp['required_docs_total']} required); "
                f"awaiting {doc_comp['missing_required_docs_count']} missing document(s)"
            )
            priority_bucket = "COLLECTION"
        elif ans_cl > 0:
            next_action = f"Accept {ans_cl} client clarification response(s) in ITR Workbench"
            priority_bucket = "CLARIFICATION_READY"
        elif open_cl > 0:
            next_action = f"Waiting on taxpayer reply for {open_cl} clarification request(s)"
            priority_bucket = "CLIENT_PENDING"
        elif filing_status == "READY_FOR_CA_REVIEW":
            next_action = "Partner sign-off review required in ITR Workbench"
            priority_bucket = "PARTNER_REVIEW"
        elif filing_status == "CA_APPROVED":
            next_action = "Mark Ready for Filing & export official CBDT JSON"
            priority_bucket = "FILING_READY"
        elif filing_status == "EXPORTED_FOR_OFFLINE_UTILITY":
            next_action = "Upload JSON on incometax.gov.in & record 15-digit Ack No"
            priority_bucket = "PORTAL_UPLOAD"
        elif filing_status in ("EXTERNALLY_SUBMITTED", "AWAITING_VERIFICATION"):
            next_action = "Track Aadhaar OTP / ITR-V e-verification within 30 days"
            priority_bucket = "VERIFICATION"
        elif filing_status in ("VERIFICATION_OVERDUE", "CONDONATION_PENDING"):
            next_action = "Resolve late verification outcome or track Section 119(2)(b) condonation"
            priority_bucket = "VERIFICATION"
        elif filing_status in ("VERIFIED_ON_TIME", "VERIFIED_LATE"):
            next_action = "Completed — preserve archived return under firm retention & legal-hold policy"
            priority_bucket = "COMPLETED"
        else:
            next_action = "Verify documents, run 3-way reconciliation & validate CBDT schema"
            priority_bucket = "PREPARATION"

        items.append(
            {
                "case_id": tc.id,
                "client_id": tc.client_id,
                "client_name": cli.name if cli else tc.client_pan,
                "client_pan": tc.client_pan,
                "occupation_profile": cli.occupation_profile if cli else "SALARIED",
                "assessment_year": tc.assessment_year,
                "selected_itr_form": selected_form,
                "workflow_status": tc.workflow_status,
                "filing_status": filing_status,
                "consent_active": has_consent,
                "portal_invite_accepted": invite_accepted,
                "documents_total": len(case_docs),
                "documents_pending_review": pending_doc_review,
                "documents_pending_extraction": pending_doc_ext,
                "documents_verified": verified_docs,
                "document_completeness_status": comp_state,
                "required_docs_total": doc_comp["required_docs_total"],
                "required_docs_received": doc_comp["required_docs_received"],
                "missing_required_docs_count": doc_comp["missing_required_docs_count"],
                "missing_required_categories": doc_comp["missing_required_categories"],
                "docs_requiring_replacement_count": doc_comp["docs_requiring_replacement_count"],
                "unresolved_recon_count": unresolved_recons,
                "total_recon_count": len(case_recons),
                "has_workpaper": has_wp,
                "assigned_staff_name": assigned_staff_name,
                "open_clarifications": open_cl,
                "answered_clarifications": ans_cl,
                "priority_bucket": priority_bucket,
                "next_action_label": next_action,
                "updated_at": tc.updated_at.isoformat() if tc.updated_at else "",
            }
        )

    summary["docs_awaiting_extraction"] = docs_awaiting_ext_total
    summary["cases_with_missing_docs"] = summary["awaiting_documents"]
    summary["cases_with_recon_discrepancies"] = cases_with_recon_disc
    summary["cases_with_prepared_workpapers"] = cases_with_workpapers

    recent_logs = [
        {
            "id": al.id,
            "timestamp": str(al.timestamp or ""),
            "actor": al.actor,
            "action": al.action,
            "client_name": al.client_name,
            "pan": al.pan,
            "details": al.details,
            "category": al.category,
        }
        for al in TaxpayerRepository(db).get_all_audit_logs(limit=8, firm_id=actor.firm_id)
    ]

    return {
        "firm_id": actor.firm_id,
        "summary": summary,
        "recent_activity": recent_logs,
        "items": items,
    }
