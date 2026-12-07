"""
Database Repository Layer for CA Bharat AI
Encapsulates CRUD operations, relations, and transactions for Taxpayer Profiles,
Documents, Reconciliations, and Computations.
"""

from typing import List, Optional, Dict, Any
import json
import os
import uuid
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from .models import (
    DBFirm,
    DBUser,
    DBRevokedToken,
    DBTaxCase,
    DBCaseAssignment,
    DBClientInvitation,
    DBClientProfile,
    DBUploadedDocument,
    DBReconciliationItem,
    DBTaxComputation,
    DBDPDPConsent,
    DBAuditLog,
    DBGeneratedArtifact,
)

class TaxpayerRepository:
    def __init__(self, db: Session):
        self.db = db

    # --- Client Profile Operations ---
    def get_all_clients(self, firm_id: Optional[str] = None, include_demo: bool = False) -> List[DBClientProfile]:
        query = self.db.query(DBClientProfile)
        if firm_id:
            query = query.filter(DBClientProfile.firm_id == firm_id)
        if not include_demo:
            # Exclude pre-seeded Investor Demo showcase profiles (tagged with synthetic_case_key),
            # while keeping firm-onboarded test/synthetic taxpayers (synthetic_case_key IS NULL)
            # visible across page reloads and restarts.
            query = query.filter(
                (DBClientProfile.is_synthetic_demo == False)
                | (DBClientProfile.is_synthetic_demo.is_(None))
                | (DBClientProfile.synthetic_case_key.is_(None))
            )
        return query.order_by(DBClientProfile.name).all()

    def get_demo_clients(self, firm_id: Optional[str] = None) -> List[DBClientProfile]:
        query = self.db.query(DBClientProfile).filter(
            DBClientProfile.is_synthetic_demo == True,
            DBClientProfile.synthetic_case_key.isnot(None),
        )
        if firm_id:
            query = query.filter(DBClientProfile.firm_id == firm_id)
        return query.order_by(DBClientProfile.synthetic_case_key, DBClientProfile.name).all()

    def get_client_by_pan(self, pan: str, firm_id: Optional[str] = None) -> Optional[DBClientProfile]:
        query = self.db.query(DBClientProfile).filter(DBClientProfile.pan == pan.upper())
        if firm_id:
            query = query.filter(DBClientProfile.firm_id == firm_id)
        return query.first()

    def get_client_by_id(self, client_id: str, firm_id: Optional[str] = None) -> Optional[DBClientProfile]:
        query = self.db.query(DBClientProfile).filter(DBClientProfile.id == client_id)
        if firm_id:
            query = query.filter(DBClientProfile.firm_id == firm_id)
        return query.first()

    def create_or_update_client(self, client_data: Dict[str, Any]) -> DBClientProfile:
        cleaned = dict(client_data)
        pan = str(cleaned.get("pan") or "").strip().upper()
        cleaned["pan"] = pan
        firm_id = str(cleaned.get("firm_id") or "firm-sharma-01").strip()
        cleaned["firm_id"] = firm_id

        # Normalize optional empty strings & column caps for strict PostgreSQL VARCHAR constraints
        for opt_pan_key in ("tan", "karta_pan", "responsible_person_pan"):
            if opt_pan_key in cleaned:
                val = str(cleaned[opt_pan_key] or "").strip().upper()
                cleaned[opt_pan_key] = val[:10] if val else None

        cap_map = {
            "id": 64,
            "firm_id": 64,
            "name": 128,
            "legal_type": 32,
            "occupation_profile": 32,
            "residential_status": 32,
            "dob_or_doi": 32,
            "category": 128,
            "tier": 32,
            "recommended_itr": 64,
            "email": 128,
            "mobile": 20,
            "employer_or_trade_name": 128,
            "entity_reg_no": 64,
            "bank_account_no": 32,
            "bank_ifsc": 16,
            "bank_name": 64,
            "status": 32,
        }
        for col, max_len in cap_map.items():
            if col in cleaned and cleaned[col] is not None:
                val = str(cleaned[col]).strip()
                cleaned[col] = val[:max_len] if val else ("" if col in ("category", "name") else None)

        existing = self.get_client_by_pan(pan, firm_id=firm_id) or (
            self.get_client_by_id(cleaned["id"], firm_id=firm_id) if cleaned.get("id") else None
        )
        if existing:
            for k, v in cleaned.items():
                if k in ("id", "firm_id"):
                    continue
                # Preserve immutable physical directory slug/path across customer renames
                if k in ("storage_folder_slug", "storage_folder_path") and getattr(existing, k, None):
                    continue
                if hasattr(existing, k) and v is not None:
                    setattr(existing, k, v)
            existing.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(existing)
            return existing
        else:
            if not cleaned.get("id"):
                cleaned["id"] = f"cli-{uuid.uuid4().hex[:10]}"
            client = DBClientProfile(**cleaned)
            self.db.add(client)
            self.db.commit()
            self.db.refresh(client)
            return client

    def delete_client(self, pan: str) -> bool:
        client = self.get_client_by_pan(pan)
        if client:
            self.db.delete(client)
            self.db.commit()
            return True
        return False

    # --- Document Operations ---
    def get_documents_by_pan(self, pan: str, case_id: Optional[str] = None) -> List[DBUploadedDocument]:
        query = self.db.query(DBUploadedDocument).filter(DBUploadedDocument.client_pan == pan.upper())
        if case_id:
            query = query.filter((DBUploadedDocument.case_id == case_id) | (DBUploadedDocument.case_id.is_(None)))
        return query.order_by(DBUploadedDocument.uploaded_at.desc()).all()

    def get_documents_by_client_id(self, client_id: str, case_id: Optional[str] = None) -> List[DBUploadedDocument]:
        """Fetches documents using authenticated client_id without exposing PAN in URL routes."""
        query = self.db.query(DBUploadedDocument).filter(DBUploadedDocument.client_id == client_id)
        if case_id:
            query = query.filter((DBUploadedDocument.case_id == case_id) | (DBUploadedDocument.case_id.is_(None)))
        return query.order_by(DBUploadedDocument.uploaded_at.desc()).all()

    def get_document_by_id(self, doc_id: str) -> Optional[DBUploadedDocument]:
        return self.db.query(DBUploadedDocument).filter(DBUploadedDocument.id == doc_id).first()

    def find_duplicate_in_case(
        self,
        *,
        firm_id: str,
        client_id: str,
        file_hash_sha256: str,
        case_id: Optional[str] = None,
    ) -> Optional[DBUploadedDocument]:
        q = self.db.query(DBUploadedDocument).filter(
            DBUploadedDocument.firm_id == firm_id,
            DBUploadedDocument.client_id == client_id,
            DBUploadedDocument.file_hash_sha256 == file_hash_sha256,
            DBUploadedDocument.archived_at.is_(None),
        )
        if case_id:
            q = q.filter(DBUploadedDocument.case_id == case_id)
        return q.order_by(DBUploadedDocument.uploaded_at.asc()).first()

    def get_latest_category_document(
        self,
        *,
        firm_id: str,
        client_id: str,
        category: str,
        case_id: Optional[str] = None,
    ) -> Optional[DBUploadedDocument]:
        q = self.db.query(DBUploadedDocument).filter(
            DBUploadedDocument.firm_id == firm_id,
            DBUploadedDocument.client_id == client_id,
            DBUploadedDocument.category == category.upper(),
            DBUploadedDocument.archived_at.is_(None),
            DBUploadedDocument.is_duplicate == False,  # noqa: E712
        )
        if case_id:
            q = q.filter(DBUploadedDocument.case_id == case_id)
        return q.order_by(DBUploadedDocument.version_number.desc(), DBUploadedDocument.uploaded_at.desc()).first()

    def save_document(
        self,
        pan: str,
        filename: str,
        category: str,
        page_count: int = 1,
        extracted_data: Optional[Dict[str, Any]] = None,
        citations: Optional[Dict[str, Any]] = None,
        client_id: Optional[str] = None,
        case_id: Optional[str] = None,
        assessment_year: str = "AY 2025-26",
        checklist_item_ids: Optional[List[str]] = None,
        file_size_bytes: int = 0,
        file_hash_sha256: Optional[str] = None,
        file_type: str = "application/pdf",
        storage_path: Optional[str] = None,
        processing_status: str = "PARSED",
        ca_review_status: str = "PENDING_REVIEW",
        extraction_engine: str = "DETERMINISTIC_PDF",
        evidence_score: Optional[float] = None,
        firm_id: Optional[str] = None,
        storage_encrypted: bool = False,
        retention_until: Optional[datetime] = None,
        legal_hold: bool = False,
        original_filename: Optional[str] = None,
        version_number: int = 1,
        parent_document_id: Optional[str] = None,
        is_latest_version: bool = True,
        is_duplicate: bool = False,
        duplicate_of_doc_id: Optional[str] = None,
        extracted_json_path: Optional[str] = None,
    ) -> DBUploadedDocument:
        resolved_firm = firm_id
        resolved_client_id = client_id
        if not resolved_client_id or not resolved_firm:
            cli = (
                self.get_client_by_id(resolved_client_id, firm_id=resolved_firm)
                if resolved_client_id
                else self.get_client_by_pan(pan, firm_id=resolved_firm)
            )
            if cli:
                resolved_client_id = resolved_client_id or cli.id
                resolved_firm = resolved_firm or cli.firm_id
        resolved_firm = resolved_firm or "firm-sharma-01"

        if parent_document_id and is_latest_version and not is_duplicate:
            self.db.query(DBUploadedDocument).filter(
                DBUploadedDocument.firm_id == resolved_firm,
                DBUploadedDocument.client_id == resolved_client_id,
                DBUploadedDocument.category == category,
                DBUploadedDocument.case_id == case_id,
                DBUploadedDocument.is_latest_version == True,  # noqa: E712
            ).update({"is_latest_version": False})

        doc_id = f"doc-{pan.upper()}-{category.lower()}-{int(datetime.now(timezone.utc).timestamp()*1000)}-{uuid.uuid4().hex[:4]}"
        doc = DBUploadedDocument(
            id=doc_id,
            firm_id=resolved_firm,
            client_id=resolved_client_id,
            client_pan=pan.upper(),
            case_id=case_id,
            assessment_year=assessment_year,
            filename=filename,
            original_filename=original_filename or filename,
            category=category,
            checklist_item_ids_json=json.dumps(checklist_item_ids or []),
            page_count=page_count,
            status=processing_status,
            processing_status=processing_status,
            ca_review_status=ca_review_status,
            version_number=version_number,
            parent_document_id=parent_document_id,
            is_latest_version=is_latest_version,
            is_duplicate=is_duplicate,
            duplicate_of_doc_id=duplicate_of_doc_id,
            file_hash_sha256=file_hash_sha256,
            file_size_bytes=file_size_bytes,
            file_type=file_type,
            storage_path=storage_path,
            extracted_json_path=extracted_json_path,
            storage_encrypted=storage_encrypted,
            retention_until=retention_until or __import__("app.services.storage_service", fromlist=["default_retention_until"]).default_retention_until(assessment_year=assessment_year, document_category=category),
            legal_hold=legal_hold,
            extracted_data_json=json.dumps(extracted_data or {}),
            citations_json=json.dumps(citations or []),
            corrected_fields_json=json.dumps({}),
            extraction_engine=extraction_engine,
            evidence_score=evidence_score,
            uploaded_at=datetime.now(timezone.utc),
        )
        self.db.add(doc)
        self.db.commit()
        self.db.refresh(doc)
        return doc

    def record_document_version_and_job(
        self,
        *,
        doc: DBUploadedDocument,
        sanitized_filename: str,
        actor_label: str,
        extracted_json_path: Optional[str] = None,
        job_status: str = "COMPLETED",
        error_detail: Optional[str] = None,
        artifact_info: Optional[Dict[str, Any]] = None,
    ) -> None:
        from .models import DBDocumentVersion, DBExtractionJob, DBGeneratedArtifact, DBTaxCase
        if not doc.client_id:
            return
        client_row = self.get_client_by_id(doc.client_id)
        if not client_row:
            return

        safe_case_id = doc.case_id
        if safe_case_id:
            case_row = self.db.query(DBTaxCase).filter(DBTaxCase.id == safe_case_id).first()
            if not case_row:
                ay_clean = (doc.assessment_year or "2026-27").replace("AY ", "").strip() or "2026-27"
                self.db.add(
                    DBTaxCase(
                        id=safe_case_id,
                        firm_id=client_row.firm_id or doc.firm_id,
                        client_id=client_row.id,
                        client_pan=client_row.pan or doc.client_pan,
                        assessment_year=ay_clean,
                        selected_itr_form=client_row.recommended_itr or "ITR-1 (Sahaj)",
                        workflow_status="DOCUMENTS_PENDING",
                    )
                )
                self.db.flush()

        if doc.parent_document_id and doc.is_latest_version and not doc.is_duplicate:
            self.db.query(DBDocumentVersion).filter(
                DBDocumentVersion.firm_id == doc.firm_id,
                DBDocumentVersion.client_id == doc.client_id,
                DBDocumentVersion.case_id == safe_case_id,
                DBDocumentVersion.category == doc.category,
                DBDocumentVersion.is_latest == True,  # noqa: E712
            ).update({"is_latest": False})

        if doc.storage_path and not doc.is_duplicate:
            self.db.add(
                DBDocumentVersion(
                    id=f"ver-{uuid.uuid4().hex[:12]}",
                    firm_id=doc.firm_id,
                    client_id=doc.client_id,
                    case_id=safe_case_id,
                    document_id=doc.id,
                    parent_document_id=doc.parent_document_id,
                    version_number=doc.version_number or 1,
                    category=doc.category,
                    original_filename=doc.original_filename or doc.filename,
                    sanitized_filename=sanitized_filename,
                    file_hash_sha256=doc.file_hash_sha256 or "",
                    file_size_bytes=doc.file_size_bytes or 0,
                    storage_path=doc.storage_path,
                    is_latest=bool(doc.is_latest_version),
                    uploaded_by=actor_label,
                )
            )
        self.db.add(
            DBExtractionJob(
                id=f"job-{uuid.uuid4().hex[:12]}",
                firm_id=doc.firm_id,
                client_id=doc.client_id,
                case_id=safe_case_id,
                document_id=doc.id,
                extraction_engine=doc.extraction_engine or "DETERMINISTIC_PDF",
                status=job_status,
                evidence_score=doc.evidence_score,
                page_count=doc.page_count or 1,
                extracted_json_path=extracted_json_path,
                error_detail=error_detail,
            )
        )
        if artifact_info:
            self.db.add(
                DBGeneratedArtifact(
                    id=f"art-{uuid.uuid4().hex[:12]}",
                    firm_id=doc.firm_id,
                    client_id=doc.client_id,
                    case_id=safe_case_id,
                    source_document_id=doc.id,
                    artifact_type="EXTRACTED_JSON",
                    stage_folder=artifact_info.get("stage_folder", "02_extracted_json"),
                    filename=artifact_info["filename"],
                    storage_path=artifact_info["storage_path"],
                    sha256=artifact_info["sha256"],
                    size_bytes=artifact_info["size_bytes"],
                    version_number=doc.version_number or 1,
                    is_latest=True,
                    is_reviewed_snapshot=False,
                    review_locked=False,
                    created_by=actor_label,
                )
            )
        self.db.commit()

    def register_generated_artifact(
        self,
        *,
        firm_id: str,
        client_id: str,
        case_id: Optional[str],
        artifact_type: str,
        stage_folder: str,
        filename: str,
        storage_path: str,
        sha256: str,
        size_bytes: int,
        created_by: str,
        source_document_id: Optional[str] = None,
        is_reviewed_snapshot: bool = False,
        review_locked: bool = False,
        canonical_snapshot_version: Optional[int] = None,
        canonical_snapshot_hash: Optional[str] = None,
        allow_new_reviewed_version: bool = True,
    ) -> DBGeneratedArtifact:
        """
        Registers a persisted JSON/XLSX artifact with sequential version tracking.
        Never silently overwrites an existing reviewed/locked artifact: instead flips
        `is_latest = False` on the prior version and records a new version row.
        """
        from .models import DBGeneratedArtifact, DBTaxCase

        if case_id:
            case_row = self.db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
            if not case_row:
                cli_row = self.get_client_by_id(client_id)
                if cli_row:
                    self.db.add(
                        DBTaxCase(
                            id=case_id,
                            firm_id=cli_row.firm_id or firm_id,
                            client_id=cli_row.id,
                            client_pan=cli_row.pan,
                            assessment_year=cli_row.assessment_year if hasattr(cli_row, "assessment_year") else "2025-26",
                            selected_itr_form=cli_row.recommended_itr or "ITR-1 (Sahaj)",
                            workflow_status="DOCUMENTS_PENDING",
                        )
                    )
                    self.db.flush()
                else:
                    case_id = None

        q = self.db.query(DBGeneratedArtifact).filter(
            DBGeneratedArtifact.firm_id == firm_id,
            DBGeneratedArtifact.client_id == client_id,
            DBGeneratedArtifact.artifact_type == artifact_type,
        )
        if case_id:
            q = q.filter(DBGeneratedArtifact.case_id == case_id)
        else:
            q = q.filter(DBGeneratedArtifact.case_id.is_(None))
        if source_document_id:
            q = q.filter(DBGeneratedArtifact.source_document_id == source_document_id)
        else:
            q = q.filter(DBGeneratedArtifact.source_document_id.is_(None))

        existing_latest = (
            q.filter(DBGeneratedArtifact.is_latest == True)  # noqa: E712
            .order_by(DBGeneratedArtifact.version_number.desc(), DBGeneratedArtifact.created_at.desc())
            .first()
        )
        if existing_latest:
            if (
                existing_latest.sha256 == sha256
                and existing_latest.storage_path == storage_path
                and os.path.exists(storage_path)
            ):
                if is_reviewed_snapshot and not existing_latest.is_reviewed_snapshot:
                    existing_latest.is_reviewed_snapshot = True
                    existing_latest.review_locked = review_locked
                    self.db.commit()
                    self.db.refresh(existing_latest)
                return existing_latest
            if existing_latest.review_locked and not allow_new_reviewed_version:
                raise ValueError(
                    f"Artifact '{existing_latest.id}' is review-locked and cannot be overwritten silently."
                )

        max_ver = max((int(r.version_number or 1) for r in q.all()), default=0)
        next_ver = max_ver + 1
        supersedes_id = existing_latest.id if existing_latest else None

        if existing_latest:
            q.filter(DBGeneratedArtifact.is_latest == True).update({"is_latest": False})  # noqa: E712

        art = DBGeneratedArtifact(
            id=f"art-{uuid.uuid4().hex[:12]}",
            firm_id=firm_id,
            client_id=client_id,
            case_id=case_id,
            source_document_id=source_document_id,
            artifact_type=artifact_type,
            stage_folder=stage_folder,
            filename=filename,
            storage_path=storage_path,
            sha256=sha256,
            size_bytes=size_bytes,
            version_number=next_ver,
            is_latest=True,
            is_reviewed_snapshot=is_reviewed_snapshot,
            review_locked=review_locked,
            supersedes_artifact_id=supersedes_id,
            canonical_snapshot_version=canonical_snapshot_version,
            canonical_snapshot_hash=canonical_snapshot_hash,
            created_by=created_by,
        )
        self.db.add(art)
        self.db.commit()
        self.db.refresh(art)
        return art

    def get_generated_artifact_by_id(self, artifact_id: str) -> Optional["DBGeneratedArtifact"]:
        from .models import DBGeneratedArtifact
        return self.db.query(DBGeneratedArtifact).filter(DBGeneratedArtifact.id == artifact_id).first()

    def get_latest_generated_artifact(
        self,
        *,
        firm_id: str,
        client_id: str,
        artifact_type: str,
        case_id: Optional[str] = None,
        source_document_id: Optional[str] = None,
    ) -> Optional["DBGeneratedArtifact"]:
        from .models import DBGeneratedArtifact
        q = self.db.query(DBGeneratedArtifact).filter(
            DBGeneratedArtifact.firm_id == firm_id,
            DBGeneratedArtifact.client_id == client_id,
            DBGeneratedArtifact.artifact_type == artifact_type,
        )
        if case_id:
            q = q.filter(DBGeneratedArtifact.case_id == case_id)
        if source_document_id:
            q = q.filter(DBGeneratedArtifact.source_document_id == source_document_id)
        else:
            q = q.filter(DBGeneratedArtifact.source_document_id.is_(None))
        return (
            q.order_by(
                DBGeneratedArtifact.is_latest.desc(),
                DBGeneratedArtifact.version_number.desc(),
                DBGeneratedArtifact.created_at.desc(),
            )
            .first()
        )

    def list_generated_artifacts(
        self,
        *,
        firm_id: str,
        client_id: str,
        case_id: Optional[str] = None,
        artifact_type: Optional[str] = None,
    ) -> List["DBGeneratedArtifact"]:
        from .models import DBGeneratedArtifact
        q = self.db.query(DBGeneratedArtifact).filter(
            DBGeneratedArtifact.firm_id == firm_id,
            DBGeneratedArtifact.client_id == client_id,
        )
        if case_id:
            q = q.filter(DBGeneratedArtifact.case_id == case_id)
        if artifact_type:
            q = q.filter(DBGeneratedArtifact.artifact_type == artifact_type)
        return q.order_by(DBGeneratedArtifact.created_at.desc(), DBGeneratedArtifact.version_number.desc()).all()

    def save_document_extraction(
        self,
        doc_id: str,
        extracted_data: Dict[str, Any],
        citations: List[Dict[str, Any]],
        extraction_engine: str = "DETERMINISTIC_PDF",
        processing_status: str = "PARSED",
        evidence_score: Optional[float] = None,
        page_count: Optional[int] = None,
    ) -> Optional[DBUploadedDocument]:
        """Saves immutable parsed data and source citations to document record."""
        doc = self.get_document_by_id(doc_id)
        if doc:
            doc.extracted_data_json = json.dumps(extracted_data)
            doc.citations_json = json.dumps(citations)
            doc.extraction_engine = extraction_engine
            doc.processing_status = processing_status
            doc.status = processing_status
            doc.evidence_score = evidence_score
            if page_count is not None:
                doc.page_count = page_count
            self.db.commit()
            self.db.refresh(doc)
            return doc
        return None

    @staticmethod
    def _resolve_original_value(orig_data: Dict[str, Any], field_key: str) -> Any:
        """Resolves original extracted value from flat keys, dotted paths, or Form 16 sections."""
        if not isinstance(orig_data, dict):
            return None
        if field_key in orig_data:
            return orig_data[field_key]
        if "." in field_key:
            curr: Any = orig_data
            found = True
            for part in field_key.split("."):
                if isinstance(curr, dict) and part in curr:
                    curr = curr[part]
                elif isinstance(curr, list) and part.isdigit() and int(part) < len(curr):
                    curr = curr[int(part)]
                else:
                    found = False
                    break
            if found:
                return curr
        for section in ("part_b", "part_a"):
            sub = orig_data.get(section)
            if isinstance(sub, dict) and field_key in sub:
                return sub[field_key]
        return None

    @staticmethod
    def _find_matching_citation(citations_raw: Any, field_key: str) -> Optional[Dict[str, Any]]:
        """Locates immutable source citation corresponding to field_key when available."""
        key_leaf = field_key.split(".")[-1].lower().replace("_", " ")
        key_hints = {
            "salary_us_17_1": "17(1)",
            "perquisites_us_17_2": "17(2)",
            "profits_in_lieu_us_17_3": "17(3)",
            "hra_us_10_13a": "10(13a)",
            "lta_us_10_5": "10(5)",
            "standard_deduction_us_16ia": "16(ia)",
            "professional_tax_us_16iii": "16(iii)",
            "total_tax_deposited": "tds",
            "total_tax_deducted": "tds",
        }
        hint = key_hints.get(field_key.split(".")[-1].lower(), key_leaf)
        if isinstance(citations_raw, list):
            for c in citations_raw:
                fname = str(c.get("field_name", "")).lower()
                if hint in fname or key_leaf in fname:
                    return c
        elif isinstance(citations_raw, dict):
            leaf = field_key.split(".")[-1]
            if leaf in citations_raw:
                return {"field_name": leaf, **citations_raw[leaf]}
        return None

    def update_document_field_correction(
        self,
        doc_id: str,
        field_key: str,
        corrected_value: Any,
        reason: str,
        ca_identity: str = "Assigned Chartered Accountant",
        ca_actor_id: Optional[str] = None,
        ca_actor_role: Optional[str] = None,
    ) -> Optional[DBUploadedDocument]:
        """
        Stores CA corrected value separately with CA identity, mandatory justification, and timestamp,
        while strictly preserving the immutable original extracted value and citation.
        """
        doc = self.get_document_by_id(doc_id)
        if not doc:
            return None

        orig_data = {}
        if doc.extracted_data_json:
            try:
                orig_data = json.loads(doc.extracted_data_json)
            except Exception:
                pass

        citations_raw: Any = []
        if doc.citations_json:
            try:
                citations_raw = json.loads(doc.citations_json)
            except Exception:
                pass

        corrections = {}
        if doc.corrected_fields_json:
            try:
                corrections = json.loads(doc.corrected_fields_json)
            except Exception:
                pass

        # Preserve immutable first original value if already present in corrections
        if field_key in corrections and "original_value" in corrections[field_key]:
            orig_val = corrections[field_key]["original_value"]
        else:
            orig_val = self._resolve_original_value(orig_data, field_key)

        orig_citation = (
            corrections.get(field_key, {}).get("original_citation")
            or self._find_matching_citation(citations_raw, field_key)
        )

        now_iso = datetime.now(timezone.utc).isoformat()
        history = list(corrections.get(field_key, {}).get("correction_history", []))
        history.append({
            "corrected_value": corrected_value,
            "corrected_by": ca_identity,
            "corrected_by_id": ca_actor_id,
            "corrected_by_role": ca_actor_role,
            "correction_reason": reason,
            "corrected_at": now_iso,
        })

        corrections[field_key] = {
            "field_key": field_key,
            "original_value": orig_val,
            "corrected_value": corrected_value,
            "is_corrected": True,
            "corrected_by": ca_identity,
            "corrected_by_id": ca_actor_id,
            "corrected_by_role": ca_actor_role,
            "correction_reason": reason,
            "corrected_at": now_iso,
            "review_status": "CORRECTED",
            "original_citation": orig_citation,
            "correction_history": history,
        }

        doc.corrected_fields_json = json.dumps(corrections)
        self.db.commit()
        self.db.refresh(doc)
        return doc

    def verify_document_field(
        self,
        doc_id: str,
        field_key: str,
        ca_identity: str = "Assigned Chartered Accountant",
        ca_actor_id: Optional[str] = None,
        ca_actor_role: Optional[str] = None,
    ) -> Optional[DBUploadedDocument]:
        """Marks a field as verified by CA while preserving original extracted value and citation."""
        doc = self.get_document_by_id(doc_id)
        if not doc:
            return None

        orig_data = {}
        if doc.extracted_data_json:
            try:
                orig_data = json.loads(doc.extracted_data_json)
            except Exception:
                pass

        citations_raw: Any = []
        if doc.citations_json:
            try:
                citations_raw = json.loads(doc.citations_json)
            except Exception:
                pass

        corrections = {}
        if doc.corrected_fields_json:
            try:
                corrections = json.loads(doc.corrected_fields_json)
            except Exception:
                pass

        existing = corrections.get(field_key, {})
        if "original_value" not in existing:
            existing["original_value"] = self._resolve_original_value(orig_data, field_key)
        if "original_citation" not in existing:
            existing["original_citation"] = self._find_matching_citation(citations_raw, field_key)

        existing.update({
            "field_key": field_key,
            "review_status": "VERIFIED",
            "verified_by": ca_identity,
            "verified_by_id": ca_actor_id,
            "verified_by_role": ca_actor_role,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        })
        corrections[field_key] = existing

        doc.corrected_fields_json = json.dumps(corrections)
        self.db.commit()
        self.db.refresh(doc)
        return doc

    def update_document_status(
        self,
        doc_id: str,
        ca_review_status: str,
        review_notes: Optional[str] = None,
        waive_reason: Optional[str] = None,
    ) -> Optional[DBUploadedDocument]:
        doc = self.get_document_by_id(doc_id)
        if doc:
            doc.ca_review_status = ca_review_status
            if review_notes is not None:
                doc.review_notes = review_notes
            if waive_reason is not None:
                doc.waive_reason = waive_reason
            self.db.commit()
            self.db.refresh(doc)
            return doc
        return None

    def delete_document(self, doc_id: str) -> bool:
        from .models import DBDocumentVersion, DBExtractionJob, DBGeneratedArtifact
        doc = self.get_document_by_id(doc_id)
        if doc:
            self.db.query(DBExtractionJob).filter(DBExtractionJob.document_id == doc_id).delete(synchronize_session=False)
            self.db.query(DBDocumentVersion).filter(DBDocumentVersion.document_id == doc_id).delete(synchronize_session=False)
            self.db.query(DBGeneratedArtifact).filter(DBGeneratedArtifact.source_document_id == doc_id).delete(synchronize_session=False)
            self.db.delete(doc)
            self.db.commit()
            return True
        return False

    # --- Reconciliation Operations ---
    def get_reconciliation_items_by_pan(
        self, pan: str, case_id: Optional[str] = None, firm_id: Optional[str] = None
    ) -> List[DBReconciliationItem]:
        query = self.db.query(DBReconciliationItem).filter(
            DBReconciliationItem.client_pan == pan.upper()
        )
        if firm_id:
            query = query.filter(DBReconciliationItem.firm_id == firm_id)
        if case_id:
            query = query.filter(
                (DBReconciliationItem.case_id == case_id)
                | (DBReconciliationItem.case_id.is_(None))
            )
        return query.all()

    def get_reconciliation_items_by_client_id(
        self, client_id: str, case_id: Optional[str] = None, firm_id: Optional[str] = None
    ) -> List[DBReconciliationItem]:
        query = self.db.query(DBReconciliationItem).filter(
            DBReconciliationItem.client_id == client_id
        )
        if firm_id:
            query = query.filter(DBReconciliationItem.firm_id == firm_id)
        if case_id:
            query = query.filter(
                (DBReconciliationItem.case_id == case_id)
                | (DBReconciliationItem.case_id.is_(None))
            )
        return query.all()

    def set_reconciliation_items(self, pan: str, items: List[Dict[str, Any]], firm_id: Optional[str] = None, case_id: Optional[str] = None):
        resolved_firm = firm_id or (items[0].get("firm_id") if items else None)
        if not resolved_firm:
            cli = self.get_client_by_pan(pan)
            resolved_firm = cli.firm_id if cli else "firm-sharma-01"
        del_q = self.db.query(DBReconciliationItem).filter(
            DBReconciliationItem.client_pan == pan.upper(),
            DBReconciliationItem.firm_id == resolved_firm,
        )
        if case_id:
            del_q = del_q.filter((DBReconciliationItem.case_id == case_id) | (DBReconciliationItem.case_id.is_(None)))
        del_q.delete(synchronize_session=False)
        ts = int(datetime.now(timezone.utc).timestamp())
        for idx, item in enumerate(items):
            recon = DBReconciliationItem(
                id=item.get("id") or f"recon-{resolved_firm}-{pan.upper()}-{idx+1}-{ts}",
                firm_id=item.get("firm_id") or resolved_firm,
                client_id=item.get("client_id"),
                case_id=item.get("case_id") or case_id,
                client_pan=pan.upper(),
                row_key=item.get("row_key") or item.get("id"),
                category=item.get("category"),
                source_a=item.get("source_a", ""),
                source_b=item.get("source_b", ""),
                field_name=item.get("field_name", ""),
                amount_a=item.get("amount_a"),
                amount_b=item.get("amount_b"),
                ais_value=item.get("ais_value"),
                variance=item.get("variance", 0.0),
                status=item.get("status", "MATCH"),
                match_status=item.get("match_status"),
                notice_risk=item.get("notice_risk", "LOW"),
                statutory_rule=item.get("statutory_rule"),
                explanation=item.get("explanation"),
                resolution_action=item.get("resolution_action"),
                resolved_value=item.get("resolved_value", 0.0),
                ca_notes=item.get("ca_notes"),
                is_accepted=item.get("is_accepted", False),
                resolved_by=item.get("resolved_by"),
                resolved_at=item.get("resolved_at"),
                source_citations_json=json.dumps(item.get("source_citations", [])),
                original_values_json=json.dumps(item.get("original_extracted_values", {})),
                corrections_applied_json=json.dumps(item.get("ca_corrections_applied", [])),
            )
            self.db.add(recon)
        self.db.commit()

    def save_reconciliation_matrix(self, matrix: Any, firm_id: Optional[str] = None) -> List[DBReconciliationItem]:
        """Persists a full ReconciliationMatrix to database preserving firm, client, case IDs and citations."""
        pan_upper = matrix.client_pan.upper()
        resolved_firm = firm_id or getattr(matrix, "firm_id", None)
        if not resolved_firm and matrix.client_id:
            cli = self.get_client_by_id(matrix.client_id)
            resolved_firm = cli.firm_id if cli else None
        if not resolved_firm:
            cli = self.get_client_by_pan(pan_upper)
            resolved_firm = cli.firm_id if cli else "firm-sharma-01"

        del_q = self.db.query(DBReconciliationItem).filter(
            DBReconciliationItem.firm_id == resolved_firm,
        )
        if matrix.client_id:
            del_q = del_q.filter(DBReconciliationItem.client_id == matrix.client_id)
        else:
            del_q = del_q.filter(DBReconciliationItem.client_pan == pan_upper)
        if matrix.case_id:
            del_q = del_q.filter((DBReconciliationItem.case_id == matrix.case_id) | (DBReconciliationItem.case_id.is_(None)))
        del_q.delete(synchronize_session=False)

        saved_rows: List[DBReconciliationItem] = []
        ts = int(datetime.now(timezone.utc).timestamp() * 1000)
        for row in matrix.rows:
            status_str = "RESOLVED" if row.is_resolved else ("INFO_REQUESTED" if str(row.resolution_action or "") == "REQUEST_ADDITIONAL_INFO" else "MISMATCH")
            if row.match_status.value == "MATCHED" and row.is_resolved:
                status_str = "MATCH"
            meta_orig = dict(row.original_extracted_values or {})
            meta_orig["_recon_meta"] = {
                "source_a_label": row.source_a_label,
                "source_b_label": row.source_b_label,
                "signed_difference": row.signed_difference,
                "absolute_difference": row.absolute_difference,
                "followup_evidence_value": row.followup_evidence_value,
                "followup_doc_id": row.followup_doc_id,
                "followup_doc_name": row.followup_doc_name,
                "classification_label": row.classification_label,
            }
            item = DBReconciliationItem(
                id=f"{resolved_firm[:12]}-{pan_upper}-{row.id}-{ts}",
                firm_id=resolved_firm,
                client_id=matrix.client_id,
                case_id=matrix.case_id,
                client_pan=pan_upper,
                row_key=row.id,
                category=row.category,
                source_a=row.source_a_label or "Source A",
                source_b=row.source_b_label or "Source B",
                field_name=row.field_label,
                amount_a=row.form_16_value,
                amount_b=row.form_26as_value,
                ais_value=row.ais_value,
                variance=row.variance,
                status=status_str,
                match_status=row.match_status.value,
                notice_risk=row.notice_risk.value,
                statutory_rule=row.statutory_rule,
                explanation=row.explanation,
                resolution_action=(row.resolution_action or (row.recommended_action.value if hasattr(row.recommended_action, "value") else str(row.recommended_action))),
                resolved_value=row.resolved_value,
                ca_notes=row.ca_notes,
                is_accepted=row.is_resolved,
                resolved_by=row.resolved_by,
                resolved_at=row.resolved_at,
                source_citations_json=json.dumps(row.source_citations or []),
                original_values_json=json.dumps(meta_orig),
                corrections_applied_json=json.dumps(row.ca_corrections_applied or []),
            )
            self.db.add(item)
            saved_rows.append(item)

        self.db.commit()
        for obj in saved_rows:
            self.db.refresh(obj)
        return saved_rows

    def resolve_reconciliation_row(
        self,
        pan: str,
        row_key_or_id: str,
        action: str,
        ca_notes: str,
        resolved_by: str,
        resolved_value: Optional[float] = None,
        client_id: Optional[str] = None,
        firm_id: Optional[str] = None,
        case_id: Optional[str] = None,
    ) -> Optional[DBReconciliationItem]:
        query = self.db.query(DBReconciliationItem).filter(
            DBReconciliationItem.client_pan == pan.upper()
        )
        if firm_id:
            query = query.filter(DBReconciliationItem.firm_id == firm_id)
        if client_id:
            query = query.filter(
                (DBReconciliationItem.client_id == client_id)
                | (DBReconciliationItem.client_id.is_(None))
            )
        if case_id:
            query = query.filter(
                (DBReconciliationItem.case_id == case_id)
                | (DBReconciliationItem.case_id.is_(None))
            )
        rows = query.all()
        target = next(
            (r for r in rows if r.row_key == row_key_or_id or r.id == row_key_or_id),
            None,
        )
        if not target:
            return None

        is_info_request = action == "REQUEST_ADDITIONAL_INFO"
        target.is_accepted = not is_info_request
        if is_info_request:
            target.status = "INFO_REQUESTED"
        elif action == "REJECT_UNSUPPORTED":
            target.status = "REJECTED_UNSUPPORTED"
        elif action == "EXCLUDE_NON_INCOME":
            target.status = "EXCLUDED_NON_INCOME"
        else:
            target.status = "RESOLVED"
        target.resolution_action = action
        target.ca_notes = ca_notes
        target.resolved_by = resolved_by
        target.resolved_at = datetime.now(timezone.utc).isoformat()
        if resolved_value is not None:
            target.resolved_value = float(resolved_value)
        elif action in ("REJECT_UNSUPPORTED", "EXCLUDE_NON_INCOME"):
            target.resolved_value = 0.0
        elif action == "CLAIM_PORTAL_SAFE":
            candidates = [v for v in (target.amount_b, target.ais_value) if v is not None]
            if candidates:
                target.resolved_value = float(candidates[0])
        elif action == "ACCEPT_CLIENT_DOCUMENT" and target.amount_a is not None:
            target.resolved_value = float(target.amount_a)
        elif action == "ADD_TO_OTHER_SOURCES" and target.ais_value is not None:
            target.resolved_value = float(target.ais_value)
        elif action in ("ACCEPT_SOURCE", "RESOLVE_ISSUE"):
            try:
                orig_meta = json.loads(target.original_values_json or "{}").get("_recon_meta") or {}
            except Exception:
                orig_meta = {}
            if orig_meta.get("followup_evidence_value") is not None:
                target.resolved_value = float(orig_meta["followup_evidence_value"])
            elif target.amount_b is not None:
                target.resolved_value = float(target.amount_b)
            elif target.ais_value is not None:
                target.resolved_value = float(target.ais_value)

        self.db.commit()
        self.db.refresh(target)
        return target

    def update_reconciliation_item(self, item_id: str, is_accepted: bool, ca_notes: Optional[str] = None):
        item = self.db.query(DBReconciliationItem).filter(DBReconciliationItem.id == item_id).first()
        if item:
            item.is_accepted = is_accepted
            if ca_notes:
                item.ca_notes = ca_notes
            if is_accepted and item.status == "MISMATCH":
                item.status = "RESOLVED"
            self.db.commit()
            self.db.refresh(item)
            return item
        return None

    # --- Tax Computation & Approval Operations ---
    def get_tax_computation_by_pan(
        self, pan: str, firm_id: Optional[str] = None, case_id: Optional[str] = None
    ) -> Optional[DBTaxComputation]:
        query = self.db.query(DBTaxComputation).filter(DBTaxComputation.client_pan == pan.upper())
        if firm_id:
            query = query.filter(DBTaxComputation.firm_id == firm_id)
        if case_id:
            query = query.filter((DBTaxComputation.case_id == case_id) | (DBTaxComputation.case_id.is_(None)))
        return query.order_by(DBTaxComputation.created_at.desc()).first()

    def get_tax_computation_by_client_id(
        self, client_id: str, firm_id: Optional[str] = None, case_id: Optional[str] = None
    ) -> Optional[DBTaxComputation]:
        query = self.db.query(DBTaxComputation).filter(DBTaxComputation.client_id == client_id)
        if firm_id:
            query = query.filter(DBTaxComputation.firm_id == firm_id)
        if case_id:
            query = query.filter((DBTaxComputation.case_id == case_id) | (DBTaxComputation.case_id.is_(None)))
        return query.order_by(DBTaxComputation.created_at.desc()).first()

    def save_tax_computation(self, pan: str, computation_data: Dict[str, Any]) -> DBTaxComputation:
        resolved_firm = computation_data.get("firm_id")
        if not resolved_firm and computation_data.get("client_id"):
            cli = self.get_client_by_id(computation_data["client_id"])
            resolved_firm = cli.firm_id if cli else None
        if not resolved_firm:
            cli = self.get_client_by_pan(pan)
            resolved_firm = cli.firm_id if cli else "firm-sharma-01"
        comp_id = f"tax-{pan.upper()}-{int(datetime.now(timezone.utc).timestamp()*1000)}-{uuid.uuid4().hex[:6]}"
        comp = DBTaxComputation(
            id=comp_id,
            firm_id=resolved_firm,
            client_id=computation_data.get("client_id"),
            case_id=computation_data.get("case_id"),
            client_pan=pan.upper(),
            ay=computation_data.get("ay", "2025-26"),
            gross_total_income=computation_data.get("gross_total_income", 0.0),
            old_regime_tax=computation_data.get("old_regime_tax", 0.0),
            new_regime_tax=computation_data.get("new_regime_tax", 0.0),
            recommended_regime=computation_data.get("recommended_regime", "New Regime"),
            tds_credits=computation_data.get("tds_credits", 0.0),
            refund_due=computation_data.get("refund_due", 0.0),
            balance_payable=computation_data.get("balance_payable", 0.0),
            computation_json=json.dumps(computation_data.get("details", {})),
            data_source=computation_data.get("data_source", "VALIDATED_BACKEND_DOCUMENTS"),
            validation_status=computation_data.get("validation_status", "READY"),
            validation_gate_json=json.dumps(computation_data.get("validation_gate", {})),
            selected_itr_form=computation_data.get("selected_itr_form", "ITR-1"),
            itr_selection_json=json.dumps(computation_data.get("itr_selection", {})) if computation_data.get("itr_selection") else None,
            filing_package_json=json.dumps(computation_data.get("filing_package", {})) if computation_data.get("filing_package") else None,
            ca_review_status=computation_data.get("ca_review_status", "PENDING_CA_REVIEW"),
            ca_return_reason=computation_data.get("ca_return_reason"),
            is_ca_approved=computation_data.get("is_ca_approved", False),
            ca_approver=computation_data.get("ca_approver"),
            ca_sign_off_hash=computation_data.get("ca_sign_off_hash"),
            ca_notes=computation_data.get("ca_notes"),
            approved_at=datetime.now(timezone.utc) if computation_data.get("is_ca_approved") else None,
        )
        self.db.add(comp)
        self.db.commit()
        self.db.refresh(comp)
        return comp

    def approve_tax_computation(
        self,
        pan: str,
        ca_approver: str,
        sign_off_hash: str,
        ca_notes: str,
        recommended_regime: Optional[str] = None,
        client_id: Optional[str] = None,
        firm_id: Optional[str] = None,
        case_id: Optional[str] = None,
    ) -> Optional[DBTaxComputation]:
        comp = self.get_tax_computation_by_client_id(client_id, firm_id=firm_id, case_id=case_id) if client_id else None
        if not comp:
            comp = self.get_tax_computation_by_pan(pan, firm_id=firm_id, case_id=case_id)
        if not comp:
            return None
        comp.is_ca_approved = True
        comp.ca_approver = ca_approver
        comp.ca_sign_off_hash = sign_off_hash
        comp.ca_notes = ca_notes
        if recommended_regime:
            comp.recommended_regime = recommended_regime
        comp.approved_at = datetime.now(timezone.utc)
        comp.ca_review_status = "CA_APPROVED"
        self.db.commit()
        self.db.refresh(comp)
        return comp

    def invalidate_downstream_approvals_and_artifacts(
        self,
        *,
        firm_id: str,
        client_id: str,
        case_id: Optional[str],
        reason: str,
    ) -> int:
        """
        Invalidates prior active CA approvals on DBTaxComputation and unlocks
        superseding artifact regeneration flags whenever source fields or reconciliation items change.
        """
        from .models import DBGeneratedArtifact

        changed = 0
        q_comp = self.db.query(DBTaxComputation).filter(
            DBTaxComputation.firm_id == firm_id,
            DBTaxComputation.client_id == client_id,
            DBTaxComputation.is_ca_approved == True,  # noqa: E712
        )
        if case_id:
            q_comp = q_comp.filter((DBTaxComputation.case_id == case_id) | (DBTaxComputation.case_id.is_(None)))
        for c in q_comp.all():
            c.is_ca_approved = False
            c.ca_review_status = "PENDING_CA_REVIEW"
            c.ca_notes = f"INVALIDATED_BY_CHANGE: {reason}"
            changed += 1

        q_art = self.db.query(DBGeneratedArtifact).filter(
            DBGeneratedArtifact.firm_id == firm_id,
            DBGeneratedArtifact.client_id == client_id,
            DBGeneratedArtifact.is_latest == True,  # noqa: E712
            DBGeneratedArtifact.review_locked == True,  # noqa: E712
            DBGeneratedArtifact.source_document_id.is_(None),
        )
        if case_id:
            q_art = q_art.filter((DBGeneratedArtifact.case_id == case_id) | (DBGeneratedArtifact.case_id.is_(None)))
        for art in q_art.all():
            art.review_locked = False
            changed += 1

        if changed:
            self.db.commit()
        return changed

    def update_itr_selection(
        self,
        pan: str,
        selected_itr_form: str,
        itr_selection_data: Dict[str, Any],
        client_id: Optional[str] = None,
        ca_notes: Optional[str] = None,
        confirmed_by: Optional[str] = None,
        firm_id: Optional[str] = None,
        case_id: Optional[str] = None,
    ) -> Optional[DBTaxComputation]:
        comp = self.get_tax_computation_by_client_id(client_id, firm_id=firm_id, case_id=case_id) if client_id else None
        if not comp:
            comp = self.get_tax_computation_by_pan(pan, firm_id=firm_id, case_id=case_id)
        if not comp:
            comp = self.save_tax_computation(
                pan=pan,
                computation_data={
                    "firm_id": firm_id,
                    "client_id": client_id,
                    "case_id": case_id,
                    "selected_itr_form": selected_itr_form,
                    "itr_selection": itr_selection_data,
                    "details": {},
                },
            )
        comp.selected_itr_form = selected_itr_form
        comp.itr_selection_json = json.dumps(itr_selection_data)
        if ca_notes:
            comp.ca_notes = ca_notes
        self.db.commit()
        self.db.refresh(comp)
        return comp

    def reject_tax_computation(
        self,
        pan: str,
        ca_rejector: str,
        reason: str,
        client_id: Optional[str] = None,
        firm_id: Optional[str] = None,
        case_id: Optional[str] = None,
    ) -> Optional[DBTaxComputation]:
        comp = self.get_tax_computation_by_client_id(client_id, firm_id=firm_id, case_id=case_id) if client_id else None
        if not comp:
            comp = self.get_tax_computation_by_pan(pan, firm_id=firm_id, case_id=case_id)
        if not comp:
            return None
        comp.is_ca_approved = False
        comp.ca_review_status = "REJECTED"
        comp.ca_approver = ca_rejector
        comp.ca_return_reason = reason
        comp.ca_notes = f"REJECTED by CA: {reason}"
        self.db.commit()
        self.db.refresh(comp)
        return comp

    def return_tax_computation_for_correction(
        self,
        pan: str,
        ca_actor: str,
        reason: str,
        client_id: Optional[str] = None,
        firm_id: Optional[str] = None,
        case_id: Optional[str] = None,
    ) -> Optional[DBTaxComputation]:
        comp = self.get_tax_computation_by_client_id(client_id, firm_id=firm_id, case_id=case_id) if client_id else None
        if not comp:
            comp = self.get_tax_computation_by_pan(pan, firm_id=firm_id, case_id=case_id)
        if not comp:
            return None
        comp.is_ca_approved = False
        comp.ca_review_status = "RETURNED_FOR_CORRECTION"
        comp.ca_approver = ca_actor
        comp.ca_return_reason = reason
        comp.ca_notes = f"RETURNED FOR CORRECTION: {reason}"
        self.db.commit()
        self.db.refresh(comp)
        return comp

    def save_filing_package(
        self,
        pan: str,
        filing_package_data: Dict[str, Any],
        client_id: Optional[str] = None,
        firm_id: Optional[str] = None,
        case_id: Optional[str] = None,
    ) -> Optional[DBTaxComputation]:
        comp = self.get_tax_computation_by_client_id(client_id, firm_id=firm_id, case_id=case_id) if client_id else None
        if not comp:
            comp = self.get_tax_computation_by_pan(pan, firm_id=firm_id, case_id=case_id)
        if not comp:
            comp = self.save_tax_computation(
                pan=pan,
                computation_data={
                    "firm_id": firm_id,
                    "client_id": client_id,
                    "case_id": case_id,
                    "selected_itr_form": filing_package_data.get("selected_itr_form", "ITR-1 (Sahaj)"),
                    "filing_package": filing_package_data,
                    "details": {},
                },
            )
            return comp
        comp.filing_package_json = json.dumps(filing_package_data)
        self.db.commit()
        self.db.refresh(comp)
        return comp

    # --- Audit Log Operations ---
    def add_audit_log(
        self,
        actor: str,
        action: str,
        details: str,
        client_name: Optional[str] = None,
        pan: Optional[str] = None,
        category: str = "Compliance",
        ip_address: str = "127.0.0.1",
        firm_id: str = "firm-sharma-01",
        case_id: Optional[str] = None,
    ) -> DBAuditLog:
        log_id = f"log-{int(datetime.now(timezone.utc).timestamp()*1000)}-{uuid.uuid4().hex[:6]}"
        log = DBAuditLog(
            id=log_id,
            firm_id=firm_id or "firm-sharma-01",
            case_id=case_id,
            timestamp=datetime.now(timezone.utc),
            actor=actor,
            action=action,
            client_name=client_name,
            pan=pan.upper() if pan else None,
            details=details,
            ip_address=ip_address,
            category=category,
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def get_all_audit_logs(
        self,
        limit: int = 50,
        firm_id: Optional[str] = None,
        allowed_pans: Optional[List[str]] = None,
    ) -> List[DBAuditLog]:
        query = self.db.query(DBAuditLog)
        if firm_id:
            query = query.filter(DBAuditLog.firm_id == firm_id)
        if allowed_pans is not None:
            if not allowed_pans:
                return []
            query = query.filter(DBAuditLog.pan.in_([p.upper() for p in allowed_pans]))
        return query.order_by(DBAuditLog.timestamp.desc()).limit(limit).all()
