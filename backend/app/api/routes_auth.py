"""
Authentication & Session Routes for CA Bharat AI
Supports:
- Real DB-backed multi-firm registration (`POST /api/auth/register-firm`)
- Real DB-backed credentials sign-in (`POST /api/auth/login`)
- Client Portal invitation acceptance (`POST /api/auth/invitations/accept`)
- Session metadata (`GET /api/auth/me`) & token revocation (`POST /api/auth/logout`)
- Legacy non-production prototype session directory (`POST /api/auth/session`)
"""

import time
import uuid
import hashlib
import threading
from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..db.models import DBFirm, DBUser, DBRevokedToken, DBClientInvitation, DBClientProfile, DBTaxCase, DBAuditLog
from ..db.repository import TaxpayerRepository
from .auth_context import (
    ActorContext,
    DEFAULT_FIRM_ID,
    hash_password,
    verify_password,
    create_signed_session_token,
    authenticate_prototype_user,
    is_prototype_auth_enabled,
    require_authenticated_actor,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication & Sessions"])

_RATE_LOCK = threading.Lock()
_FAILED_ATTEMPTS: Dict[str, List[float]] = defaultdict(list)
_ENDPOINT_BUCKETS: Dict[str, List[float]] = defaultdict(list)
_MAX_FAILED_ATTEMPTS = 5
_LOCKOUT_WINDOW_SECONDS = 300.0
_MAX_REGISTRATIONS_PER_IP_WINDOW = 12
_MAX_INVITE_ATTEMPTS_PER_IP_WINDOW = 20
_MAX_LOGIN_ATTEMPTS_PER_IP_WINDOW = 30


def _client_ip(request: Optional[Request]) -> str:
    if not request:
        return "127.0.0.1"
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        first = fwd.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client and request.client.host else "127.0.0.1"


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _check_bucket_limit(bucket_key: str, max_hits: int, window_sec: float = _LOCKOUT_WINDOW_SECONDS, record_hit: bool = True) -> None:
    now = time.time()
    cutoff = now - window_sec
    with _RATE_LOCK:
        active = [t for t in _ENDPOINT_BUCKETS[bucket_key] if t > cutoff]
        if len(active) >= max_hits:
            _ENDPOINT_BUCKETS[bucket_key] = active
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded. Too many authentication requests from this client; try again shortly.",
            )
        if record_hit:
            active.append(now)
        _ENDPOINT_BUCKETS[bucket_key] = active


def _check_rate_limit(key: str) -> None:
    now = time.time()
    cutoff = now - _LOCKOUT_WINDOW_SECONDS
    with _RATE_LOCK:
        _FAILED_ATTEMPTS[key] = [t for t in _FAILED_ATTEMPTS[key] if t > cutoff]
        if len(_FAILED_ATTEMPTS[key]) >= _MAX_FAILED_ATTEMPTS:
            raise HTTPException(
                status_code=429,
                detail="Too many failed authentication attempts. Access locked for 5 minutes.",
            )


def _record_failed_attempt(key: str) -> None:
    with _RATE_LOCK:
        _FAILED_ATTEMPTS[key].append(time.time())


def _record_successful_attempt(key: str) -> None:
    with _RATE_LOCK:
        _FAILED_ATTEMPTS.pop(key, None)


class CreateSessionRequest(BaseModel):
    username: str
    credential: str
    role: Optional[str] = None


class LoginRequest(BaseModel):
    email: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    credential: Optional[str] = None


class RegisterFirmRequest(BaseModel):
    firm_name: str = Field(..., min_length=2, max_length=160)
    icai_frn: Optional[str] = Field(None, max_length=32)
    partner_name: str = Field(..., min_length=2, max_length=128)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    icai_membership_no: Optional[str] = Field(None, max_length=64)
    phone: Optional[str] = Field(None, max_length=24)


class AcceptInvitationRequest(BaseModel):
    token: str = Field(..., min_length=8)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: Optional[str] = None


class SessionTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    actor_id: str
    actor_name: str
    role: str
    firm_id: str = DEFAULT_FIRM_ID
    firm_name: Optional[str] = None
    linked_client_id: Optional[str] = None
    assigned_client_ids: List[str] = []
    allowed_case_ids: List[str] = []
    is_prototype_auth: bool = False


def _issue_response_for_db_user(db: Session, user: DBUser, is_proto: bool = False) -> SessionTokenResponse:
    from ..db.models import DBCaseAssignment

    firm = db.query(DBFirm).filter(DBFirm.id == user.firm_id).first()
    assigned_clients: List[str] = []
    allowed_cases: List[str] = []

    if user.role == "CLIENT" and user.linked_client_id:
        assigned_clients = [user.linked_client_id]
        cases = db.query(DBTaxCase).filter(
            DBTaxCase.client_id == user.linked_client_id,
            DBTaxCase.firm_id == user.firm_id,
        ).all()
        allowed_cases = [c.id for c in cases]
    elif user.role == "CA_STAFF":
        assignments = db.query(DBCaseAssignment).filter(
            DBCaseAssignment.user_id == user.id,
            DBCaseAssignment.firm_id == user.firm_id,
        ).all()
        assigned_clients = sorted({a.client_id for a in assignments})
        allowed_cases = sorted({a.case_id for a in assignments})

    token = create_signed_session_token(
        actor_id=user.id,
        actor_name=user.full_name,
        role=user.role,
        firm_id=user.firm_id,
        linked_client_id=user.linked_client_id,
        assigned_client_ids=assigned_clients,
        allowed_case_ids=allowed_cases,
    )

    return SessionTokenResponse(
        access_token=token,
        actor_id=user.id,
        actor_name=user.full_name,
        role=user.role,
        firm_id=user.firm_id,
        firm_name=firm.name if firm else None,
        linked_client_id=user.linked_client_id,
        assigned_client_ids=assigned_clients,
        allowed_case_ids=allowed_cases,
        is_prototype_auth=is_proto,
    )


@router.post("/session", response_model=SessionTokenResponse)
def issue_session_token(payload: CreateSessionRequest, request: Request, db: Session = Depends(get_db)):
    """
    Authenticates caller against non-production / demo directory and issues a signed token.
    Strictly disabled (403) when ENVIRONMENT=production unless ENABLE_LEADERSHIP_DEMO_AUTH=true.
    Production callers must use /api/auth/login or /api/auth/register-firm.
    """
    client_ip = _client_ip(request)
    rate_key = (payload.username or "").strip().lower()
    _check_bucket_limit(f"session_ip:{client_ip}", _MAX_LOGIN_ATTEMPTS_PER_IP_WINDOW)
    _check_rate_limit(rate_key)

    if not is_prototype_auth_enabled():
        raise HTTPException(
            status_code=403,
            detail="Session issuance is disabled in production environments without leadership demo authorization.",
        )

    # First try DB user if already migrated/seeded, then fall back to prototype directory
    db_user = db.query(DBUser).filter(DBUser.email == rate_key).first()
    if db_user and verify_password(payload.credential, db_user.password_hash):
        if not db_user.is_active:
            raise HTTPException(status_code=403, detail="Account is deactivated. Contact CA Partner.")
        if payload.role and payload.role.strip().upper() != db_user.role.upper():
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Privilege escalation denied: authenticated identity is mapped to role '{db_user.role}', "
                    f"cannot request '{payload.role}'."
                ),
            )
        _record_successful_attempt(rate_key)
        return _issue_response_for_db_user(db, db_user, is_proto=True)

    try:
        user_entry = authenticate_prototype_user(payload.username, payload.credential)
    except HTTPException:
        _record_failed_attempt(rate_key)
        raise

    _record_successful_attempt(rate_key)
    assigned_role = user_entry["role"]

    if payload.role and payload.role.strip().upper() != assigned_role:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Privilege escalation denied: authenticated identity is mapped to role '{assigned_role}', "
                f"cannot request '{payload.role}'."
            ),
        )

    firm_id = user_entry.get("firm_id") or DEFAULT_FIRM_ID
    firm = db.query(DBFirm).filter(DBFirm.id == firm_id).first()
    token = create_signed_session_token(
        actor_id=user_entry["actor_id"],
        actor_name=user_entry["actor_name"],
        role=assigned_role,
        firm_id=firm_id,
        linked_client_id=user_entry.get("linked_client_id"),
        assigned_client_ids=user_entry["assigned_client_ids"],
        allowed_case_ids=user_entry["allowed_case_ids"],
    )

    return SessionTokenResponse(
        access_token=token,
        actor_id=user_entry["actor_id"],
        actor_name=user_entry["actor_name"],
        role=assigned_role,
        firm_id=firm_id,
        firm_name=firm.name if firm else None,
        linked_client_id=user_entry.get("linked_client_id"),
        assigned_client_ids=user_entry["assigned_client_ids"],
        allowed_case_ids=user_entry["allowed_case_ids"],
        is_prototype_auth=True,
    )


@router.post("/login", response_model=SessionTokenResponse)
def login_user(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Real database credential login across CA_PARTNER, CA_STAFF, and CLIENT accounts."""
    client_ip = _client_ip(request)
    email_key = (payload.email or payload.username or "").strip().lower()
    raw_secret = payload.password if payload.password is not None else (payload.credential or "")
    if not email_key or not raw_secret:
        raise HTTPException(status_code=400, detail="Email and password are required.")

    _check_bucket_limit(f"login_ip:{client_ip}", _MAX_LOGIN_ATTEMPTS_PER_IP_WINDOW)
    _check_rate_limit(email_key)

    db_user = db.query(DBUser).filter(DBUser.email == email_key).first()
    if not db_user:
        # In local/demo environments, support prototype directory accounts in one round-trip
        if is_prototype_auth_enabled():
            try:
                user_entry = authenticate_prototype_user(email_key, raw_secret)
                _record_successful_attempt(email_key)
                firm_id = user_entry.get("firm_id") or DEFAULT_FIRM_ID
                firm = db.query(DBFirm).filter(DBFirm.id == firm_id).first()
                token = create_signed_session_token(
                    actor_id=user_entry["actor_id"],
                    actor_name=user_entry["actor_name"],
                    role=user_entry["role"],
                    firm_id=firm_id,
                    linked_client_id=user_entry.get("linked_client_id"),
                    assigned_client_ids=user_entry["assigned_client_ids"],
                    allowed_case_ids=user_entry["allowed_case_ids"],
                )
                return SessionTokenResponse(
                    access_token=token,
                    actor_id=user_entry["actor_id"],
                    actor_name=user_entry["actor_name"],
                    role=user_entry["role"],
                    firm_id=firm_id,
                    firm_name=firm.name if firm else None,
                    linked_client_id=user_entry.get("linked_client_id"),
                    assigned_client_ids=user_entry["assigned_client_ids"],
                    allowed_case_ids=user_entry["allowed_case_ids"],
                    is_prototype_auth=True,
                )
            except HTTPException:
                pass
        _record_failed_attempt(email_key)
        db.add(
            DBAuditLog(
                id=f"log-{int(datetime.now(timezone.utc).timestamp() * 1000)}-{uuid.uuid4().hex[:6]}",
                firm_id=DEFAULT_FIRM_ID,
                timestamp=datetime.now(timezone.utc),
                actor=email_key,
                action="AUTH_LOGIN_FAILED",
                details=f"Failed login attempt for {email_key}.",
                ip_address=client_ip,
                category="Security",
            )
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    if not verify_password(raw_secret, db_user.password_hash):
        _record_failed_attempt(email_key)
        db.add(
            DBAuditLog(
                id=f"log-{int(datetime.now(timezone.utc).timestamp() * 1000)}-{uuid.uuid4().hex[:6]}",
                firm_id=db_user.firm_id or DEFAULT_FIRM_ID,
                timestamp=datetime.now(timezone.utc),
                actor=email_key,
                action="AUTH_LOGIN_FAILED",
                details=f"Failed login attempt for {email_key}.",
                ip_address=client_ip,
                category="Security",
            )
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    if not db_user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive. Contact CA Partner.")

    _record_successful_attempt(email_key)
    db.add(
        DBAuditLog(
            id=f"log-{int(datetime.now(timezone.utc).timestamp() * 1000)}-{uuid.uuid4().hex[:6]}",
            firm_id=db_user.firm_id or DEFAULT_FIRM_ID,
            timestamp=datetime.now(timezone.utc),
            actor=f"{db_user.full_name} ({db_user.role})",
            action="AUTH_LOGIN_SUCCESS",
            details=f"Authenticated session issued for {email_key}.",
            ip_address=client_ip,
            category="Security",
        )
    )
    db.commit()
    return _issue_response_for_db_user(db, db_user, is_proto=False)


@router.post("/register-firm", response_model=SessionTokenResponse)
def register_ca_firm(payload: RegisterFirmRequest, request: Request, db: Session = Depends(get_db)):
    """Creates an isolated CA Firm tenant and its primary CA_PARTNER account."""
    client_ip = _client_ip(request)
    _check_bucket_limit(f"register_ip:{client_ip}", _MAX_REGISTRATIONS_PER_IP_WINDOW)

    clean_email = payload.email.strip().lower()
    if "@" not in clean_email:
        raise HTTPException(status_code=400, detail="Valid partner email address is required.")

    existing = db.query(DBUser).filter(DBUser.email == clean_email).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    try:
        pw_hash = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    firm_id = f"firm-{uuid.uuid4().hex[:10]}"
    partner_id = f"usr-partner-{uuid.uuid4().hex[:10]}"

    firm = DBFirm(
        id=firm_id,
        name=payload.firm_name.strip(),
        icai_frn=payload.icai_frn.strip().upper() if payload.icai_frn else None,
        is_active=True,
    )
    partner = DBUser(
        id=partner_id,
        firm_id=firm_id,
        email=clean_email,
        full_name=payload.partner_name.strip(),
        password_hash=pw_hash,
        role="CA_PARTNER",
        icai_membership_no=payload.icai_membership_no.strip() if payload.icai_membership_no else None,
        phone=payload.phone.strip() if payload.phone else None,
        is_active=True,
    )
    db.add(firm)
    db.add(partner)
    db.commit()
    db.refresh(partner)

    TaxpayerRepository(db).add_audit_log(
        firm_id=firm_id,
        actor=f"{partner.full_name} (CA_PARTNER)",
        action="FIRM_REGISTERED",
        details=f"Registered CA Firm '{firm.name}' (FRN: {firm.icai_frn or 'Pending'})",
        category="Firm Administration",
        ip_address=client_ip,
    )
    return _issue_response_for_db_user(db, partner, is_proto=False)


@router.get("/invitations/{token}")
def preview_client_invitation(token: str, request: Request, db: Session = Depends(get_db)):
    """Allows an invited taxpayer to preview firm/client details cleanly before setting password."""
    _check_bucket_limit(f"invite_ip:{_client_ip(request)}", _MAX_INVITE_ATTEMPTS_PER_IP_WINDOW)
    token_hash = hashlib.sha256(token.strip().encode("utf-8")).hexdigest()
    invite = db.query(DBClientInvitation).filter(DBClientInvitation.token_hash == token_hash).first()
    if not invite:
        raise HTTPException(status_code=404, detail="Invitation link is invalid.")
    if invite.status != "PENDING":
        raise HTTPException(status_code=400, detail=f"Invitation is no longer active (status: {invite.status}).")
    if _as_utc(invite.expires_at) < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Invitation link has expired. Ask your CA for a new link.")

    firm = db.query(DBFirm).filter(DBFirm.id == invite.firm_id).first()
    client = db.query(DBClientProfile).filter(DBClientProfile.id == invite.client_id).first()
    pan = client.pan if client else ""
    masked_pan = f"{pan[:2]}XXXX{pan[-4:]}" if len(pan) == 10 else pan
    return {
        "status": invite.status,
        "firm_name": firm.name if firm else "Chartered Accountant Firm",
        "client_name": invite.client_name,
        "invited_email": invite.invited_email,
        "masked_pan": masked_pan,
        "case_id": invite.case_id,
    }


@router.post("/invitations/accept", response_model=SessionTokenResponse)
def accept_client_invitation(payload: AcceptInvitationRequest, request: Request, db: Session = Depends(get_db)):
    """Accepts a CA-issued client portal invite atomically (single-use), creates/links CLIENT credentials, and signs in."""
    client_ip = _client_ip(request)
    _check_bucket_limit(f"invite_ip:{client_ip}", _MAX_INVITE_ATTEMPTS_PER_IP_WINDOW)

    token_hash = hashlib.sha256(payload.token.strip().encode("utf-8")).hexdigest()
    invite = db.query(DBClientInvitation).filter(DBClientInvitation.token_hash == token_hash).first()
    if not invite:
        raise HTTPException(status_code=404, detail="Invitation link is invalid.")
    if invite.status != "PENDING":
        raise HTTPException(status_code=400, detail=f"Invitation already {invite.status.lower()}.")
    if _as_utc(invite.expires_at) < datetime.now(timezone.utc):
        invite.status = "EXPIRED"
        db.commit()
        raise HTTPException(status_code=400, detail="Invitation link has expired.")

    try:
        pw_hash = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    clean_email = invite.invited_email.strip().lower()
    existing_user = db.query(DBUser).filter(DBUser.email == clean_email).first()
    if existing_user and existing_user.role != "CLIENT":
        raise HTTPException(status_code=409, detail="Email belongs to a CA firm staff/partner user.")
    if existing_user and existing_user.linked_client_id and existing_user.linked_client_id != invite.client_id:
        raise HTTPException(status_code=409, detail="Email is already linked to another client record.")

    # Atomic single-use claim preventing concurrent replay attacks
    now_utc = datetime.now(timezone.utc)
    claimed = (
        db.query(DBClientInvitation)
        .filter(DBClientInvitation.id == invite.id, DBClientInvitation.status == "PENDING")
        .update({"status": "ACCEPTED", "accepted_at": now_utc}, synchronize_session=False)
    )
    if claimed != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Invitation has already been redeemed.")

    if existing_user:
        existing_user.password_hash = pw_hash
        existing_user.linked_client_id = invite.client_id
        existing_user.firm_id = invite.firm_id
        existing_user.is_active = True
        if payload.full_name and payload.full_name.strip():
            existing_user.full_name = payload.full_name.strip()
        client_user = existing_user
    else:
        client_user = DBUser(
            id=f"usr-cli-{uuid.uuid4().hex[:10]}",
            firm_id=invite.firm_id,
            email=clean_email,
            full_name=(payload.full_name or invite.client_name).strip(),
            password_hash=pw_hash,
            role="CLIENT",
            linked_client_id=invite.client_id,
            is_active=True,
        )
        db.add(client_user)

    db.commit()
    db.refresh(client_user)

    TaxpayerRepository(db).add_audit_log(
        firm_id=invite.firm_id,
        case_id=invite.case_id,
        actor=f"{client_user.full_name} (CLIENT)",
        action="CLIENT_INVITATION_ACCEPTED",
        client_name=invite.client_name,
        details=f"Taxpayer activated Client Portal account for email {clean_email}.",
        category="Client Onboarding",
        ip_address=client_ip,
    )

    return _issue_response_for_db_user(db, client_user, is_proto=False)


@router.get("/me")
def get_authenticated_me(
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Returns authoritative authenticated user, firm, role, and case scope."""
    firm = db.query(DBFirm).filter(DBFirm.id == actor.firm_id).first()
    return {
        "actor_id": actor.actor_id,
        "actor_name": actor.actor_name,
        "role": actor.role,
        "firm_id": actor.firm_id,
        "firm_name": firm.name if firm else "CA Bharat Firm",
        "icai_frn": firm.icai_frn if firm else None,
        "linked_client_id": actor.linked_client_id,
        "assigned_client_ids": actor.assigned_client_ids,
        "allowed_case_ids": actor.allowed_case_ids,
    }


@router.post("/logout")
def logout_session(
    request: Request,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Revokes active bearer token jti on the backend so it cannot be reused."""
    if actor.jti:
        existing = db.query(DBRevokedToken).filter(DBRevokedToken.jti == actor.jti).first()
        if not existing:
            db.add(
                DBRevokedToken(
                    jti=actor.jti,
                    user_id=actor.actor_id,
                    expires_at=actor.exp or int(time.time()) + 86400,
                )
            )
            db.commit()
    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="USER_LOGOUT",
        details="Signed out and revoked session token on server.",
        category="Security",
        ip_address=_client_ip(request),
    )
    return {"status": "LOGGED_OUT", "jti_revoked": bool(actor.jti)}
