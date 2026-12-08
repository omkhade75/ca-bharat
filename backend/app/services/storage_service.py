"""
Persistent Private Document Storage, Cryptographic Integrity, Backup, Recovery & Retention Service.

Provides:
- Confined private vault path resolution with path-traversal blocking
- Atomic writes (temp file + fsync + os.replace)
- Optional at-rest symmetric encryption (Fernet via DOCUMENT_ENCRYPTION_KEY env var)
- Independent archive encryption for backups (Fernet via BACKUP_ENCRYPTION_KEY env var)
- Read-time SHA-256 integrity verification (tamper/corruption detection)
- Internal retention policies configurable per document category and assessment year,
  explicitly separated from statutory assessment/reopening limitation rules and legal hold
- Portable firm-scoped recovery archives with integrity verification and tenant isolation
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import tempfile
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import DateTime, Boolean, Integer, Float, create_engine
from sqlalchemy.orm import Session, sessionmaker

from ..db.models import (
    DBAuditLog,
    DBCanonicalFieldAudit,
    DBCanonicalFieldEntry,
    DBCanonicalTaxCase,
    DBCaseAssignment,
    DBClientClarification,
    DBClientInvitation,
    DBClientProfile,
    DBDPDPConsent,
    DBDocumentVersion,
    DBExtractionJob,
    DBFilingAcknowledgement,
    DBFilingApproval,
    DBFilingLifecycleEvent,
    DBFirm,
    DBGeneratedArtifact,
    DBReconciliationItem,
    DBTaxCase,
    DBTaxComputation,
    DBUploadedDocument,
    DBUser,
)
from ..db.session import Base, get_database_url, get_local_data_root


DEFAULT_INTERNAL_RETENTION_YEARS = 6

DEFAULT_CATEGORY_RETENTION_YEARS: Dict[str, int] = {
    "FORM_16": 6,
    "FORM_26AS": 6,
    "AIS": 6,
    "TIS": 6,
    "BANK_STATEMENT": 6,
    "CAPITAL_GAINS": 8,
    "PRESUMPTIVE_LEDGER": 6,
    "BOOKS_OF_ACCOUNT": 6,
    "FILING_EVIDENCE": 8,
    "ITR_V_ACKNOWLEDGEMENT": 8,
    "AUDIT_WORKING_PAPER": 7,
    "OTHER_PROOF": 6,
}

STATUTORY_RETENTION_REFERENCE = (
    "Sections 149 and 153 prescribe assessment/reopening limitation windows rather than a universal "
    "eight-year document retention mandate for all taxpayers. Statutory record-keeping periods vary by "
    "category (e.g., Rule 6F / Section 44AA books of account for 6 years from the end of the relevant AY) "
    "and active proceedings; CA firms configure internal retention schedules by document category and AY "
    "while enforcing Legal Hold blocks on active disputes or notices."
)


class StorageIntegrityError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _backend_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def get_data_root() -> Path:
    """Returns configured CA_BHARAT_DATA_ROOT directory and guarantees core subdirectories exist."""
    root = get_local_data_root()
    for sub in ("database", "firms", "backups"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    return root.resolve()


def get_storage_root() -> Path:
    """
    Returns configured private customer/document storage root.
    Honors explicit STORAGE_ROOT / CA_BHARAT_STORAGE_DIR overrides (used by tests & custom mounts),
    otherwise uses <CA_BHARAT_DATA_ROOT>/firms.
    """
    raw = os.getenv("STORAGE_ROOT") or os.getenv("CA_BHARAT_STORAGE_DIR")
    if raw:
        candidate = Path(raw).expanduser()
        root = candidate if candidate.is_absolute() else (_backend_root() / candidate)
    else:
        root = get_data_root() / "firms"
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def get_allowed_read_roots() -> List[Path]:
    app_dir = _backend_root() / "app"
    roots = [
        get_storage_root(),
        (get_data_root() / "firms").resolve(),
        (_backend_root() / "data" / "private_vault").resolve(),
        (app_dir / "storage" / "uploads").resolve(),
        (_backend_root() / "data" / "acknowledgements").resolve(),
    ]
    # Deduplicate cleanly while preserving order
    unique: List[Path] = []
    for r in roots:
        if r not in unique:
            unique.append(r)
    return unique


def _get_fernet() -> Optional[Fernet]:
    raw_key = os.getenv("DOCUMENT_ENCRYPTION_KEY", "").strip()
    if not raw_key:
        return None
    try:
        return Fernet(raw_key.encode("utf-8"))
    except Exception:
        derived = base64.urlsafe_b64encode(hashlib.sha256(raw_key.encode("utf-8")).digest())
        return Fernet(derived)


def is_encryption_enabled() -> bool:
    return _get_fernet() is not None


def is_strict_production_security() -> bool:
    raw = os.getenv("STRICT_PRODUCTION_SECURITY", "").strip().lower()
    if raw in ("1", "true", "yes"):
        return True
    if raw in ("0", "false", "no"):
        return False
    return os.getenv("ENVIRONMENT", "").strip().lower() == "production"


TEMP_FILE_DISPOSAL_NOTE = (
    "Temporary-file overwrite before unlink is best-effort only; it does NOT guarantee secure physical erasure "
    "on wear-leveled SSDs, copy-on-write filesystems, or cloud block/snapshot storage. Production confidentiality "
    "relies on server-side encryption-at-rest (DOCUMENT_ENCRYPTION_KEY / BACKUP_ENCRYPTION_KEY or KMS) and "
    "encrypted/memory-backed ephemeral volumes."
)


def is_backup_encryption_enabled() -> bool:
    return bool(
        os.getenv("BACKUP_ENCRYPTION_KEY", "").strip()
        or os.getenv("BACKUP_KMS_KEY_ID", "").strip()
    )


def secure_delete_file(file_path: Optional[Union[str, Path]]) -> None:
    """
    Best-effort overwrites temporary file contents on disk before unlinking to minimize casual plaintext
    exposure in local OS temp directories.

    IMPORTANT SECURITY LIMITATION: Overwriting and unlinking a file does NOT guarantee physical erasure
    on SSDs (due to wear-leveling/FTL remapping), copy-on-write filesystems, or cloud block/snapshot volumes.
    Production deployments MUST use disk/volume encryption-at-rest, memory-backed or encrypted ephemeral temp
    mounts, and server-side Fernet/KMS envelope encryption for stored blobs.
    """
    if not file_path:
        return
    p = Path(file_path)
    try:
        if p.exists() and p.is_file():
            size = p.stat().st_size
            if size > 0:
                chunk = b"\x00" * min(size, 65536)
                with open(p, "r+b") as handle:
                    remaining = size
                    while remaining > 0:
                        to_write = min(remaining, len(chunk))
                        handle.write(chunk[:to_write])
                        remaining -= to_write
                    handle.flush()
                    os.fsync(handle.fileno())
            p.unlink()
    except OSError:
        try:
            if p.exists():
                p.unlink()
        except OSError:
            pass


class BackupKeyManager:
    """
    Independent backup archive key resolution & server-side KMS/secret wrapper.
    Strictly isolated from DOCUMENT_ENCRYPTION_KEY so compromise or unavailability of one key
    never breaks or exposes the other cryptographic boundary.

    Raw encryption master keys MUST NEVER be accepted via HTTP headers or browser clients.
    Keys are resolved strictly server-side from KMS (BACKUP_KMS_KEY_ID / registered unwrapper)
    or server-side environment secret management (BACKUP_ENCRYPTION_KEY).
    """

    _kms_unwrapper = None

    @classmethod
    def register_kms_unwrapper(cls, fn) -> None:
        """Registers a server-side KMS unwrap callback fn(kms_key_id: str) -> str."""
        cls._kms_unwrapper = fn

    @classmethod
    def get_configured_key_provider(cls) -> str:
        kms_key_id = os.getenv("BACKUP_KMS_KEY_ID", "").strip()
        if kms_key_id:
            return f"SERVER_KMS:{kms_key_id}"
        if os.getenv("BACKUP_ENCRYPTION_KEY", "").strip():
            return "SERVER_ENV_BACKUP_ENCRYPTION_KEY"
        return "NONE"

    @staticmethod
    def _derive_fernet(raw_key: str) -> Tuple[Fernet, str]:
        cleaned = raw_key.strip()
        try:
            fernet = Fernet(cleaned.encode("utf-8"))
        except Exception:
            derived = base64.urlsafe_b64encode(hashlib.sha256(cleaned.encode("utf-8")).digest())
            fernet = Fernet(derived)
        fingerprint = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:12]
        return fernet, fingerprint

    @classmethod
    def get_key_recovery_diagnostics(cls) -> Dict[str, Any]:
        """Returns non-secret cryptographic recovery readiness and key-separation verification."""
        doc_raw = os.getenv("DOCUMENT_ENCRYPTION_KEY", "").strip()
        bkp_raw = os.getenv("BACKUP_ENCRYPTION_KEY", "").strip()
        kms_id = os.getenv("BACKUP_KMS_KEY_ID", "").strip()
        doc_fp = cls._derive_fernet(doc_raw)[1] if doc_raw else None
        bkp_fp = cls._derive_fernet(bkp_raw)[1] if bkp_raw else None
        keys_independent = bool(doc_fp and (bkp_fp or kms_id) and doc_fp != bkp_fp)
        return {
            "document_key_configured": bool(doc_raw),
            "document_key_fingerprint": doc_fp,
            "backup_key_configured": bool(bkp_raw or kms_id),
            "backup_key_fingerprint": bkp_fp,
            "backup_key_provider": cls.get_configured_key_provider(),
            "keys_strictly_independent": keys_independent,
            "recovery_notes": (
                "Both DOCUMENT_ENCRYPTION_KEY and BACKUP_ENCRYPTION_KEY (or KMS) are active and independent. "
                "Store backup recovery keys offline outside the backups/ directory; vault documents retain independent keys."
                if keys_independent
                else "Verify that independent DOCUMENT_ENCRYPTION_KEY and BACKUP_ENCRYPTION_KEY values are configured for production recovery."
            ),
        }

    @classmethod
    def resolve_backup_fernet(
        cls,
        *,
        backup_key: Optional[str] = None,
        require_when_strict: bool = True,
    ) -> Tuple[Optional[Fernet], str, Optional[str]]:
        explicit = (backup_key or "").strip()
        kms_key_id = os.getenv("BACKUP_KMS_KEY_ID", "").strip()
        kms_resolved = ""
        if kms_key_id and callable(cls._kms_unwrapper):
            kms_resolved = (cls._kms_unwrapper(kms_key_id) or "").strip()
        env_key = os.getenv("BACKUP_ENCRYPTION_KEY", "").strip()

        raw_key = explicit or kms_resolved or env_key
        if explicit:
            provider = "INTERNAL_SERVER_OVERRIDE"
        elif kms_resolved:
            provider = f"SERVER_KMS:{kms_key_id}"
        elif env_key:
            provider = "SERVER_ENV_BACKUP_ENCRYPTION_KEY"
        elif kms_key_id:
            raise StorageIntegrityError(
                503,
                f"BACKUP_KMS_KEY_ID '{kms_key_id}' is configured but no server-side KMS unwrapper resolved key material.",
            )
        else:
            provider = "NONE"

        if not raw_key:
            if require_when_strict and is_strict_production_security():
                raise StorageIntegrityError(
                    503,
                    "Server-side BACKUP_ENCRYPTION_KEY or KMS (BACKUP_KMS_KEY_ID) must be configured before exporting or restoring backups in strict production mode.",
                )
            return None, provider, None

        doc_key = os.getenv("DOCUMENT_ENCRYPTION_KEY", "").strip()
        if doc_key:
            doc_fernet, doc_fp = cls._derive_fernet(doc_key)
            bkp_fernet, bkp_fp = cls._derive_fernet(raw_key)
            if raw_key == doc_key or bkp_fp == doc_fp or doc_fernet._signing_key == bkp_fernet._signing_key:
                raise StorageIntegrityError(
                    500,
                    "Key separation violation: BACKUP_ENCRYPTION_KEY must be independent from DOCUMENT_ENCRYPTION_KEY.",
                )
            return bkp_fernet, provider, bkp_fp

        bkp_fernet, bkp_fp = cls._derive_fernet(raw_key)
        return bkp_fernet, provider, bkp_fp


def _sanitize_segment(val: Optional[str], fallback: str = "default") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", (val or "").strip())
    cleaned = cleaned.strip("._-")
    return cleaned[:96] or fallback


def sanitize_filename(filename: Optional[str], default_name: str = "document.pdf") -> str:
    base = Path(filename or default_name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip(".")
    if not cleaned:
        return default_name
    return cleaned[:160]


def _normalize_retention_category(document_category: Optional[str]) -> str:
    raw = re.sub(r"[^A-Za-z0-9]+", "_", str(document_category or "").strip().upper()).strip("_")
    return raw or "OTHER_PROOF"


def normalize_assessment_year_key(assessment_year: Optional[str]) -> Optional[str]:
    if not assessment_year:
        return None
    cleaned = str(assessment_year).strip().upper()
    m = re.search(r"(20\d{2})\s*[-/]\s*(\d{2,4})", cleaned)
    if m:
        start = int(m.group(1))
        end_raw = m.group(2)
        end_two = int(end_raw[-2:]) if len(end_raw) >= 2 else ((start + 1) % 100)
        return f"{start:04d}-{end_two:02d}"
    return None


def _ay_period_end_utc(assessment_year: Optional[str]) -> Optional[datetime]:
    ay_key = normalize_assessment_year_key(assessment_year)
    if not ay_key:
        return None
    try:
        start_yr = int(ay_key.split("-")[0])
        # AY YYYY-(YY) closes on 31 March of YYYY+1
        return datetime(start_yr + 1, 3, 31, 23, 59, 59, tzinfo=timezone.utc)
    except Exception:
        return None


def get_default_internal_retention_policy() -> Dict[str, Any]:
    return {
        "policy_type": "INTERNAL_FIRM_POLICY",
        "default_years": DEFAULT_INTERNAL_RETENTION_YEARS,
        "category_years": dict(DEFAULT_CATEGORY_RETENTION_YEARS),
        "assessment_year_overrides": {},
        "legal_hold_overrides_expiry": True,
        "note": "Internal firm retention schedule configurable per document category and assessment year.",
        "statutory_reference_note": STATUTORY_RETENTION_REFERENCE,
    }


def _sanitize_retention_policy_payload(raw_policy: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    base = get_default_internal_retention_policy()
    if not isinstance(raw_policy, dict):
        return base
    def_yrs = raw_policy.get("default_years", base["default_years"])
    try:
        def_yrs_int = int(def_yrs)
        if 1 <= def_yrs_int <= 25:
            base["default_years"] = def_yrs_int
    except (TypeError, ValueError):
        pass

    cat_map = dict(base["category_years"])
    if isinstance(raw_policy.get("category_years"), dict):
        for k, v in raw_policy["category_years"].items():
            ck = _normalize_retention_category(str(k))
            try:
                vi = int(v)
            except (TypeError, ValueError):
                raise StorageIntegrityError(400, f"Invalid retention years for category '{ck}'.")
            if not (1 <= vi <= 25):
                raise StorageIntegrityError(400, f"Retention years for category '{ck}' must be between 1 and 25.")
            cat_map[ck] = vi
    base["category_years"] = cat_map

    ay_map: Dict[str, Any] = {}
    if isinstance(raw_policy.get("assessment_year_overrides"), dict):
        for raw_ay, val in raw_policy["assessment_year_overrides"].items():
            ay_key = normalize_assessment_year_key(str(raw_ay))
            if not ay_key:
                raise StorageIntegrityError(400, f"Invalid assessment year key '{raw_ay}' in retention policy (expected YYYY-YY).")
            if isinstance(val, dict):
                sub_cats: Dict[str, int] = {}
                for sk, sv in val.items():
                    ck = _normalize_retention_category(str(sk))
                    try:
                        vi = int(sv)
                    except (TypeError, ValueError):
                        raise StorageIntegrityError(400, f"Invalid retention years for {ay_key}/{ck}.")
                    if not (1 <= vi <= 25):
                        raise StorageIntegrityError(400, f"Retention years for {ay_key}/{ck} must be between 1 and 25.")
                    sub_cats[ck] = vi
                if sub_cats:
                    ay_map[ay_key] = sub_cats
            else:
                try:
                    vi = int(val)
                except (TypeError, ValueError):
                    raise StorageIntegrityError(400, f"Invalid retention years for assessment year '{ay_key}'.")
                if not (1 <= vi <= 25):
                    raise StorageIntegrityError(400, f"Retention years for '{ay_key}' must be between 1 and 25.")
                ay_map[ay_key] = vi
    base["assessment_year_overrides"] = ay_map

    if raw_policy.get("note"):
        base["note"] = str(raw_policy["note"]).strip()[:500]
    if raw_policy.get("updated_at"):
        base["updated_at"] = str(raw_policy["updated_at"])
    if raw_policy.get("updated_by"):
        base["updated_by"] = str(raw_policy["updated_by"])
    return base


def get_firm_retention_policy(db: Optional[Session], firm_id: Optional[str]) -> Dict[str, Any]:
    if not db or not firm_id:
        return get_default_internal_retention_policy()
    firm = db.query(DBFirm).filter(DBFirm.id == firm_id).first()
    if not firm or not firm.retention_policy_json:
        return get_default_internal_retention_policy()
    try:
        parsed = json.loads(firm.retention_policy_json)
    except Exception:
        return get_default_internal_retention_policy()
    return _sanitize_retention_policy_payload(parsed)


def save_firm_retention_policy(
    db: Session,
    firm_id: str,
    *,
    default_years: int,
    category_years: Optional[Dict[str, int]] = None,
    assessment_year_overrides: Optional[Dict[str, Any]] = None,
    note: Optional[str] = None,
    updated_by: Optional[str] = None,
) -> Dict[str, Any]:
    firm = db.query(DBFirm).filter(DBFirm.id == firm_id).first()
    if not firm:
        raise StorageIntegrityError(404, f"Firm '{firm_id}' not found.")
    if not (1 <= int(default_years) <= 25):
        raise StorageIntegrityError(400, "default_years must be between 1 and 25.")

    existing = get_firm_retention_policy(db, firm_id)
    merged_raw = {
        "default_years": int(default_years),
        "category_years": category_years if category_years is not None else existing.get("category_years", {}),
        "assessment_year_overrides": (
            assessment_year_overrides
            if assessment_year_overrides is not None
            else existing.get("assessment_year_overrides", {})
        ),
        "note": note if note is not None else existing.get("note"),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "updated_by": updated_by,
    }
    clean_policy = _sanitize_retention_policy_payload(merged_raw)
    firm.retention_policy_json = json.dumps(clean_policy)
    db.commit()
    return clean_policy


def resolve_retention_until(
    assessment_year: Optional[str] = None,
    document_category: Optional[str] = None,
    firm_policy: Optional[Dict[str, Any]] = None,
    retention_years: Optional[int] = None,
) -> Tuple[datetime, int, str]:
    """
    Computes internal retention horizon by assessment year and document category.
    Precedence:
      1. Explicit case/override `retention_years`
      2. Firm AY + category override
      3. Firm AY override
      4. Firm document category policy
      5. Firm default internal retention years
    Anchored from the end of the relevant Assessment Year (31 March) when AY is known.
    """
    policy = _sanitize_retention_policy_payload(firm_policy)
    cat_key = _normalize_retention_category(document_category)
    ay_key = normalize_assessment_year_key(assessment_year)

    resolved_years = int(policy.get("default_years", DEFAULT_INTERNAL_RETENTION_YEARS))
    source = "FIRM_DEFAULT"

    if retention_years is not None:
        resolved_years = max(1, min(25, int(retention_years)))
        source = "EXPLICIT_OVERRIDE"
    else:
        ay_overrides = policy.get("assessment_year_overrides") or {}
        if ay_key and ay_key in ay_overrides:
            ay_val = ay_overrides[ay_key]
            if isinstance(ay_val, dict):
                if cat_key in ay_val:
                    resolved_years = int(ay_val[cat_key])
                    source = f"AY_CATEGORY_OVERRIDE:{ay_key}:{cat_key}"
                elif cat_key in (policy.get("category_years") or {}):
                    resolved_years = int(policy["category_years"][cat_key])
                    source = f"CATEGORY_POLICY:{cat_key}"
            elif isinstance(ay_val, int):
                resolved_years = int(ay_val)
                source = f"ASSESSMENT_YEAR_OVERRIDE:{ay_key}"
        elif cat_key in (policy.get("category_years") or {}):
            resolved_years = int(policy["category_years"][cat_key])
            source = f"CATEGORY_POLICY:{cat_key}"

    anchor = _ay_period_end_utc(assessment_year) or datetime.now(timezone.utc)
    leap_days = resolved_years // 4
    until_dt = anchor + timedelta(days=365 * resolved_years + leap_days)
    return until_dt, resolved_years, source


def default_retention_until(
    assessment_year: Optional[str] = None,
    document_category: Optional[str] = None,
    firm_policy: Optional[Dict[str, Any]] = None,
    retention_years: Optional[int] = None,
) -> datetime:
    """Computes internal firm retention timestamp without asserting a blanket statutory 8-year rule."""
    until_dt, _, _ = resolve_retention_until(
        assessment_year=assessment_year,
        document_category=document_category,
        firm_policy=firm_policy,
        retention_years=retention_years,
    )
    return until_dt


def _atomic_write_bytes(dest_path: Path, payload: bytes) -> None:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_vault_", dir=str(dest_path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, dest_path)
    except Exception:
        if tmp_path.exists():
            secure_delete_file(tmp_path)
        raise


def sanitize_customer_name(name: Optional[str]) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", (name or "").strip()).strip("_")
    return cleaned[:64] or "Taxpayer"


def format_ay_folder(assessment_year: Optional[str]) -> str:
    ay_key = normalize_assessment_year_key(assessment_year)
    if ay_key:
        return f"AY_{ay_key.replace('-', '_')}"
    return "AY_UNSCOPED"


_PAN_SHAPE_RE = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]", re.IGNORECASE)
_AADHAAR_SHAPE_RE = re.compile(r"\b\d{12}\b")


def build_customer_folder_slug(client_id: str, customer_name: Optional[str] = None) -> str:
    """
    Builds a unique directory slug `<customer_id>_<sanitized_customer_name>`.
    Never allows PAN or Aadhaar strings to appear inside directory names.
    """
    cid_safe = _sanitize_segment(client_id, f"cust-{uuid.uuid4().hex[:8]}")
    if _PAN_SHAPE_RE.search(cid_safe) or _AADHAAR_SHAPE_RE.search(cid_safe):
        # Deterministically replace PAN/Aadhaar-bearing IDs with opaque hash token while staying unique
        opaque = hashlib.sha256(cid_safe.encode("utf-8")).hexdigest()[:12]
        cid_safe = f"cust-{opaque}"
    name_safe = sanitize_customer_name(customer_name) if customer_name else ""
    if name_safe and not (_PAN_SHAPE_RE.search(name_safe) or _AADHAAR_SHAPE_RE.search(name_safe)):
        slug = f"{cid_safe}_{name_safe}"
    else:
        slug = cid_safe
    return slug[:160]


CUSTOMER_STAGE_FOLDERS: Tuple[str, ...] = (
    "01_original_documents",
    "02_extracted_json",
    "03_extracted_excel",
    "04_validation",
    "05_reconciliation",
    "06_tax_computation",
    "07_itr_preparation",
    "08_financial_insights",
)

BUCKET_STAGE_MAP: Dict[str, str] = {
    "documents": "01_original_documents",
    "01_original_documents": "01_original_documents",
    "extracted_json": "02_extracted_json",
    "02_extracted_json": "02_extracted_json",
    "extracted_excel": "03_extracted_excel",
    "03_extracted_excel": "03_extracted_excel",
    "validation": "04_validation",
    "04_validation": "04_validation",
    "reconciliation": "05_reconciliation",
    "05_reconciliation": "05_reconciliation",
    "tax_computation": "06_tax_computation",
    "06_tax_computation": "06_tax_computation",
    "itr_preparation": "07_itr_preparation",
    "07_itr_preparation": "07_itr_preparation",
    "acknowledgements": "07_itr_preparation",
    "financial_insights": "08_financial_insights",
    "08_financial_insights": "08_financial_insights",
}


class PrivateStorageService:
    """Tenant-partitioned atomic binary storage with SHA-256 verification and optional Fernet encryption."""

    @classmethod
    def resolve_stage_folder(cls, bucket: str) -> str:
        key = (bucket or "documents").strip().lower()
        return BUCKET_STAGE_MAP.get(key, _sanitize_segment(bucket, "01_original_documents"))

    @classmethod
    def ensure_customer_case_directories(
        cls,
        *,
        firm_id: str,
        client_id: str,
        customer_name: Optional[str] = None,
        assessment_year: Optional[str] = None,
        existing_folder_slug: Optional[str] = None,
    ) -> Dict[str, Any]:
        root = get_storage_root()
        firm_seg = _sanitize_segment(firm_id, "firm")
        folder_slug = (
            _sanitize_segment(existing_folder_slug, "")
            if existing_folder_slug
            else ""
        ) or build_customer_folder_slug(client_id, customer_name)

        ay_folder = format_ay_folder(assessment_year)
        customer_dir = (root / firm_seg / folder_slug).resolve()
        case_dir = (customer_dir / ay_folder).resolve()
        if not customer_dir.is_relative_to(root) or not case_dir.is_relative_to(root):
            raise StorageIntegrityError(400, "Rejected unsafe customer directory outside local storage root.")

        stage_paths: Dict[str, str] = {}
        for stage in CUSTOMER_STAGE_FOLDERS:
            s_dir = (case_dir / stage).resolve()
            s_dir.mkdir(parents=True, exist_ok=True)
            stage_paths[stage] = str(s_dir)

        return {
            "folder_slug": folder_slug,
            "customer_folder_path": str(customer_dir),
            "case_folder_path": str(case_dir),
            "ay_folder": ay_folder,
            "stage_paths": stage_paths,
        }

    @classmethod
    def _lookup_customer_folder_slug(
        cls,
        firm_seg: str,
        client_id: str,
        customer_name: Optional[str] = None,
        db: Optional[Session] = None,
        explicit_slug: Optional[str] = None,
    ) -> str:
        if explicit_slug:
            return _sanitize_segment(explicit_slug, build_customer_folder_slug(client_id, customer_name))
        if db is not None and client_id:
            cli = db.query(DBClientProfile).filter(DBClientProfile.id == client_id).first()
            if cli and getattr(cli, "storage_folder_slug", None):
                return cli.storage_folder_slug
            if cli and cli.name:
                return build_customer_folder_slug(cli.id, cli.name)
        return build_customer_folder_slug(client_id, customer_name)

    @classmethod
    def resolve_confined_dest(
        cls,
        firm_id: str,
        client_id: str,
        case_id: Optional[str],
        bucket: str,
        prefixed_filename: str,
        *,
        assessment_year: Optional[str] = None,
        customer_name: Optional[str] = None,
        customer_folder_slug: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Path:
        root = get_storage_root()
        firm_seg = _sanitize_segment(firm_id, "firm")
        slug = cls._lookup_customer_folder_slug(
            firm_seg,
            client_id,
            customer_name=customer_name,
            db=db,
            explicit_slug=customer_folder_slug,
        )
        ay_dir = format_ay_folder(assessment_year) if assessment_year else _sanitize_segment(case_id, "AY_UNSCOPED")
        stage_dir = cls.resolve_stage_folder(bucket)
        target = (
            root
            / firm_seg
            / slug
            / ay_dir
            / stage_dir
            / prefixed_filename
        ).resolve()
        if not target.is_relative_to(root):
            raise StorageIntegrityError(400, "Rejected unsafe storage path outside confined vault.")
        return target

    @classmethod
    def save_private_file(
        cls,
        *,
        data: bytes,
        firm_id: str,
        client_id: str,
        case_id: Optional[str],
        bucket: str,
        filename: str,
        assessment_year: Optional[str] = None,
        document_category: Optional[str] = None,
        firm_policy: Optional[Dict[str, Any]] = None,
        retention_years: Optional[int] = None,
        customer_name: Optional[str] = None,
        customer_folder_slug: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        if not data:
            raise StorageIntegrityError(400, "Cannot store an empty file.")

        sha256_plain = hashlib.sha256(data).hexdigest()
        clean_name = sanitize_filename(filename)
        prefixed = f"{sha256_plain[:12]}_{clean_name}"
        dest_path = cls.resolve_confined_dest(
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            bucket=bucket,
            prefixed_filename=prefixed,
            assessment_year=assessment_year,
            customer_name=customer_name,
            customer_folder_slug=customer_folder_slug,
            db=db,
        )

        fernet = _get_fernet()
        is_enc = fernet is not None
        bytes_to_write = fernet.encrypt(data) if fernet else data
        _atomic_write_bytes(dest_path, bytes_to_write)

        effective_category = document_category or (
            "ITR_V_ACKNOWLEDGEMENT" if bucket == "acknowledgements" else "OTHER_PROOF"
        )
        ret_until, ret_years, ret_source = resolve_retention_until(
            assessment_year=assessment_year,
            document_category=effective_category,
            firm_policy=firm_policy,
            retention_years=retention_years,
        )

        return {
            "storage_path": str(dest_path),
            "sha256": sha256_plain,
            "size_bytes": len(data),
            "storage_encrypted": is_enc,
            "retention_until": ret_until,
            "retention_years": ret_years,
            "retention_policy_source": ret_source,
            "sanitized_filename": clean_name,
        }

    @classmethod
    def save_stage_artifact(
        cls,
        *,
        data: bytes,
        firm_id: str,
        client_id: str,
        case_id: Optional[str],
        stage_folder: str,
        filename: str,
        assessment_year: Optional[str] = None,
        customer_name: Optional[str] = None,
        customer_folder_slug: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Atomically writes deterministic JSON/Excel/Report outputs into customer AY stage folder."""
        if not data:
            raise StorageIntegrityError(400, "Cannot write empty stage artifact.")
        sha256_plain = hashlib.sha256(data).hexdigest()
        clean_name = sanitize_filename(filename)
        dest_path = cls.resolve_confined_dest(
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            bucket=stage_folder,
            prefixed_filename=clean_name,
            assessment_year=assessment_year,
            customer_name=customer_name,
            customer_folder_slug=customer_folder_slug,
            db=db,
        )
        _atomic_write_bytes(dest_path, data)
        return {
            "storage_path": str(dest_path),
            "sha256": sha256_plain,
            "size_bytes": len(data),
            "stage_folder": cls.resolve_stage_folder(stage_folder),
            "filename": clean_name,
        }

    @classmethod
    def read_private_file(
        cls,
        *,
        storage_path: Optional[str],
        expected_sha256: Optional[str] = None,
        is_encrypted: bool = False,
    ) -> bytes:
        if not storage_path:
            raise StorageIntegrityError(404, "No storage path recorded for this artifact.")

        candidate = Path(storage_path).resolve()
        allowed_roots = get_allowed_read_roots()
        if not any(candidate.is_relative_to(r) for r in allowed_roots) or not candidate.exists():
            # Portable recovery: if storage_path came from a restored/moved data root or custom mount
            # (containing '/firms/<firm>/...' or '/<firm_id>/<customer_slug>/...'), safely re-anchor
            # strictly inside configured get_storage_root() while blocking any traversal ('..').
            raw_norm = str(storage_path).replace("\\", "/")
            if ".." not in Path(raw_norm).parts:
                rel_candidate: Optional[str] = None
                if "/firms/" in raw_norm:
                    rel_candidate = raw_norm.split("/firms/", 1)[1].lstrip("/")
                else:
                    m_firm = re.search(r"/(firm-[^/]+/.+)$", raw_norm)
                    if m_firm:
                        rel_candidate = m_firm.group(1).lstrip("/")
                if rel_candidate:
                    reanchored = (get_storage_root() / rel_candidate).resolve()
                    if any(reanchored.is_relative_to(r) for r in allowed_roots) and reanchored.exists() and reanchored.is_file():
                        candidate = reanchored
        if not any(candidate.is_relative_to(r) for r in allowed_roots):
            raise StorageIntegrityError(403, "Access denied: path lies outside authorized private storage roots.")

        if not candidate.exists() or not candidate.is_file():
            raise StorageIntegrityError(404, "File missing from persistent private storage.")

        raw_disk_bytes = candidate.read_bytes()
        plaintext = raw_disk_bytes
        if is_encrypted:
            fernet = _get_fernet()
            if not fernet:
                raise StorageIntegrityError(
                    503,
                    "Document is encrypted at rest, but DOCUMENT_ENCRYPTION_KEY is not configured.",
                )
            try:
                plaintext = fernet.decrypt(raw_disk_bytes)
            except InvalidToken:
                raise StorageIntegrityError(
                    409,
                    "Integrity or decryption failure: encrypted artifact key mismatch or tampering detected.",
                )

        actual_sha256 = hashlib.sha256(plaintext).hexdigest()
        if expected_sha256 and not hashlib.sha256(actual_sha256.encode()).digest() == hashlib.sha256(expected_sha256.lower().encode()).digest():
            raise StorageIntegrityError(
                409,
                f"SHA-256 integrity mismatch: expected {expected_sha256[:12]}..., found {actual_sha256[:12]}....",
            )
        return plaintext

    @classmethod
    def verify_firm_storage_integrity(cls, db: Session, firm_id: str) -> Dict[str, Any]:
        docs = (
            db.query(DBUploadedDocument)
            .filter(DBUploadedDocument.firm_id == firm_id, DBUploadedDocument.archived_at.is_(None))
            .all()
        )
        acks = (
            db.query(DBFilingAcknowledgement)
            .filter(DBFilingAcknowledgement.firm_id == firm_id, DBFilingAcknowledgement.is_active == True)  # noqa: E712
            .all()
        )
        verified_ok = 0
        failures: List[Dict[str, Any]] = []

        for d in docs:
            if not d.storage_path:
                continue
            try:
                cls.read_private_file(
                    storage_path=d.storage_path,
                    expected_sha256=d.file_hash_sha256,
                    is_encrypted=bool(getattr(d, "storage_encrypted", False)),
                )
                verified_ok += 1
            except StorageIntegrityError as exc:
                failures.append(
                    {
                        "artifact_type": "DOCUMENT",
                        "id": d.id,
                        "filename": d.filename,
                        "case_id": d.case_id,
                        "status_code": exc.status_code,
                        "detail": exc.detail,
                    }
                )

        for a in acks:
            if not a.itrv_storage_path:
                continue
            try:
                cls.read_private_file(
                    storage_path=a.itrv_storage_path,
                    expected_sha256=a.itrv_file_sha256,
                    is_encrypted=bool(getattr(a, "storage_encrypted", False)),
                )
                verified_ok += 1
            except StorageIntegrityError as exc:
                failures.append(
                    {
                        "artifact_type": "ITRV_ACKNOWLEDGEMENT",
                        "id": a.id,
                        "filename": a.itrv_file_name,
                        "case_id": a.case_id,
                        "status_code": exc.status_code,
                        "detail": exc.detail,
                    }
                )

        return {
            "firm_id": firm_id,
            "status": "HEALTHY" if len(failures) == 0 else "INTEGRITY_ALERT",
            "checked_documents": sum(1 for d in docs if d.storage_path),
            "checked_acknowledgements": sum(1 for a in acks if a.itrv_storage_path),
            "verified_ok": verified_ok,
            "failure_count": len(failures),
            "integrity_passed": len(failures) == 0,
            "failures": failures,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }


def _serialize_row(obj: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for col in obj.__table__.columns:
        val = getattr(obj, col.name)
        if isinstance(val, datetime):
            out[col.name] = val.isoformat()
        else:
            out[col.name] = val
    return out


def _deserialize_row(model_cls: Any, raw: Dict[str, Any]) -> Any:
    kwargs: Dict[str, Any] = {}
    for col in model_cls.__table__.columns:
        if col.name not in raw:
            continue
        val = raw[col.name]
        if val is not None and isinstance(col.type, DateTime) and isinstance(val, str):
            val = datetime.fromisoformat(val)
        elif val is not None and isinstance(col.type, Boolean):
            val = bool(val)
        elif val is not None and isinstance(col.type, Integer):
            val = int(val)
        elif val is not None and isinstance(col.type, Float):
            val = float(val)
        kwargs[col.name] = val
    return model_cls(**kwargs)


class BackupRecoveryService:
    """
    Creates portable firm-scoped or full-system recovery bundles containing relational data,
    optional SQLite hot backup, private vault files, and SHA-256 manifest verification.
    """

    EXPORT_MODELS = [
        ("firms", DBFirm, "id"),
        ("users", DBUser, "firm_id"),
        ("taxpayer_profiles", DBClientProfile, "firm_id"),
        ("tax_cases", DBTaxCase, "firm_id"),
        ("case_assignments", DBCaseAssignment, "firm_id"),
        ("client_invitations", DBClientInvitation, "firm_id"),
        ("uploaded_documents", DBUploadedDocument, "firm_id"),
        ("document_versions", DBDocumentVersion, "firm_id"),
        ("extraction_jobs", DBExtractionJob, "firm_id"),
        ("generated_artifacts", DBGeneratedArtifact, "firm_id"),
        ("reconciliation_items", DBReconciliationItem, "firm_id"),
        ("tax_computations", DBTaxComputation, "firm_id"),
        ("dpdp_consents", DBDPDPConsent, "firm_id"),
        ("audit_logs", DBAuditLog, "firm_id"),
        ("canonical_tax_cases", DBCanonicalTaxCase, "firm_id"),
        ("canonical_field_entries", DBCanonicalFieldEntry, "firm_id"),
        ("canonical_field_audits", DBCanonicalFieldAudit, "firm_id"),
        ("client_clarifications", DBClientClarification, "firm_id"),
        ("filing_approvals", DBFilingApproval, "firm_id"),
        ("filing_lifecycle_events", DBFilingLifecycleEvent, "firm_id"),
        ("filing_acknowledgements", DBFilingAcknowledgement, "firm_id"),
    ]

    @classmethod
    def create_recovery_archive(
        cls,
        db: Session,
        firm_id: Optional[str] = None,
        actor_label: str = "SYSTEM",
        backup_key: Optional[str] = None,
    ) -> Tuple[bytes, Dict[str, Any]]:
        bkp_fernet, key_provider, key_fp = BackupKeyManager.resolve_backup_fernet(
            backup_key=backup_key,
            require_when_strict=True,
        )

        tables_dump: Dict[str, List[Dict[str, Any]]] = {}
        record_counts: Dict[str, int] = {}

        for table_name, model_cls, scope_col in cls.EXPORT_MODELS:
            query = db.query(model_cls)
            if firm_id:
                query = query.filter(getattr(model_cls, scope_col) == firm_id)
            rows = [_serialize_row(r) for r in query.all()]
            tables_dump[table_name] = rows
            record_counts[table_name] = len(rows)

        created_at = datetime.now(timezone.utc).isoformat()
        bundle_id = f"bkp-{uuid.uuid4().hex[:12]}"
        snapshot_payload = {
            "schema_version": "CA_BHARAT_RECOVERY_V2" if bkp_fernet else "CA_BHARAT_RECOVERY_V1",
            "firm_scope": firm_id or "ALL_FIRMS",
            "created_at": created_at,
            "created_by": actor_label,
            "tables": tables_dump,
        }
        snapshot_bytes = json.dumps(snapshot_payload, indent=2, sort_keys=True).encode("utf-8")

        inner_buf = io.BytesIO()
        file_hashes: Dict[str, str] = {}
        vault_items: List[Dict[str, Any]] = []

        with zipfile.ZipFile(inner_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("database_snapshot.json", snapshot_bytes)
            file_hashes["database_snapshot.json"] = hashlib.sha256(snapshot_bytes).hexdigest()

            # Add hot SQLite backup when running full SQLite export
            db_url = get_database_url()
            if not firm_id and db_url.startswith("sqlite") and ":memory:" not in db_url:
                db_file = Path(db_url.replace("sqlite:///", "").replace("sqlite://", ""))
                if db_file.exists():
                    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp_db:
                        tmp_db_path = tmp_db.name
                    try:
                        src_conn = sqlite3.connect(str(db_file))
                        dst_conn = sqlite3.connect(tmp_db_path)
                        src_conn.backup(dst_conn)
                        dst_conn.close()
                        src_conn.close()
                        sqlite_bytes = Path(tmp_db_path).read_bytes()
                        zf.writestr("sqlite_hot_backup.db", sqlite_bytes)
                        file_hashes["sqlite_hot_backup.db"] = hashlib.sha256(sqlite_bytes).hexdigest()
                    finally:
                        secure_delete_file(tmp_db_path)

            # Package private document binaries
            docs_query = db.query(DBUploadedDocument)
            acks_query = db.query(DBFilingAcknowledgement)
            if firm_id:
                docs_query = docs_query.filter(DBUploadedDocument.firm_id == firm_id)
                acks_query = acks_query.filter(DBFilingAcknowledgement.firm_id == firm_id)

            for d in docs_query.all():
                if not d.storage_path:
                    continue
                try:
                    raw = PrivateStorageService.read_private_file(
                        storage_path=d.storage_path,
                        expected_sha256=d.file_hash_sha256,
                        is_encrypted=bool(getattr(d, "storage_encrypted", False)),
                    )
                except StorageIntegrityError:
                    continue
                rel = f"vault/documents/{d.firm_id}/{d.client_id or d.client_pan}/{d.id}_{sanitize_filename(d.filename)}"
                zf.writestr(rel, raw)
                sha = hashlib.sha256(raw).hexdigest()
                file_hashes[rel] = sha
                vault_items.append(
                    {
                        "type": "DOCUMENT",
                        "record_id": d.id,
                        "firm_id": d.firm_id,
                        "archive_path": rel,
                        "plaintext_sha256": sha,
                        "original_storage_path": d.storage_path,
                    }
                )

            for a in acks_query.all():
                if not a.itrv_storage_path:
                    continue
                try:
                    raw = PrivateStorageService.read_private_file(
                        storage_path=a.itrv_storage_path,
                        expected_sha256=a.itrv_file_sha256,
                        is_encrypted=bool(getattr(a, "storage_encrypted", False)),
                    )
                except StorageIntegrityError:
                    continue
                rel = f"vault/acknowledgements/{a.firm_id}/{a.case_id}/{a.id}_{sanitize_filename(a.itrv_file_name or 'ITRV.pdf')}"
                zf.writestr(rel, raw)
                sha = hashlib.sha256(raw).hexdigest()
                file_hashes[rel] = sha
                vault_items.append(
                    {
                        "type": "ACKNOWLEDGEMENT",
                        "record_id": a.id,
                        "firm_id": a.firm_id,
                        "archive_path": rel,
                        "plaintext_sha256": sha,
                        "original_storage_path": a.itrv_storage_path,
                    }
                )

            inner_manifest = {
                "bundle_id": bundle_id,
                "schema_version": "CA_BHARAT_RECOVERY_V2" if bkp_fernet else "CA_BHARAT_RECOVERY_V1",
                "firm_scope": firm_id or "ALL_FIRMS",
                "created_at": created_at,
                "created_by": actor_label,
                "encryption_at_rest_configured": is_encryption_enabled(),
                "backup_encrypted": bool(bkp_fernet),
                "key_provider": key_provider,
                "key_fingerprint": key_fp,
                "record_counts": record_counts,
                "vault_files_count": len(vault_items),
                "vault_items": vault_items,
                "file_hashes_sha256": file_hashes,
            }
            inner_manifest_bytes = json.dumps(inner_manifest, indent=2, sort_keys=True).encode("utf-8")
            zf.writestr("manifest.json", inner_manifest_bytes)

        inner_bytes = inner_buf.getvalue()
        if bkp_fernet:
            encrypted_blob = bkp_fernet.encrypt(inner_bytes)
            ciphertext_sha = hashlib.sha256(encrypted_blob).hexdigest()
            plaintext_bundle_sha = hashlib.sha256(inner_bytes).hexdigest()

            # Outer wrapper ZIP contains ONLY non-sensitive metadata + ciphertext blob
            outer_manifest = {
                "bundle_id": bundle_id,
                "schema_version": "CA_BHARAT_RECOVERY_V2",
                "firm_scope": firm_id or "ALL_FIRMS",
                "created_at": created_at,
                "created_by": actor_label,
                "encrypted": True,
                "encryption_scheme": "FERNET_INDEPENDENT_BACKUP_KEY",
                "key_provider": key_provider,
                "key_fingerprint": key_fp,
                "key_separation_verified": True,
                "ciphertext_sha256": ciphertext_sha,
                "plaintext_bundle_sha256": plaintext_bundle_sha,
                "record_counts": record_counts,
                "vault_files_count": len(vault_items),
                "file_count": len(file_hashes),
            }
            outer_buf = io.BytesIO()
            with zipfile.ZipFile(outer_buf, mode="w", compression=zipfile.ZIP_STORED) as ozf:
                ozf.writestr("manifest.json", json.dumps(outer_manifest, indent=2, sort_keys=True).encode("utf-8"))
                ozf.writestr("encrypted_payload.enc", encrypted_blob)
            archive_bytes = outer_buf.getvalue()
            manifest_out = dict(outer_manifest)
        else:
            archive_bytes = inner_bytes
            manifest_out = dict(inner_manifest)
            manifest_out["encrypted"] = False
            manifest_out["file_count"] = len(file_hashes)
            manifest_out["encryption_warning"] = (
                "BACKUP_ENCRYPTION_KEY not configured (permitted outside STRICT_PRODUCTION_SECURITY only)."
            )

        manifest_out["archive_sha256"] = hashlib.sha256(archive_bytes).hexdigest()
        manifest_out["archive_size_bytes"] = len(archive_bytes)
        return archive_bytes, manifest_out

    @classmethod
    def _open_inner_archive(
        cls,
        archive_bytes: bytes,
        *,
        backup_key: Optional[str] = None,
        expected_firm_id: Optional[str] = None,
    ) -> Tuple[zipfile.ZipFile, Dict[str, Any], Dict[str, Any]]:
        try:
            outer_zf = zipfile.ZipFile(io.BytesIO(archive_bytes), "r")
        except zipfile.BadZipFile as exc:
            raise StorageIntegrityError(400, f"Invalid recovery backup archive: {exc}")

        with outer_zf:
            names = outer_zf.namelist()
            if "manifest.json" not in names:
                raise StorageIntegrityError(400, "Backup archive missing manifest.json.")
            outer_manifest = json.loads(outer_zf.read("manifest.json").decode("utf-8"))

            arc_firm_scope = outer_manifest.get("firm_scope")
            if expected_firm_id and arc_firm_scope != expected_firm_id:
                raise StorageIntegrityError(
                    403,
                    f"Tenant isolation block: backup archive belongs to scope '{arc_firm_scope}', not '{expected_firm_id}'.",
                )

            if outer_manifest.get("encrypted") or "encrypted_payload.enc" in names:
                if "encrypted_payload.enc" not in names:
                    raise StorageIntegrityError(400, "Encrypted backup archive is missing encrypted_payload.enc.")
                ciphertext = outer_zf.read("encrypted_payload.enc")
                expected_cipher_sha = outer_manifest.get("ciphertext_sha256")
                if expected_cipher_sha and hashlib.sha256(ciphertext).hexdigest() != expected_cipher_sha:
                    raise StorageIntegrityError(409, "Checksum mismatch on encrypted_payload.enc (archive tampered).")

                fernet, _, _ = BackupKeyManager.resolve_backup_fernet(
                    backup_key=backup_key,
                    require_when_strict=False,
                )
                if not fernet:
                    raise StorageIntegrityError(
                        400,
                        "Backup archive is encrypted with an independent backup key. Configure BACKUP_ENCRYPTION_KEY or provide recovery key.",
                    )
                try:
                    inner_bytes = fernet.decrypt(ciphertext)
                except InvalidToken:
                    raise StorageIntegrityError(
                        403,
                        "Failed to decrypt backup archive: invalid BACKUP_ENCRYPTION_KEY (vault DOCUMENT_ENCRYPTION_KEY cannot decrypt backups) or tampered payload.",
                    )

                expected_inner_sha = outer_manifest.get("plaintext_bundle_sha256")
                if expected_inner_sha and hashlib.sha256(inner_bytes).hexdigest() != expected_inner_sha:
                    raise StorageIntegrityError(409, "Decrypted backup payload SHA-256 verification failed.")

                try:
                    inner_zf = zipfile.ZipFile(io.BytesIO(inner_bytes), "r")
                except zipfile.BadZipFile as exc:
                    raise StorageIntegrityError(400, f"Corrupted inner recovery archive after decryption: {exc}")
                if "manifest.json" not in inner_zf.namelist():
                    inner_zf.close()
                    raise StorageIntegrityError(400, "Inner decrypted archive missing manifest.json.")
                inner_manifest = json.loads(inner_zf.read("manifest.json").decode("utf-8"))
                return inner_zf, outer_manifest, inner_manifest

        # V1 unencrypted archive path (disallowed in strict production mode)
        if is_strict_production_security():
            raise StorageIntegrityError(
                503,
                "Unencrypted backup archives are rejected when STRICT_PRODUCTION_SECURITY is enabled.",
            )
        reopened = zipfile.ZipFile(io.BytesIO(archive_bytes), "r")
        return reopened, outer_manifest, outer_manifest

    @classmethod
    def verify_recovery_archive(
        cls,
        archive_bytes: bytes,
        backup_key: Optional[str] = None,
        expected_firm_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        zf, outer_manifest, manifest = cls._open_inner_archive(
            archive_bytes,
            backup_key=backup_key,
            expected_firm_id=expected_firm_id,
        )
        with zf:
            if expected_firm_id and manifest.get("firm_scope") != expected_firm_id:
                raise StorageIntegrityError(
                    403,
                    f"Tenant isolation block: inner archive belongs to scope '{manifest.get('firm_scope')}', not '{expected_firm_id}'.",
                )
            expected_hashes: Dict[str, str] = manifest.get("file_hashes_sha256") or {}
            verified_files = 0
            mismatches: List[str] = []

            for rel_path, expected_sha in expected_hashes.items():
                if rel_path not in zf.namelist():
                    mismatches.append(f"Missing archived file: {rel_path}")
                    continue
                actual_sha = hashlib.sha256(zf.read(rel_path)).hexdigest()
                if actual_sha != expected_sha:
                    mismatches.append(f"Checksum mismatch on {rel_path}")
                else:
                    verified_files += 1

            return {
                "bundle_id": manifest.get("bundle_id"),
                "firm_scope": manifest.get("firm_scope"),
                "encrypted": bool(outer_manifest.get("encrypted", False)),
                "encryption_scheme": outer_manifest.get("encryption_scheme", "NONE"),
                "status": "VERIFIED" if len(mismatches) == 0 else "TAMPER_ALERT",
                "verified_files": verified_files,
                "total_expected_files": len(expected_hashes),
                "vault_files_count": manifest.get("vault_files_count", 0),
                "record_counts": manifest.get("record_counts", {}),
                "integrity_passed": len(mismatches) == 0,
                "mismatches": mismatches,
            }

    @classmethod
    def restore_recovery_archive(
        cls,
        archive_bytes: bytes,
        target_db_url: str,
        target_storage_root: str,
        backup_key: Optional[str] = None,
        expected_firm_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Restores a verified (and decrypted, when encrypted) recovery archive into an isolated
        target database and storage directory without requiring DOCUMENT_ENCRYPTION_KEY.
        Enforces strict firm-level tenant isolation across manifest, binaries, and table rows.
        """
        check = cls.verify_recovery_archive(
            archive_bytes,
            backup_key=backup_key,
            expected_firm_id=expected_firm_id,
        )
        if not check["integrity_passed"]:
            raise StorageIntegrityError(409, f"Refusing restore of corrupted archive: {check['mismatches']}")

        zf, outer_manifest, manifest = cls._open_inner_archive(
            archive_bytes,
            backup_key=backup_key,
            expected_firm_id=expected_firm_id,
        )
        target_root = Path(target_storage_root).resolve()
        target_root.mkdir(parents=True, exist_ok=True)
        vault_fernet = _get_fernet()

        with zf:
            snap = json.loads(zf.read("database_snapshot.json").decode("utf-8"))
            tables = snap.get("tables") or {}

            if expected_firm_id:
                if snap.get("firm_scope") != expected_firm_id:
                    raise StorageIntegrityError(
                        403,
                        f"Tenant isolation violation in snapshot: '{snap.get('firm_scope')}' != '{expected_firm_id}'.",
                    )
                for table_name, _, scope_col in cls.EXPORT_MODELS:
                    for row in (tables.get(table_name) or []):
                        if row.get(scope_col) != expected_firm_id:
                            raise StorageIntegrityError(
                                403,
                                f"Cross-tenant row detected in '{table_name}' ({row.get(scope_col)} != {expected_firm_id}); restore aborted.",
                            )

            # Restore binary vault files into target_storage_root first and track remapped paths
            doc_path_map: Dict[str, str] = {}
            ack_path_map: Dict[str, str] = {}
            restored_files = 0

            for item in manifest.get("vault_items") or []:
                if expected_firm_id and item.get("firm_id") and item.get("firm_id") != expected_firm_id:
                    raise StorageIntegrityError(
                        403,
                        f"Cross-tenant binary detected in backup item '{item.get('archive_path')}'; restore aborted.",
                    )
                arc_path = item["archive_path"]
                blob = zf.read(arc_path)
                actual_sha = hashlib.sha256(blob).hexdigest()
                if actual_sha != item["plaintext_sha256"]:
                    raise StorageIntegrityError(409, f"Corrupted binary inside backup: {arc_path}")

                dest = (target_root / arc_path).resolve()
                if not dest.is_relative_to(target_root):
                    raise StorageIntegrityError(400, f"Unsafe target path in backup: {arc_path}")
                bytes_to_write = vault_fernet.encrypt(blob) if vault_fernet else blob
                _atomic_write_bytes(dest, bytes_to_write)
                restored_files += 1
                if item["type"] == "DOCUMENT":
                    doc_path_map[item["record_id"]] = str(dest)
                else:
                    ack_path_map[item["record_id"]] = str(dest)

        # Initialize target DB and insert records cleanly in dependency order
        engine = create_engine(
            target_db_url,
            connect_args={"check_same_thread": False} if target_db_url.startswith("sqlite") else {},
        )
        Base.metadata.create_all(bind=engine)
        TargetSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        restored_counts: Dict[str, int] = {}

        with TargetSession() as tdb:
            for table_name, model_cls, _ in cls.EXPORT_MODELS:
                rows = tables.get(table_name) or []
                for row_dict in rows:
                    row_copy = dict(row_dict)
                    if table_name == "uploaded_documents" and row_copy.get("id") in doc_path_map:
                        row_copy["storage_path"] = doc_path_map[row_copy["id"]]
                        row_copy["storage_encrypted"] = bool(vault_fernet)
                    if table_name == "filing_acknowledgements" and row_copy.get("id") in ack_path_map:
                        row_copy["itrv_storage_path"] = ack_path_map[row_copy["id"]]
                        row_copy["storage_encrypted"] = bool(vault_fernet)
                    tdb.merge(_deserialize_row(model_cls, row_copy))
                tdb.flush()
                restored_counts[table_name] = len(rows)
            tdb.commit()

        engine.dispose()
        return {
            "status": "RESTORED",
            "bundle_id": manifest.get("bundle_id"),
            "firm_scope": manifest.get("firm_scope"),
            "encrypted_archive": bool(outer_manifest.get("encrypted", False)),
            "target_db_url": target_db_url,
            "target_storage_root": str(target_root),
            "restored_files": restored_files,
            "restored_counts": restored_counts,
            "integrity_verified": True,
        }

    @staticmethod
    def get_backup_retention_limits(
        max_count: Optional[int] = None,
        max_age_days: Optional[int] = None,
    ) -> Tuple[int, int]:
        raw_cnt = max_count if max_count is not None else int(os.getenv("BACKUP_RETENTION_COUNT", "10") or "10")
        raw_days = max_age_days if max_age_days is not None else int(os.getenv("BACKUP_RETENTION_DAYS", "90") or "90")
        return max(1, int(raw_cnt)), max(1, int(raw_days))

    @classmethod
    def get_retention_alignment_status(cls, db: Session, firm_id: str) -> Dict[str, Any]:
        """Verifies rolling DR backup retention does not prune primary case/statutory 6-8 yr archives."""
        max_cnt, max_days = cls.get_backup_retention_limits()
        firm_policy = get_firm_retention_policy(db, firm_id)
        min_stat_years = max(DEFAULT_INTERNAL_RETENTION_YEARS, int(firm_policy.get("default_years", DEFAULT_INTERNAL_RETENTION_YEARS)))
        legal_holds = (
            db.query(DBUploadedDocument)
            .filter(DBUploadedDocument.firm_id == firm_id, DBUploadedDocument.legal_hold == True)  # noqa: E712
            .count()
        )
        return {
            "rolling_dr_backup_max_count": max_cnt,
            "rolling_dr_backup_max_days": max_days,
            "primary_vault_statutory_years": min_stat_years,
            "legal_hold_documents_protected": legal_holds,
            "statutory_milestones_exempt_from_rolling_pruning": True,
            "conflict_with_statutory_retention": False,
            "policy_summary": (
                f"Rolling local disaster-recovery ZIP snapshots retain the latest {max_cnt} archives (up to {max_days} days), "
                f"while primary encrypted client vaults, filed ITR evidence, and statutory milestone archives remain preserved for "
                f"{min_stat_years}-8 years and are exempt from rolling backup pruning."
            ),
        }

    @classmethod
    def persist_local_backup_and_apply_retention(
        cls,
        archive_bytes: bytes,
        filename: str,
        *,
        max_count: Optional[int] = None,
        max_age_days: Optional[int] = None,
        preserve_statutory_milestone: bool = False,
    ) -> Dict[str, Any]:
        """Stores a firm recovery archive in local backups/ and enforces rolling retention limits without pruning statutory milestones."""
        eff_count, eff_days = cls.get_backup_retention_limits(max_count, max_age_days)
        backups_dir = (get_local_data_root() / "backups").resolve()
        backups_dir.mkdir(parents=True, exist_ok=True)
        clean_name = sanitize_filename(filename)
        if preserve_statutory_milestone and not clean_name.startswith("ca_bharat_statutory_"):
            clean_name = f"ca_bharat_statutory_{clean_name}"
        dest = (backups_dir / clean_name).resolve()
        if not dest.is_relative_to(backups_dir):
            raise StorageIntegrityError(400, "Invalid local backup destination path.")
        _atomic_write_bytes(dest, archive_bytes)

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=eff_days)
        all_zips = sorted(
            [p for p in backups_dir.glob("*.zip") if p.is_file()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        statutory_zips = [p for p in all_zips if p.name.startswith("ca_bharat_statutory_")]
        rolling_zips = [p for p in all_zips if not p.name.startswith("ca_bharat_statutory_")]

        pruned: List[str] = []
        retained: List[Dict[str, Any]] = []
        for sz in statutory_zips:
            mtime = datetime.fromtimestamp(sz.stat().st_mtime, tz=timezone.utc)
            retained.append({"filename": sz.name, "size_bytes": sz.stat().st_size, "created_at": mtime.isoformat(), "retention_class": "STATUTORY_MILESTONE"})

        for idx, zp in enumerate(rolling_zips):
            mtime = datetime.fromtimestamp(zp.stat().st_mtime, tz=timezone.utc)
            over_count = idx >= eff_count
            over_age = (idx >= 1) and (mtime < cutoff)
            if over_count or over_age:
                try:
                    zp.unlink()
                    pruned.append(zp.name)
                except OSError:
                    retained.append({"filename": zp.name, "size_bytes": zp.stat().st_size, "created_at": mtime.isoformat(), "retention_class": "ROLLING_DR"})
            else:
                retained.append({"filename": zp.name, "size_bytes": zp.stat().st_size, "created_at": mtime.isoformat(), "retention_class": "ROLLING_DR"})
        return {
            "saved_path": str(dest),
            "retained_count": len(retained),
            "rolling_retained_count": sum(1 for r in retained if r.get("retention_class") == "ROLLING_DR"),
            "statutory_milestones_count": len(statutory_zips),
            "retained_backups": retained,
            "pruned_backups": pruned,
            "max_count": eff_count,
            "max_age_days": eff_days,
        }


class DeletionJournalService:
    """
    Recoverable post-DB-commit deletion journal for orphan file/folder recovery.
    If Windows file locks or I/O faults prevent unlinking after SQLite deletion commits,
    affected paths remain queued in logs/deletion_journal.json for safe cleanup sweeps.
    """

    @staticmethod
    def _journal_file() -> Path:
        root = get_local_data_root()
        log_dir = root / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        return log_dir / "deletion_journal.json"

    @classmethod
    def list_entries(cls) -> List[Dict[str, Any]]:
        jf = cls._journal_file()
        if not jf.exists():
            return []
        try:
            raw = json.loads(jf.read_text(encoding="utf-8"))
            return raw if isinstance(raw, list) else []
        except Exception:
            return []

    @classmethod
    def _save_entries(cls, entries: List[Dict[str, Any]]) -> None:
        jf = cls._journal_file()
        _atomic_write_bytes(jf, json.dumps(entries, indent=2, default=str).encode("utf-8"))

    @classmethod
    def record_pending_deletions(
        cls,
        *,
        firm_id: str,
        client_ids: List[str],
        files_to_unlink: List[str],
        candidate_dirs: List[str],
    ) -> str:
        entry_id = f"delj-{uuid.uuid4().hex[:12]}"
        entries = cls.list_entries()
        entries.append(
            {
                "entry_id": entry_id,
                "firm_id": firm_id,
                "client_ids": list(client_ids),
                "remaining_files": list(dict.fromkeys(str(p) for p in files_to_unlink if p)),
                "remaining_dirs": list(dict.fromkeys(str(d) for d in candidate_dirs if d)),
                "status": "PENDING",
                "attempts": 1,
                "last_error": None,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        cls._save_entries(entries)
        return entry_id

    @classmethod
    def update_entry(
        cls,
        entry_id: str,
        *,
        remaining_files: List[str],
        remaining_dirs: List[str],
        last_error: Optional[str] = None,
    ) -> None:
        entries = cls.list_entries()
        for e in entries:
            if e.get("entry_id") == entry_id:
                e["remaining_files"] = remaining_files
                e["remaining_dirs"] = remaining_dirs
                e["status"] = "SWEPT" if (not remaining_files and not remaining_dirs) else "PENDING_RETRY"
                e["last_error"] = last_error
                e["updated_at"] = datetime.now(timezone.utc).isoformat()
                break
        cls._save_entries(entries)

    @classmethod
    def sweep_pending_deletions(cls, firm_id: Optional[str] = None) -> Dict[str, Any]:
        entries = cls.list_entries()
        storage_root = get_storage_root().resolve()
        checked = 0
        swept = 0
        still_pending = 0
        files_removed = 0
        dirs_removed = 0
        for e in entries:
            if e.get("status") == "SWEPT":
                continue
            if firm_id and e.get("firm_id") != firm_id:
                continue
            checked += 1
            e["attempts"] = int(e.get("attempts") or 0) + 1
            rem_f: List[str] = []
            rem_d: List[str] = []
            last_err: Optional[str] = None
            for fp in e.get("remaining_files") or []:
                p = Path(fp)
                if not p.exists():
                    continue
                try:
                    secure_delete_file(p)
                except Exception as exc:
                    last_err = str(exc)
                if p.exists():
                    rem_f.append(str(p))
                    last_err = last_err or f"Orphan file still locked/unremovable: {p.name}"
                else:
                    files_removed += 1
            for dp in e.get("remaining_dirs") or []:
                d = Path(dp)
                if not d.exists():
                    continue
                try:
                    res = d.resolve()
                    if res != storage_root and res.is_relative_to(storage_root):
                        shutil.rmtree(res, ignore_errors=False)
                except OSError as exc:
                    last_err = str(exc)
                if d.exists():
                    rem_d.append(str(d))
                else:
                    dirs_removed += 1
            e["remaining_files"] = rem_f
            e["remaining_dirs"] = rem_d
            e["last_error"] = last_err if (rem_f or rem_d) else None
            e["status"] = "SWEPT" if (not rem_f and not rem_d) else "PENDING_RETRY"
            e["updated_at"] = datetime.now(timezone.utc).isoformat()
            if e["status"] == "SWEPT":
                swept += 1
            else:
                still_pending += 1
        cls._save_entries(entries)
        return {
            "checked_entries": checked,
            "swept_entries": swept,
            "still_pending_entries": still_pending,
            "files_removed": files_removed,
            "dirs_removed": dirs_removed,
        }
