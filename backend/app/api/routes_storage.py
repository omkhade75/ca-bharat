"""
Persistent Private Storage, Cryptographic Integrity, Backup Recovery & Retention API Routes
Restricted strictly to CA_PARTNER for backup/restore/integrity/retention governance.
"""

from datetime import datetime, timezone
import os
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db.models import DBFilingAcknowledgement, DBTaxCase, DBUploadedDocument
from ..db.repository import TaxpayerRepository
from ..db.session import get_db
from ..parsers.local_ocr import get_ocr_status
from ..services.storage_service import (
    DEFAULT_INTERNAL_RETENTION_YEARS,
    STATUTORY_RETENTION_REFERENCE,
    TEMP_FILE_DISPOSAL_NOTE,
    BackupKeyManager,
    BackupRecoveryService,
    DeletionJournalService,
    PrivateStorageService,
    StorageIntegrityError,
    get_firm_retention_policy,
    get_storage_root,
    is_backup_encryption_enabled,
    is_encryption_enabled,
    is_strict_production_security,
    resolve_retention_until,
    save_firm_retention_policy,
)
from .auth_context import ActorContext, require_ca_partner

router = APIRouter(prefix="/api/storage", tags=["Private Storage, Backup & Retention"])

_FORBIDDEN_RAW_KEY_HEADERS = (
    "X-Backup-Encryption-Key",
    "X-Encryption-Key",
    "X-Document-Encryption-Key",
    "X-Master-Key",
)


def _reject_raw_key_headers(request: Request) -> None:
    for header_name in _FORBIDDEN_RAW_KEY_HEADERS:
        if request.headers.get(header_name):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Security violation: raw encryption master keys MUST NOT be passed via HTTP header '{header_name}'. "
                    "Configure server-side secret management or KMS (BACKUP_ENCRYPTION_KEY / BACKUP_KMS_KEY_ID)."
                ),
            )


class CaseRetentionPolicyRequest(BaseModel):
    legal_hold: bool = Field(..., description="Prevent document deletion during active assessment, notice, or litigation")
    retention_years: int = Field(
        default=DEFAULT_INTERNAL_RETENTION_YEARS,
        ge=1,
        le=25,
        description="Internal firm case retention horizon in years from the end of the relevant Assessment Year",
    )
    document_category: Optional[str] = Field(
        default=None,
        description="Optional document category filter when extending/adjusting case retention",
    )
    reason: str = Field(..., min_length=3, max_length=500)


class FirmRetentionPolicyRequest(BaseModel):
    default_years: int = Field(default=DEFAULT_INTERNAL_RETENTION_YEARS, ge=1, le=25)
    category_years: Optional[Dict[str, int]] = None
    assessment_year_overrides: Optional[Dict[str, Any]] = None
    note: Optional[str] = Field(default=None, max_length=500)


@router.get("/health")
def get_storage_health(
    actor: ActorContext = Depends(require_ca_partner),
    db: Session = Depends(get_db),
):
    """Returns private vault health, encryption status, and retention metrics for the firm."""
    doc_count = (
        db.query(DBUploadedDocument)
        .filter(DBUploadedDocument.firm_id == actor.firm_id, DBUploadedDocument.archived_at.is_(None))
        .count()
    )
    encrypted_count = (
        db.query(DBUploadedDocument)
        .filter(
            DBUploadedDocument.firm_id == actor.firm_id,
            DBUploadedDocument.archived_at.is_(None),
            DBUploadedDocument.storage_encrypted == True,  # noqa: E712
        )
        .count()
    )
    legal_hold_count = (
        db.query(DBUploadedDocument)
        .filter(
            DBUploadedDocument.firm_id == actor.firm_id,
            DBUploadedDocument.legal_hold == True,  # noqa: E712
        )
        .count()
    )
    ack_count = (
        db.query(DBFilingAcknowledgement)
        .filter(
            DBFilingAcknowledgement.firm_id == actor.firm_id,
            DBFilingAcknowledgement.is_active == True,  # noqa: E712
        )
        .count()
    )
    policy = get_firm_retention_policy(db, actor.firm_id)
    return {
        "firm_id": actor.firm_id,
        "storage_root": str(get_storage_root()),
        "encryption_at_rest_configured": is_encryption_enabled(),
        "backup_encryption_configured": is_backup_encryption_enabled(),
        "backup_key_provider": BackupKeyManager.get_configured_key_provider(),
        "key_recovery": BackupKeyManager.get_key_recovery_diagnostics(),
        "retention_alignment": BackupRecoveryService.get_retention_alignment_status(db, actor.firm_id),
        "kms_key_id_configured": bool(os.getenv("BACKUP_KMS_KEY_ID", "").strip()),
        "raw_http_key_headers_rejected": True,
        "temp_file_disposal_note": TEMP_FILE_DISPOSAL_NOTE,
        "strict_production_security": is_strict_production_security(),
        "ocr_status": get_ocr_status(),
        "default_retention_years": policy["default_years"],
        "internal_retention_policy": policy,
        "statutory_reference_note": STATUTORY_RETENTION_REFERENCE,
        "documents_total": doc_count,
        "documents_encrypted": encrypted_count,
        "documents_under_legal_hold": legal_hold_count,
        "active_acknowledgements": ack_count,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/verify-integrity")
def verify_firm_storage_integrity(
    actor: ActorContext = Depends(require_ca_partner),
    db: Session = Depends(get_db),
):
    """Verifies SHA-256 hashes (and Fernet decryption if enabled) across all firm vault artifacts."""
    report = PrivateStorageService.verify_firm_storage_integrity(db=db, firm_id=actor.firm_id)
    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="STORAGE_INTEGRITY_VERIFIED",
        details=(
            f"Storage integrity sweep completed: {report.get('verified_ok', 0)} passed, "
            f"{report.get('failure_count', 0)} failed (status={report.get('status')})."
        ),
        category="Storage Governance",
    )
    return report


@router.post("/backup")
def export_firm_recovery_backup(
    request: Request,
    statutory_milestone: bool = False,
    actor: ActorContext = Depends(require_ca_partner),
    db: Session = Depends(get_db),
):
    """
    Exports a portable firm-scoped recovery ZIP archive. Uses strictly server-side secret management
    or KMS (BACKUP_ENCRYPTION_KEY / BACKUP_KMS_KEY_ID) — raw master keys are NEVER accepted via HTTP headers.
    """
    _reject_raw_key_headers(request)
    try:
        archive_bytes, manifest = BackupRecoveryService.create_recovery_archive(
            db=db,
            firm_id=actor.firm_id,
            actor_label=f"{actor.actor_name} ({actor.role})",
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    archive_sha256 = manifest.get("archive_sha256", "")
    is_enc = bool(manifest.get("encrypted", False))
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    prefix = "ca_bharat_statutory" if statutory_milestone else "ca_bharat_backup"
    filename = f"{prefix}_{actor.firm_id}_{ts}.zip"
    retention_meta = BackupRecoveryService.persist_local_backup_and_apply_retention(
        archive_bytes,
        filename,
        preserve_statutory_milestone=statutory_milestone,
    )

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="BACKUP_ARCHIVE_EXPORTED",
        details=(
            f"Exported recovery archive '{filename}' "
            f"(Encrypted={is_enc}, Entries={manifest.get('file_count', 0)}, ManifestSHA={archive_sha256[:12]}..., "
            f"RetainedLocal={retention_meta['retained_count']}, Pruned={len(retention_meta['pruned_backups'])})."
        ),
        category="Backup & Recovery",
    )

    return Response(
        content=archive_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "X-Backup-Archive-SHA256": archive_sha256,
            "X-Backup-Archive-Encrypted": "true" if is_enc else "false",
            "X-Local-Backup-Retained-Count": str(retention_meta["retained_count"]),
            "X-Local-Backup-Pruned": str(len(retention_meta["pruned_backups"])),
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/backups")
def list_local_backups(
    actor: ActorContext = Depends(require_ca_partner),
    db: Session = Depends(get_db),
):
    """Lists locally retained firm recovery backups and active retention policy limits."""
    from pathlib import Path
    from ..db.session import get_local_data_root
    backups_dir = (get_local_data_root() / "backups").resolve()
    max_cnt, max_days = BackupRecoveryService.get_backup_retention_limits()
    items = []
    if backups_dir.exists():
        for zp in sorted([p for p in backups_dir.glob("*.zip") if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True):
            items.append({
                "filename": zp.name,
                "size_bytes": zp.stat().st_size,
                "retention_class": "STATUTORY_MILESTONE" if zp.name.startswith("ca_bharat_statutory_") else "ROLLING_DR",
                "modified_at": datetime.fromtimestamp(zp.stat().st_mtime, tz=timezone.utc).isoformat(),
            })
    return {
        "max_retention_count": max_cnt,
        "max_retention_days": max_days,
        "retention_alignment": BackupRecoveryService.get_retention_alignment_status(db, actor.firm_id),
        "backups": items,
    }


@router.get("/deletion-journal")
def get_deletion_journal(actor: ActorContext = Depends(require_ca_partner)):
    """Returns pending and swept customer deletion journal entries for orphan cleanup verification."""
    entries = [e for e in DeletionJournalService.list_entries() if e.get("firm_id") == actor.firm_id]
    return {"entries": entries, "pending_count": sum(1 for e in entries if e.get("status") != "SWEPT")}


@router.post("/deletion-journal/sweep")
def sweep_deletion_journal(actor: ActorContext = Depends(require_ca_partner)):
    """Safely sweeps and removes orphaned files left behind after post-commit filesystem locks."""
    return DeletionJournalService.sweep_pending_deletions(firm_id=actor.firm_id)


@router.post("/backup/verify")
async def verify_uploaded_recovery_backup(
    request: Request,
    file: UploadFile = File(...),
    actor: ActorContext = Depends(require_ca_partner),
    db: Session = Depends(get_db),
):
    """Verifies checksum integrity + tenant isolation of a firm recovery archive using server-side KMS / BACKUP_ENCRYPTION_KEY."""
    _reject_raw_key_headers(request)
    raw_zip = await file.read()
    try:
        verification = BackupRecoveryService.verify_recovery_archive(
            raw_zip,
            expected_firm_id=actor.firm_id,
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="BACKUP_ARCHIVE_VERIFIED",
        details=(
            f"Verified backup archive '{file.filename}' -> "
            f"Status={verification.get('status')}, VerifiedFiles={verification.get('verified_files')}."
        ),
        category="Backup & Recovery",
    )
    return verification


@router.get("/retention/policy")
def get_firm_retention_policy_endpoint(
    actor: ActorContext = Depends(require_ca_partner),
    db: Session = Depends(get_db),
):
    """Returns the firm's configurable internal retention schedule separated from statutory limitation provisions."""
    policy = get_firm_retention_policy(db, actor.firm_id)
    return {
        "firm_id": actor.firm_id,
        "internal_retention_policy": policy,
        "statutory_reference_note": STATUTORY_RETENTION_REFERENCE,
    }


@router.put("/retention/policy")
def update_firm_retention_policy_endpoint(
    payload: FirmRetentionPolicyRequest,
    actor: ActorContext = Depends(require_ca_partner),
    db: Session = Depends(get_db),
):
    """Updates the firm's internal retention schedule per document category and assessment year."""
    try:
        updated = save_firm_retention_policy(
            db,
            actor.firm_id,
            default_years=payload.default_years,
            category_years=payload.category_years,
            assessment_year_overrides=payload.assessment_year_overrides,
            note=payload.note,
            updated_by=f"{actor.actor_name} ({actor.role})",
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="RETENTION_POLICY_CONFIGURED",
        details=(
            f"Updated internal firm retention policy: default_years={updated['default_years']}, "
            f"categories={len(updated.get('category_years', {}))}, "
            f"ay_overrides={list((updated.get('assessment_year_overrides') or {}).keys())}."
        ),
        category="Storage Governance",
    )
    return {
        "status": "UPDATED",
        "firm_id": actor.firm_id,
        "internal_retention_policy": updated,
        "statutory_reference_note": STATUTORY_RETENTION_REFERENCE,
    }


@router.patch("/retention/cases/{case_id}")
def update_case_retention_policy(
    case_id: str,
    payload: CaseRetentionPolicyRequest,
    actor: ActorContext = Depends(require_ca_partner),
    db: Session = Depends(get_db),
):
    """Applies/releases Legal Hold and updates internal retention horizon for a case."""
    tc = (
        db.query(DBTaxCase)
        .filter(DBTaxCase.id == case_id, DBTaxCase.firm_id == actor.firm_id)
        .first()
    )
    if not tc:
        raise HTTPException(status_code=404, detail=f"Tax case '{case_id}' not found in your firm.")

    firm_policy = get_firm_retention_policy(db, actor.firm_id)
    new_until, resolved_years, policy_source = resolve_retention_until(
        assessment_year=tc.assessment_year,
        document_category=payload.document_category,
        firm_policy=firm_policy,
        retention_years=payload.retention_years,
    )
    docs_q = db.query(DBUploadedDocument).filter(
        DBUploadedDocument.case_id == tc.id,
        DBUploadedDocument.firm_id == actor.firm_id,
    )
    if payload.document_category:
        docs_q = docs_q.filter(DBUploadedDocument.category == payload.document_category.strip().upper())
    docs = docs_q.all()
    acks = (
        []
        if payload.document_category and payload.document_category.strip().upper() != "ITR_V_ACKNOWLEDGEMENT"
        else (
            db.query(DBFilingAcknowledgement)
            .filter(DBFilingAcknowledgement.case_id == tc.id, DBFilingAcknowledgement.firm_id == actor.firm_id)
            .all()
        )
    )

    def _as_utc(dt):
        if dt is None:
            return None
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)

    for d in docs:
        d.legal_hold = payload.legal_hold
        cur_dt = _as_utc(d.retention_until)
        if payload.legal_hold:
            if cur_dt is None or cur_dt < new_until:
                d.retention_until = new_until
        else:
            d.retention_until = new_until
    for a in acks:
        a.legal_hold = payload.legal_hold
        cur_dt = _as_utc(a.retention_until)
        if payload.legal_hold:
            if cur_dt is None or cur_dt < new_until:
                a.retention_until = new_until
        else:
            a.retention_until = new_until

    db.commit()

    TaxpayerRepository(db).add_audit_log(
        firm_id=actor.firm_id,
        case_id=tc.id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="RETENTION_POLICY_UPDATED",
        pan=tc.client_pan,
        details=(
            f"Updated case retention policy for {tc.id}: legal_hold={payload.legal_hold}, "
            f"retention_years={resolved_years} ({policy_source}), docs_updated={len(docs)}, acks_updated={len(acks)}. "
            f"Reason: {payload.reason}"
        ),
        category="Storage Governance",
    )

    return {
        "status": "UPDATED",
        "case_id": tc.id,
        "assessment_year": tc.assessment_year,
        "legal_hold": payload.legal_hold,
        "retention_years": resolved_years,
        "policy_source": policy_source,
        "retention_until": new_until.isoformat(),
        "documents_updated": len(docs),
        "acknowledgements_updated": len(acks),
    }
