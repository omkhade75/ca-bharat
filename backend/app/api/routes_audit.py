"""
Immutable Audit Stream & DPDP Event Log API Routes
Enforces strict multi-firm tenant isolation and CA role scoping:
- CLIENT role gets 403 on firm-wide audit logs.
- CA_STAFF sees audit logs strictly scoped to their assigned client PANs.
- CA_PARTNER sees all audit logs within actor.firm_id.
"""

from datetime import datetime, timezone
import hashlib
import json
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from ..db.session import get_db
from ..db.models import DBClientProfile, DBAuditLog, DBTaxCase
from ..db.repository import TaxpayerRepository
from ..services.case_manager import case_manager
from .auth_context import (
    ActorContext,
    DEFAULT_FIRM_ID,
    require_authenticated_actor,
    assert_client_case_access,
    CA_PRIVILEGED_ROLES,
)

router = APIRouter(prefix="/api/audit", tags=["Regulatory Audit Stream"])


@router.get("/logs", response_model=List[Dict[str, Any]])
def get_audit_logs(
    case_id: Optional[str] = Query(None, description="Filter by tax case ID"),
    category: Optional[str] = Query(None, description="Filter by audit category"),
    pan: Optional[str] = Query(None, description="Filter by taxpayer PAN"),
    limit: int = Query(100, ge=1, le=500),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Returns chronological immutable activity log stream scoped strictly to actor's firm, role, and optional filters."""
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(
            status_code=403,
            detail=f"Role '{actor.role}' is not authorized to view firm-wide compliance audit logs.",
        )

    allowed_pans: Optional[List[str]] = None
    if actor.role == "CA_STAFF":
        if not actor.assigned_client_ids:
            return []
        assigned_clients = (
            db.query(DBClientProfile)
            .filter(
                DBClientProfile.firm_id == actor.firm_id,
                DBClientProfile.id.in_(actor.assigned_client_ids),
            )
            .all()
        )
        allowed_pans = [c.pan.upper() for c in assigned_clients]

    query = db.query(DBAuditLog).filter(DBAuditLog.firm_id == actor.firm_id)
    if allowed_pans is not None:
        query = query.filter(DBAuditLog.pan.in_(allowed_pans))
    if case_id:
        query = query.filter(DBAuditLog.case_id == case_id)
    if category:
        query = query.filter(DBAuditLog.category == category)
    if pan:
        clean_pan = pan.strip().upper()
        if allowed_pans is not None and clean_pan not in allowed_pans:
            return []
        query = query.filter(DBAuditLog.pan == clean_pan)

    db_logs = query.order_by(DBAuditLog.timestamp.desc()).limit(limit).all()
    serialized = [
        {
            "id": log.id,
            "firm_id": log.firm_id,
            "case_id": log.case_id,
            "timestamp": log.timestamp.isoformat() if log.timestamp else "",
            "actor": log.actor,
            "action": log.action,
            "client_name": log.client_name,
            "pan": log.pan,
            "details": log.details,
            "ip_address": log.ip_address,
            "category": log.category,
        }
        for log in db_logs
    ]

    if actor.firm_id == DEFAULT_FIRM_ID and not case_id and not category and not pan:
        seen_pairs = {(s["action"], s["details"]) for s in serialized}
        for evt in reversed(case_manager.audit_logs):
            if allowed_pans is not None and (evt.get("pan") or "").upper() not in allowed_pans:
                continue
            if (evt.get("action"), evt.get("details")) not in seen_pairs:
                serialized.append(evt)
    return serialized[:limit]


@router.get("/export/{case_id}")
def export_case_audit_bundle(
    case_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Exports complete immutable audit log bundle for a specific tax case as downloadable JSON."""
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Only authorized Chartered Accountants can export case compliance audit logs.",
        )

    tc = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tc:
        raise HTTPException(status_code=404, detail=f"Tax case '{case_id}' not found.")

    assert_client_case_access(
        actor,
        target_client_id=tc.client_id,
        target_case_id=tc.id,
        target_firm_id=tc.firm_id,
        require_ca_role=True,
    )

    logs = (
        db.query(DBAuditLog)
        .filter(DBAuditLog.firm_id == tc.firm_id, DBAuditLog.case_id == tc.id)
        .order_by(DBAuditLog.timestamp.asc())
        .all()
    )
    bundle = {
        "export_type": "CA_BHARAT_STATUTORY_AUDIT_TRAIL",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "exported_by": f"{actor.actor_name} ({actor.role})",
        "firm_id": tc.firm_id,
        "case_id": tc.id,
        "client_pan": tc.client_pan,
        "assessment_year": tc.assessment_year,
        "event_count": len(logs),
        "events": [
            {
                "id": log.id,
                "timestamp": log.timestamp.isoformat() if log.timestamp else "",
                "actor": log.actor,
                "action": log.action,
                "category": log.category,
                "details": log.details,
            }
            for log in logs
        ],
    }
    raw_bytes = json.dumps(bundle, indent=2, default=str).encode("utf-8")
    digest = hashlib.sha256(raw_bytes).hexdigest()
    filename = f"audit_trail_{tc.client_pan}_{tc.assessment_year}_{tc.id}.json"

    TaxpayerRepository(db).add_audit_log(
        firm_id=tc.firm_id,
        case_id=tc.id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="AUDIT_TRAIL_EXPORTED",
        pan=tc.client_pan,
        details=f"Exported case audit trail ({len(logs)} events, SHA-256={digest[:12]}...).",
        category="Regulatory Audit",
    )

    return Response(
        content=raw_bytes,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "X-Audit-Bundle-SHA256": digest,
            "Cache-Control": "no-store, private",
        },
    )
