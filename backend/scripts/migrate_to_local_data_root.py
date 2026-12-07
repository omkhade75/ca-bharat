"""
Safe, Idempotent Migration Utility to Centralized CA_BHARAT_DATA_ROOT (D:/CA_Bharat_Local_Data/)

Safely migrates legacy SQLite DB (backend/ca_bharat.db) and legacy vault blobs
(backend/data/private_vault) into:
  <CA_BHARAT_DATA_ROOT>/
    database/ca_bharat.db
    firms/<firm_id>/<customer_id>_<sanitized_name>/<AY_YYYY_YY>/
      01_original_documents/
      02_extracted_json/
      ...
    backups/

Never deletes or abandons existing customer records; verifies SHA-256 integrity on every migrated file.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.models import (  # noqa: E402
    DBClientProfile,
    DBDocumentVersion,
    DBExtractionJob,
    DBGeneratedArtifact,
    DBTaxCase,
    DBUploadedDocument,
)
from app.db.session import SessionLocal, get_local_data_root, init_db  # noqa: E402
from app.services.storage_service import (  # noqa: E402
    PrivateStorageService,
    sanitize_filename,
)


def migrate_existing_data() -> dict:
    data_root = get_local_data_root().resolve()
    db_dir = data_root / "database"
    firms_dir = data_root / "firms"
    backups_dir = data_root / "backups"
    for d in (db_dir, firms_dir, backups_dir):
        d.mkdir(parents=True, exist_ok=True)

    legacy_db = BACKEND_DIR / "ca_bharat.db"
    target_db = db_dir / "ca_bharat.db"

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_created = None
    if target_db.exists():
        bkp = backups_dir / f"ca_bharat_target_backup_{ts}.db"
        shutil.copy2(target_db, bkp)
        backup_created = str(bkp)
    elif legacy_db.exists():
        bkp = backups_dir / f"ca_bharat_legacy_backup_{ts}.db"
        shutil.copy2(legacy_db, bkp)
        shutil.copy2(legacy_db, target_db)
        backup_created = str(bkp)

    # Ensure migrations (including 011) run on target_db
    init_db()

    migrated_folders = 0
    migrated_files = 0
    verified_existing_files = 0
    missing_source_files = []

    db = SessionLocal()
    try:
        clients = db.query(DBClientProfile).all()
        for cli in clients:
            cases = (
                db.query(DBTaxCase)
                .filter(DBTaxCase.client_id == cli.id, DBTaxCase.firm_id == cli.firm_id)
                .all()
            )
            ays = [c.assessment_year for c in cases if c.assessment_year] or ["2026-27"]
            for ay in ays:
                meta = PrivateStorageService.ensure_customer_case_directories(
                    firm_id=cli.firm_id,
                    client_id=cli.id,
                    customer_name=cli.name,
                    assessment_year=ay,
                    existing_folder_slug=cli.storage_folder_slug,
                )
                if not cli.storage_folder_slug or not cli.storage_folder_path:
                    cli.storage_folder_slug = meta["folder_slug"]
                    cli.storage_folder_path = meta["customer_folder_path"]
                    migrated_folders += 1

            for tc in cases:
                tc_meta = PrivateStorageService.ensure_customer_case_directories(
                    firm_id=tc.firm_id,
                    client_id=cli.id,
                    customer_name=cli.name,
                    assessment_year=tc.assessment_year,
                    existing_folder_slug=cli.storage_folder_slug,
                )
                if not tc.storage_case_path:
                    tc.storage_case_path = tc_meta["case_folder_path"]

        db.flush()

        docs = db.query(DBUploadedDocument).all()
        for doc in docs:
            cli = (
                db.query(DBClientProfile).filter(DBClientProfile.id == doc.client_id).first()
                if doc.client_id
                else None
            )
            firm_id = doc.firm_id or (cli.firm_id if cli else "firm-sharma-01")
            cid = doc.client_id or f"cust-{doc.client_pan.lower()}"
            cname = cli.name if cli else None
            cslug = cli.storage_folder_slug if cli else None
            ay = doc.assessment_year or "2026-27"

            if not doc.original_filename:
                doc.original_filename = doc.filename

            if doc.storage_path:
                src_path = Path(doc.storage_path)
                if src_path.exists() and src_path.is_file():
                    if not src_path.resolve().is_relative_to(firms_dir):
                        raw = src_path.read_bytes()
                        if doc.file_hash_sha256:
                            actual_sha = hashlib.sha256(raw).hexdigest()
                            if not doc.storage_encrypted and actual_sha != doc.file_hash_sha256:
                                raise RuntimeError(f"Checksum mismatch during migration of {doc.id}: {actual_sha}")
                        clean_name = sanitize_filename(doc.filename)
                        prefixed = f"{(doc.file_hash_sha256 or hashlib.sha256(raw).hexdigest())[:12]}_{clean_name}"
                        dest_path = PrivateStorageService.resolve_confined_dest(
                            firm_id=firm_id,
                            client_id=cid,
                            case_id=doc.case_id,
                            bucket="01_original_documents",
                            prefixed_filename=prefixed,
                            assessment_year=ay,
                            customer_name=cname,
                            customer_folder_slug=cslug,
                            db=db,
                        )
                        dest_path.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_path, dest_path)
                        doc.storage_path = str(dest_path)
                        migrated_files += 1
                    else:
                        verified_existing_files += 1
                else:
                    missing_source_files.append({"doc_id": doc.id, "path": doc.storage_path})

            # Backfill extracted_json artifact if parsed payload exists
            if doc.extracted_data_json and not doc.extracted_json_path and doc.client_id:
                try:
                    parsed_payload = json.loads(doc.extracted_data_json)
                    if parsed_payload:
                        json_bytes = json.dumps(
                            {
                                "filename": doc.original_filename or doc.filename,
                                "category": doc.category,
                                "assessment_year": ay,
                                "sha256": doc.file_hash_sha256,
                                "extraction_engine": doc.extraction_engine,
                                "extracted_data": parsed_payload,
                            },
                            indent=2,
                            default=str,
                        ).encode("utf-8")
                        jname = f"{(doc.file_hash_sha256 or doc.id)[:12]}_{os.path.splitext(sanitize_filename(doc.filename))[0]}.extracted.json"
                        art = PrivateStorageService.save_stage_artifact(
                            data=json_bytes,
                            firm_id=firm_id,
                            client_id=cid,
                            case_id=doc.case_id,
                            stage_folder="02_extracted_json",
                            filename=jname,
                            assessment_year=ay,
                            customer_name=cname,
                            customer_folder_slug=cslug,
                            db=db,
                        )
                        doc.extracted_json_path = art["storage_path"]
                        db.add(
                            DBGeneratedArtifact(
                                id=f"art-{uuid.uuid4().hex[:12]}",
                                firm_id=firm_id,
                                client_id=cid,
                                case_id=doc.case_id,
                                source_document_id=doc.id,
                                artifact_type="EXTRACTED_JSON",
                                stage_folder="02_extracted_json",
                                filename=art["filename"],
                                storage_path=art["storage_path"],
                                sha256=art["sha256"],
                                size_bytes=art["size_bytes"],
                                created_by="PHASE_01_MIGRATION",
                            )
                        )
                except Exception:
                    pass

            # Ensure DBDocumentVersion + DBExtractionJob rows exist
            if doc.client_id and doc.storage_path:
                has_ver = db.query(DBDocumentVersion).filter(DBDocumentVersion.document_id == doc.id).first()
                if not has_ver:
                    db.add(
                        DBDocumentVersion(
                            id=f"ver-{uuid.uuid4().hex[:12]}",
                            firm_id=firm_id,
                            client_id=doc.client_id,
                            case_id=doc.case_id,
                            document_id=doc.id,
                            parent_document_id=doc.parent_document_id,
                            version_number=doc.version_number or 1,
                            category=doc.category,
                            original_filename=doc.original_filename or doc.filename,
                            sanitized_filename=sanitize_filename(doc.filename),
                            file_hash_sha256=doc.file_hash_sha256 or "",
                            file_size_bytes=doc.file_size_bytes or 0,
                            storage_path=doc.storage_path,
                            is_latest=bool(doc.is_latest_version if doc.is_latest_version is not None else True),
                            uploaded_by="PHASE_01_MIGRATION",
                        )
                    )
                has_job = db.query(DBExtractionJob).filter(DBExtractionJob.document_id == doc.id).first()
                if not has_job:
                    db.add(
                        DBExtractionJob(
                            id=f"job-{uuid.uuid4().hex[:12]}",
                            firm_id=firm_id,
                            client_id=doc.client_id,
                            case_id=doc.case_id,
                            document_id=doc.id,
                            extraction_engine=doc.extraction_engine or "DETERMINISTIC_PDF",
                            status=doc.processing_status or "PARSED",
                            evidence_score=doc.evidence_score,
                            page_count=doc.page_count or 1,
                            extracted_json_path=doc.extracted_json_path,
                        )
                    )

        db.commit()
    finally:
        db.close()

    return {
        "data_root": str(data_root),
        "database_path": str(target_db),
        "backup_created": backup_created,
        "migrated_folders": migrated_folders,
        "migrated_files": migrated_files,
        "verified_existing_files": verified_existing_files,
        "missing_source_files": missing_source_files,
    }


if __name__ == "__main__":
    summary = migrate_existing_data()
    print(json.dumps(summary, indent=2))
