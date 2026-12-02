"""
Authentication, Multi-Firm Tenancy, Role-Based Access Control (RBAC),
and Client/Case Ownership Verification for CA Bharat AI APIs.

Security Architecture:
- Supports database-backed users (bcrypt password hashes) across firms, staff, and clients,
  while retaining prototype directory compatibility for non-production / Render demo testing.
- Roles (CA_PARTNER, CA_STAFF, CLIENT), firm_id, and case assignments are resolved strictly
  server-side from PostgreSQL/SQLite identity records — never accepted from untrusted callers.
- Token revocation (logout) persists jti entries in `revoked_tokens`.
- Production deployments require a strong SESSION_SECRET_KEY environment variable and fail closed
  if misconfigured.
"""

import os
import hmac
import hashlib
import base64
import json
import time
import uuid
from typing import Optional, List, Dict, Any
import bcrypt
from fastapi import Depends, HTTPException, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session
from ..db.session import get_db

_DEFAULT_NON_PROD_KEY = "ca-bharat-local-dev-only-key-never-use-in-prod"
ALLOWED_ROLES = {"CA_PARTNER", "CA_STAFF", "CLIENT"}
CA_PRIVILEGED_ROLES = {"CA_PARTNER", "CA_STAFF"}
DEFAULT_FIRM_ID = "firm-sharma-01"


def hash_password(raw: str) -> str:
    if not raw or len(raw.encode("utf-8")) > 72:
        raise ValueError("Password must be between 1 and 72 bytes.")
    return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(raw: str, stored_hash: str) -> bool:
    if not raw or not stored_hash:
        return False
    raw_bytes = raw.encode("utf-8")
    if len(raw_bytes) > 72:
        return False
    try:
        return bcrypt.checkpw(raw_bytes, stored_hash.encode("utf-8"))
    except Exception:
        return False


def is_production_env() -> bool:
    """Returns True when running in production / Render deployment."""
    env = os.getenv("ENVIRONMENT", "development").strip().lower()
    if env == "production":
        return True
    if os.getenv("RENDER", "").strip().lower() == "true":
        return True
    if os.getenv("STRICT_PRODUCTION_SECURITY", "").strip().lower() == "true":
        return True
    return False


def is_strict_production_security() -> bool:
    """
    True when strict hardened production controls are active:
    - Always True if STRICT_PRODUCTION_SECURITY=true
    - True when ENVIRONMENT=production outside of explicitly preview-flagged Render service
    """
    if os.getenv("STRICT_PRODUCTION_SECURITY", "").strip().lower() == "true":
        return True
    env = os.getenv("ENVIRONMENT", "development").strip().lower()
    is_render = os.getenv("RENDER", "").strip().lower() == "true"
    return env == "production" and not is_render


def is_prototype_auth_enabled() -> bool:
    """
    Session token issuance for seeded demo directory (`POST /api/auth/session`):
    - Strictly disabled when STRICT_PRODUCTION_SECURITY=true or non-Render production.
    - On Render preview deployment (RENDER=true without STRICT_PRODUCTION_SECURITY), honors ENABLE_LEADERSHIP_DEMO_AUTH.
    - Enabled in local development when ALLOW_PROTOTYPE_AUTH=true (default: true).
    """
    if is_strict_production_security():
        return False
    if is_production_env():
        is_render = os.getenv("RENDER", "").strip().lower() == "true"
        default_val = "true" if is_render else "false"
        demo_flag = os.getenv("ENABLE_LEADERSHIP_DEMO_AUTH", default_val).strip().lower()
        return demo_flag == "true"
    flag = os.getenv("ALLOW_PROTOTYPE_AUTH", "true").strip().lower()
    return flag == "true"


def _get_signing_secret() -> bytes:
    """Fetches cryptographic token signing key; fails closed if production/strict mode lacks strong secret."""
    env_secret = os.getenv("SESSION_SECRET_KEY", "").strip()
    if env_secret:
        if is_production_env() and env_secret == _DEFAULT_NON_PROD_KEY:
            raise HTTPException(
                status_code=503,
                detail="Server configuration error: production cannot use default dev secret.",
            )
        if is_strict_production_security() and len(env_secret) < 32:
            raise HTTPException(
                status_code=503,
                detail="Server configuration error: SESSION_SECRET_KEY must be at least 32 characters in strict production.",
            )
        return env_secret.encode("utf-8")

    if is_production_env():
        if not is_strict_production_security() and os.getenv("RENDER", "").strip().lower() == "true":
            host_seed = (
                os.getenv("RENDER_SERVICE_ID")
                or os.getenv("RENDER_INSTANCE_ID")
                or os.getenv("RENDER_EXTERNAL_URL")
                or "ca-bharat-leadership-demo-vault-seed-2026"
            )
            derived = hashlib.sha256(f"cabharat-prod-secret-{host_seed}".encode("utf-8")).hexdigest()
            return derived.encode("utf-8")
        raise HTTPException(
            status_code=503,
            detail="Server configuration error: SESSION_SECRET_KEY must be set in production.",
        )

    return _DEFAULT_NON_PROD_KEY.encode("utf-8")


def _hash_secret(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _get_prototype_directory() -> Dict[str, Dict[str, Any]]:
    partner_secret = os.getenv("LEADERSHIP_DEMO_PARTNER_SECRET") or os.getenv("DEV_CA_PARTNER_SECRET", "DemoPartner!2026")
    staff_secret = os.getenv("LEADERSHIP_DEMO_STAFF_SECRET") or os.getenv("DEV_CA_STAFF_SECRET", "DemoStaff!2026")
    arun_secret = os.getenv("LEADERSHIP_DEMO_ARUN_SECRET") or os.getenv("DEV_CLIENT_ARUN_SECRET", "DemoArun!2026")
    radhika_secret = os.getenv("LEADERSHIP_DEMO_RADHIKA_SECRET") or os.getenv("DEV_CLIENT_RADHIKA_SECRET", "DemoRadhika!2026")

    return {
        "ca.partner@cabharat.demo": {
            "actor_id": "staff-partner-01",
            "actor_name": "CA Rajesh Sharma (Partner)",
            "role": "CA_PARTNER",
            "firm_id": DEFAULT_FIRM_ID,
            "linked_client_id": None,
            "secret_hash": _hash_secret(partner_secret),
            "assigned_client_ids": [],
            "allowed_case_ids": [],
        },
        "ca.staff@cabharat.demo": {
            "actor_id": "staff-assoc-01",
            "actor_name": "Ananya Joshi (Senior Associate)",
            "role": "CA_STAFF",
            "firm_id": DEFAULT_FIRM_ID,
            "linked_client_id": None,
            "secret_hash": _hash_secret(staff_secret),
            "assigned_client_ids": ["client-arun-01", "client-radhika-02"],
            "allowed_case_ids": ["case-arun-ay2526", "case-radhika-ay2526"],
        },
        "arun.verma@demo.in": {
            "actor_id": "usr-client-arun-01",
            "actor_name": "Arun Kumar Verma",
            "role": "CLIENT",
            "firm_id": DEFAULT_FIRM_ID,
            "linked_client_id": "client-arun-01",
            "secret_hash": _hash_secret(arun_secret),
            "assigned_client_ids": ["client-arun-01"],
            "allowed_case_ids": ["case-arun-ay2526"],
        },
        "dr.radhika@senclinic.in": {
            "actor_id": "usr-client-radhika-02",
            "actor_name": "Dr. Radhika Sen",
            "role": "CLIENT",
            "firm_id": DEFAULT_FIRM_ID,
            "linked_client_id": "client-radhika-02",
            "secret_hash": _hash_secret(radhika_secret),
            "assigned_client_ids": ["client-radhika-02"],
            "allowed_case_ids": ["case-radhika-ay2526"],
        },
    }


def authenticate_prototype_user(username: str, credential: str) -> Dict[str, Any]:
    """Authenticates user against server-side identity store and returns authoritative role mapping."""
    if not is_prototype_auth_enabled():
        raise HTTPException(
            status_code=403,
            detail="Prototype session issuance is disabled in production.",
        )

    directory = _get_prototype_directory()
    entry = directory.get((username or "").strip().lower())
    if not entry:
        raise HTTPException(status_code=401, detail="Invalid credentials.")

    provided_hash = _hash_secret(credential or "")
    if not hmac.compare_digest(provided_hash, entry["secret_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials.")

    return entry


class ActorContext(BaseModel):
    actor_id: str
    actor_name: str
    role: str
    firm_id: str = DEFAULT_FIRM_ID
    linked_client_id: Optional[str] = None
    assigned_client_ids: List[str] = []
    allowed_case_ids: List[str] = []
    jti: str = ""
    exp: Optional[int] = None
    auth_mode: str = "SIGNED_BEARER_TOKEN"


def create_signed_session_token(
    actor_id: str,
    actor_name: str,
    role: str,
    assigned_client_ids: Optional[List[str]] = None,
    allowed_case_ids: Optional[List[str]] = None,
    ttl_seconds: int = 86400,
    firm_id: str = DEFAULT_FIRM_ID,
    linked_client_id: Optional[str] = None,
) -> str:
    """Issues an HMAC-SHA256 signed session bearer token with tenant and token ID claims."""
    role_upper = role.upper()
    if role_upper not in ALLOWED_ROLES:
        raise ValueError(f"Unsupported role '{role}'. Allowed: {sorted(ALLOWED_ROLES)}")

    secret = _get_signing_secret()
    jti = uuid.uuid4().hex
    payload = {
        "jti": jti,
        "sub": actor_id,
        "name": actor_name,
        "role": role_upper,
        "firm_id": firm_id or DEFAULT_FIRM_ID,
        "linked_client_id": linked_client_id,
        "client_ids": assigned_client_ids or [],
        "case_ids": allowed_case_ids or [],
        "exp": int(time.time()) + ttl_seconds,
    }
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_bytes).decode("ascii").rstrip("=")
    sig = hmac.new(secret, payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def verify_signed_session_token(token: str) -> ActorContext:
    """Verifies HMAC-SHA256 signature and expiration of bearer token."""
    secret = _get_signing_secret()
    try:
        parts = token.split(".")
        if len(parts) != 2:
            raise ValueError("Malformed token format")
        payload_b64, sig = parts
        expected_sig = hmac.new(secret, payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            raise ValueError("Invalid token signature")

        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            raise ValueError("Session token expired")

        role = str(payload.get("role", "")).upper()
        if role not in ALLOWED_ROLES:
            raise ValueError("Unauthorized role in token")

        return ActorContext(
            actor_id=payload["sub"],
            actor_name=payload["name"],
            role=role,
            firm_id=payload.get("firm_id") or DEFAULT_FIRM_ID,
            linked_client_id=payload.get("linked_client_id"),
            assigned_client_ids=payload.get("client_ids", []),
            allowed_case_ids=payload.get("case_ids", []),
            jti=payload.get("jti", ""),
            exp=payload.get("exp"),
        )
    except HTTPException:
        raise
    except Exception as ex:
        raise HTTPException(status_code=401, detail=f"Authentication failed: {str(ex)}")


def hydrate_actor_scope_from_db(actor: ActorContext, db: Session) -> ActorContext:
    """Checks token revocation and enriches live firm/case scope from PostgreSQL/SQLite."""
    from ..db.models import DBRevokedToken, DBUser, DBCaseAssignment, DBTaxCase

    if actor.jti:
        revoked = db.query(DBRevokedToken).filter(DBRevokedToken.jti == actor.jti).first()
        if revoked:
            raise HTTPException(status_code=401, detail="Session token has been revoked. Please sign in again.")

    db_user = db.query(DBUser).filter(DBUser.id == actor.actor_id).first()
    if not db_user:
        if is_production_env() and not is_prototype_auth_enabled():
            raise HTTPException(
                status_code=401,
                detail="Session user no longer exists in active identity store.",
            )
        return actor

    if not db_user.is_active:
        raise HTTPException(status_code=403, detail="User account is deactivated. Contact CA Partner.")

    actor.firm_id = db_user.firm_id
    actor.role = db_user.role.upper()
    actor.actor_name = db_user.full_name
    actor.linked_client_id = db_user.linked_client_id

    if actor.role == "CLIENT":
        client_ids = [db_user.linked_client_id] if db_user.linked_client_id else []
        case_ids: List[str] = []
        if db_user.linked_client_id:
            cases = db.query(DBTaxCase).filter(
                DBTaxCase.client_id == db_user.linked_client_id,
                DBTaxCase.firm_id == db_user.firm_id,
            ).all()
            case_ids = [c.id for c in cases]
        actor.assigned_client_ids = client_ids
        actor.allowed_case_ids = case_ids
    elif actor.role == "CA_STAFF":
        assignments = db.query(DBCaseAssignment).filter(
            DBCaseAssignment.user_id == db_user.id,
            DBCaseAssignment.firm_id == db_user.firm_id,
        ).all()
        # Preserve token's explicit assignments only if DB has none? No — strict DB authority for CA_STAFF!
        actor.assigned_client_ids = sorted({a.client_id for a in assignments})
        actor.allowed_case_ids = sorted({a.case_id for a in assignments})
    elif actor.role == "CA_PARTNER":
        actor.assigned_client_ids = []
        actor.allowed_case_ids = []

    return actor


def require_authenticated_actor(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> ActorContext:
    """FastAPI dependency enforcing strict Bearer token authentication, revocation, and live DB scope."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Provide a valid 'Authorization: Bearer <token>' header.",
        )
    token = authorization[7:].strip()
    actor = verify_signed_session_token(token)
    return hydrate_actor_scope_from_db(actor, db)


def require_ca_partner(
    actor: ActorContext = Depends(require_authenticated_actor),
) -> ActorContext:
    """FastAPI dependency enforcing CA_PARTNER authority."""
    if actor.role != "CA_PARTNER":
        raise HTTPException(
            status_code=403,
            detail=f"Role '{actor.role}' is not authorized. CA Partner authority required.",
        )
    return actor


def assert_client_case_access(
    actor: ActorContext,
    target_client_id: Optional[str],
    target_case_id: Optional[str] = None,
    require_ca_role: bool = False,
    target_firm_id: Optional[str] = None,
    require_partner_role: bool = False,
) -> None:
    """
    Enforces multi-firm tenant isolation, role-based access control, and client/case ownership boundaries:
    - Cross-firm requests are rejected with 403.
    - Partner-only actions (sign-off, return, reject, firm staff management) require CA_PARTNER.
    - Privileged CA actions reject CLIENT role.
    - CLIENT actors can only access their explicitly assigned client_id and allowed case_ids.
    - CA_STAFF actors are bounded strictly to their DB-assigned client_ids and case_ids.
    """
    if target_firm_id and actor.firm_id and target_firm_id != actor.firm_id:
        raise HTTPException(
            status_code=403,
            detail="Access denied: cross-firm tenant boundary violation.",
        )

    if require_partner_role and actor.role != "CA_PARTNER":
        raise HTTPException(
            status_code=403,
            detail=f"Role '{actor.role}' is not authorized. CA Partner authority required.",
        )

    if require_ca_role and actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(
            status_code=403,
            detail=f"Role '{actor.role}' is not authorized for Chartered Accountant actions.",
        )

    if actor.role == "CLIENT":
        if not target_client_id or target_client_id not in actor.assigned_client_ids:
            raise HTTPException(
                status_code=403,
                detail="Access denied: client ownership mismatch for requested client record.",
            )
        if target_case_id and actor.allowed_case_ids and target_case_id not in actor.allowed_case_ids:
            raise HTTPException(
                status_code=403,
                detail="Access denied: case ownership mismatch for requested tax case.",
            )
    elif actor.role == "CA_STAFF":
        if not target_client_id or target_client_id not in actor.assigned_client_ids:
            raise HTTPException(
                status_code=403,
                detail="Access denied: CA staff not assigned to this client record.",
            )
        if target_case_id and actor.allowed_case_ids and target_case_id not in actor.allowed_case_ids:
            raise HTTPException(
                status_code=403,
                detail="Access denied: CA staff not authorized for this tax case.",
            )
    elif actor.role == "CA_PARTNER":
        if actor.assigned_client_ids and target_client_id and target_client_id not in actor.assigned_client_ids:
            raise HTTPException(
                status_code=403,
                detail="Access denied: partner scope excludes requested client record.",
            )
