"""
Tracked Versioned Database Schema Migrations for CA Bharat AI
Supports both SQLite (dev & tests) and PostgreSQL (production) idempotently without data loss.
"""

from datetime import datetime, timezone
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def _ensure_migrations_table(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version VARCHAR(64) PRIMARY KEY, "
                "description TEXT NOT NULL, "
                "applied_at VARCHAR(64) NOT NULL"
                ")"
            )
        )


def _applied_versions(engine: Engine) -> set[str]:
    with engine.begin() as conn:
        rows = conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
        return {r[0] for r in rows}


def _record_version(engine: Engine, version: str, description: str) -> None:
    ts = datetime.now(timezone.utc).isoformat()
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO schema_migrations (version, description, applied_at) "
                "VALUES (:version, :description, :applied_at)"
            ),
            {"version": version, "description": description, "applied_at": ts},
        )


def _add_missing_columns(engine: Engine, table_name: str, cols_to_add: list[tuple[str, str]]) -> None:
    inspector = inspect(engine)
    if table_name not in inspector.get_table_names():
        return
    existing_cols = {col["name"] for col in inspector.get_columns(table_name)}
    with engine.begin() as conn:
        for col_name, col_type in cols_to_add:
            if col_name not in existing_cols:
                try:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}"))
                except Exception as exc:
                    print(f"[Migration] Note adding {table_name}.{col_name}: {exc}")


def _migration_001_part1_columns(engine: Engine) -> None:
    _add_missing_columns(
        engine,
        "uploaded_documents",
        [
            ("client_id", "VARCHAR(64)"),
            ("case_id", "VARCHAR(64)"),
            ("assessment_year", "VARCHAR(16) DEFAULT 'AY 2025-26'"),
            ("checklist_item_ids_json", "TEXT"),
            ("processing_status", "VARCHAR(32) DEFAULT 'PARSED'"),
            ("ca_review_status", "VARCHAR(32) DEFAULT 'PENDING_REVIEW'"),
            ("file_hash_sha256", "VARCHAR(64)"),
            ("file_size_bytes", "INTEGER DEFAULT 0"),
            ("file_type", "VARCHAR(64) DEFAULT 'application/pdf'"),
            ("storage_path", "VARCHAR(512)"),
            ("review_notes", "TEXT"),
            ("waive_reason", "TEXT"),
            ("corrected_fields_json", "TEXT"),
            ("extraction_engine", "VARCHAR(32) DEFAULT 'DETERMINISTIC_PDF'"),
            ("ocr_confidence", "FLOAT"),
            ("evidence_score", "FLOAT"),
        ],
    )
    _add_missing_columns(
        engine,
        "reconciliation_items",
        [
            ("client_id", "VARCHAR(64)"),
            ("case_id", "VARCHAR(64)"),
            ("row_key", "VARCHAR(64)"),
            ("category", "VARCHAR(64)"),
            ("ais_value", "FLOAT"),
            ("match_status", "VARCHAR(32)"),
            ("statutory_rule", "TEXT"),
            ("explanation", "TEXT"),
            ("resolved_value", "FLOAT DEFAULT 0.0"),
            ("resolved_by", "VARCHAR(128)"),
            ("resolved_at", "VARCHAR(64)"),
            ("source_citations_json", "TEXT"),
            ("original_values_json", "TEXT"),
            ("corrections_applied_json", "TEXT"),
        ],
    )
    _add_missing_columns(
        engine,
        "tax_computations",
        [
            ("client_id", "VARCHAR(64)"),
            ("case_id", "VARCHAR(64)"),
            ("data_source", "VARCHAR(64) DEFAULT 'VALIDATED_BACKEND_DOCUMENTS'"),
            ("validation_status", "VARCHAR(32) DEFAULT 'READY'"),
            ("validation_gate_json", "TEXT"),
            ("ca_approver", "VARCHAR(128)"),
            ("selected_itr_form", "VARCHAR(64) DEFAULT 'ITR-1'"),
            ("itr_selection_json", "TEXT"),
            ("filing_package_json", "TEXT"),
            ("ca_review_status", "VARCHAR(32) DEFAULT 'PENDING_CA_REVIEW'"),
            ("ca_return_reason", "TEXT"),
        ],
    )
    _add_missing_columns(
        engine,
        "taxpayer_profiles",
        [
            ("legal_type", "VARCHAR(32) DEFAULT 'INDIVIDUAL'"),
            ("occupation_profile", "VARCHAR(32)"),
            ("residential_status", "VARCHAR(32) DEFAULT 'RESIDENT'"),
            ("dob_or_doi", "VARCHAR(32)"),
            ("karta_name", "VARCHAR(128)"),
            ("karta_pan", "VARCHAR(10)"),
            ("huf_deed_date", "VARCHAR(32)"),
            ("entity_reg_no", "VARCHAR(64)"),
            ("registered_office_address", "TEXT"),
            ("responsible_person_name", "VARCHAR(128)"),
            ("responsible_person_pan", "VARCHAR(10)"),
            ("responsible_person_designation", "VARCHAR(64)"),
            ("discovery_json", "TEXT"),
        ],
    )

    # Backfills for legacy uploaded_documents
    with engine.begin() as conn:
        try:
            inspector = inspect(engine)
            tables = set(inspector.get_table_names())
            if "uploaded_documents" in tables and "taxpayer_profiles" in tables:
                conn.execute(
                    text(
                        "UPDATE uploaded_documents SET client_id = ("
                        "SELECT id FROM taxpayer_profiles WHERE taxpayer_profiles.pan = uploaded_documents.client_pan"
                        ") WHERE client_id IS NULL"
                    )
                )
                conn.execute(
                    text(
                        "UPDATE uploaded_documents SET case_id = 'case-arun-ay2526' "
                        "WHERE case_id IS NULL AND client_id = 'client-arun-01'"
                    )
                )
                conn.execute(
                    text(
                        "UPDATE uploaded_documents SET extraction_engine = CASE "
                        "WHEN category IN ('FORM_16', 'FORM_26AS', 'AIS', 'TIS', 'AIS_TIS') THEN 'DETERMINISTIC_PDF' "
                        "ELSE 'UNSUPPORTED_TYPE' END "
                        "WHERE extraction_engine IS NULL"
                    )
                )
                conn.execute(
                    text(
                        "UPDATE uploaded_documents SET evidence_score = ocr_confidence "
                        "WHERE evidence_score IS NULL AND ocr_confidence IS NOT NULL"
                    )
                )
            if engine.dialect.name == "postgresql":
                for widen_stmt in (
                    "ALTER TABLE taxpayer_profiles ALTER COLUMN recommended_itr TYPE VARCHAR(64)",
                    "ALTER TABLE tax_computations ALTER COLUMN selected_itr_form TYPE VARCHAR(64)",
                ):
                    conn.execute(text(widen_stmt))
        except Exception as exc:
            print(f"[Migration] Note during Part I backfill: {exc}")


def _migration_002_phase1_multi_firm_tenancy(engine: Engine) -> None:
    """Adds multi-firm tenant columns and safe backfills for existing Part I datasets."""
    _add_missing_columns(
        engine,
        "taxpayer_profiles",
        [("firm_id", "VARCHAR(64) DEFAULT 'firm-sharma-01'")],
    )
    _add_missing_columns(
        engine,
        "uploaded_documents",
        [("firm_id", "VARCHAR(64) DEFAULT 'firm-sharma-01'")],
    )
    _add_missing_columns(
        engine,
        "reconciliation_items",
        [("firm_id", "VARCHAR(64) DEFAULT 'firm-sharma-01'")],
    )
    _add_missing_columns(
        engine,
        "tax_computations",
        [("firm_id", "VARCHAR(64) DEFAULT 'firm-sharma-01'")],
    )
    _add_missing_columns(
        engine,
        "dpdp_consents",
        [
            ("firm_id", "VARCHAR(64) DEFAULT 'firm-sharma-01'"),
            ("client_id", "VARCHAR(64)"),
            ("case_id", "VARCHAR(64)"),
        ],
    )
    _add_missing_columns(
        engine,
        "audit_logs",
        [
            ("firm_id", "VARCHAR(64) DEFAULT 'firm-sharma-01'"),
            ("case_id", "VARCHAR(64)"),
        ],
    )

    with engine.begin() as conn:
        for table_name in (
            "taxpayer_profiles",
            "uploaded_documents",
            "reconciliation_items",
            "tax_computations",
            "dpdp_consents",
            "audit_logs",
        ):
            try:
                conn.execute(
                    text(f"UPDATE {table_name} SET firm_id = 'firm-sharma-01' WHERE firm_id IS NULL OR firm_id = ''")
                )
            except Exception as exc:
                print(f"[Migration] Note backfilling {table_name}.firm_id: {exc}")

        if engine.dialect.name == "postgresql":
            try:
                conn.execute(text("ALTER TABLE taxpayer_profiles DROP CONSTRAINT IF EXISTS taxpayer_profiles_pan_key"))
                conn.execute(text("DROP INDEX IF EXISTS ix_taxpayer_profiles_pan"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_taxpayer_profiles_pan ON taxpayer_profiles (pan)"))
            except Exception as exc:
                print(f"[Migration] Note updating Postgres PAN uniqueness: {exc}")


def _migration_003_phase2_canonical_tax_workbench(engine: Engine) -> None:
    """
    Phase 2 Canonical Tax Data Architecture, Field Audit History & Clarification Tasks.
    Adds supporting indexes on existing PostgreSQL/SQLite FK columns if missing.
    """
    with engine.begin() as conn:
        for idx_stmt in (
            "CREATE INDEX IF NOT EXISTS ix_canon_case_firm_client ON canonical_tax_cases (firm_id, client_id)",
            "CREATE INDEX IF NOT EXISTS ix_canon_field_firm_case ON canonical_field_entries (firm_id, case_id)",
            "CREATE INDEX IF NOT EXISTS ix_canon_audit_firm_case ON canonical_field_audits (firm_id, case_id)",
            "CREATE INDEX IF NOT EXISTS ix_clarif_firm_case ON client_clarifications (firm_id, case_id)",
        ):
            try:
                conn.execute(text(idx_stmt))
            except Exception as exc:
                print(f"[Migration] Note creating Phase 2 index: {exc}")


def _migration_004_phase3_governance_and_lifecycle(engine: Engine) -> None:
    """
    Phase 3 Official CBDT Schema Validation, Partner Approval Governance & Filing Lifecycle.
    Safely adds lifecycle tracking columns on `canonical_tax_cases` and creates indexes
    on `filing_approvals`, `filing_lifecycle_events`, and `filing_acknowledgements`.
    """
    _add_missing_columns(
        engine,
        "canonical_tax_cases",
        [
            ("filing_status", "VARCHAR(48) DEFAULT 'DRAFT'"),
            ("last_validated_snapshot_version", "INTEGER"),
            ("last_validation_passed", "BOOLEAN DEFAULT FALSE"),
            ("last_validation_report_json", "TEXT"),
            ("last_package_version", "VARCHAR(32)"),
            ("last_package_checksum", "VARCHAR(64)"),
            ("approved_snapshot_version", "INTEGER"),
            ("approved_snapshot_hash", "VARCHAR(64)"),
            ("approved_package_checksum", "VARCHAR(64)"),
        ],
    )
    with engine.begin() as conn:
        for idx_stmt in (
            "CREATE INDEX IF NOT EXISTS ix_filing_approvals_firm_case ON filing_approvals (firm_id, case_id, is_active)",
            "CREATE INDEX IF NOT EXISTS ix_filing_events_firm_case ON filing_lifecycle_events (firm_id, case_id)",
            "CREATE INDEX IF NOT EXISTS ix_filing_acks_firm_pan_ay ON filing_acknowledgements (firm_id, client_pan, tax_year, is_active)",
        ):
            try:
                conn.execute(text(idx_stmt))
            except Exception as exc:
                print(f"[Migration] Note creating Phase 3 index: {exc}")


def _migration_005_phase4_ops_storage_and_retention(engine: Engine) -> None:
    """
    Phase 4 Complete Operational Workflow, Private Storage Encryption/Retention & Audit Indexes.
    Adds full statutory taxpayer identity/address columns on `taxpayer_profiles`,
    8-year statutory retention/encryption metadata on `uploaded_documents` and `filing_acknowledgements`,
    plus query indexes for per-case audit streams.
    """
    _add_missing_columns(
        engine,
        "taxpayer_profiles",
        [
            ("father_name", "VARCHAR(128)"),
            ("address_line", "TEXT"),
            ("city", "VARCHAR(64)"),
            ("state_code", "VARCHAR(8)"),
            ("pin_code", "VARCHAR(12)"),
            ("bank_account_type", "VARCHAR(16) DEFAULT 'SB'"),
        ],
    )
    _add_missing_columns(
        engine,
        "uploaded_documents",
        [
            ("storage_encrypted", "BOOLEAN DEFAULT FALSE"),
            ("retention_until", "TIMESTAMP"),
            ("legal_hold", "BOOLEAN DEFAULT FALSE"),
            ("archived_at", "TIMESTAMP"),
        ],
    )
    _add_missing_columns(
        engine,
        "filing_acknowledgements",
        [
            ("storage_encrypted", "BOOLEAN DEFAULT FALSE"),
            ("retention_until", "TIMESTAMP"),
            ("legal_hold", "BOOLEAN DEFAULT FALSE"),
        ],
    )
    with engine.begin() as conn:
        for idx_stmt in (
            "CREATE INDEX IF NOT EXISTS ix_audit_logs_firm_case_ts ON audit_logs (firm_id, case_id, timestamp)",
            "CREATE INDEX IF NOT EXISTS ix_docs_firm_retention ON uploaded_documents (firm_id, retention_until, legal_hold)",
        ):
            try:
                conn.execute(text(idx_stmt))
            except Exception as exc:
                print(f"[Migration] Note creating Phase 4 index: {exc}")


def _migration_006_phase4_hardening_verification_retention(engine: Engine) -> None:
    _add_missing_columns(
        engine,
        "firms",
        [
            ("retention_policy_json", "TEXT"),
        ],
    )
    _add_missing_columns(
        engine,
        "filing_acknowledgements",
        [
            ("verification_deadline_date", "VARCHAR(24)"),
            ("transaction_id", "VARCHAR(64)"),
            ("verified_by", "VARCHAR(128)"),
            ("verified_by_id", "VARCHAR(64)"),
            ("portal_outcome_confirmed", "BOOLEAN DEFAULT FALSE"),
            ("condonation_requested_at", "VARCHAR(32)"),
            ("condonation_reason", "TEXT"),
            ("defect_notice_ref", "VARCHAR(64)"),
        ],
    )


def _migration_007_phase4_regulatory_handoff_evidence(engine: Engine) -> None:
    _add_missing_columns(
        engine,
        "filing_acknowledgements",
        [
            ("condonation_decision", "VARCHAR(32)"),
            ("condonation_decision_date", "VARCHAR(24)"),
            ("condonation_evidence_ref", "VARCHAR(128)"),
            ("late_filing_consequences", "TEXT"),
            ("evidence_source", "VARCHAR(64)"),
            ("reviewed_by", "VARCHAR(128)"),
            ("reviewed_at", "VARCHAR(32)"),
            ("evidence_checksum", "VARCHAR(64)"),
            ("pdf_cross_check_json", "TEXT"),
        ],
    )


def _migration_008_normalize_legacy_verified_lifecycle(engine: Engine) -> None:
    """Normalizes pre-hardening 'VERIFIED' filing lifecycle statuses cleanly to 'VERIFIED_ON_TIME'."""
    with engine.begin() as conn:
        for stmt in (
            "UPDATE canonical_tax_cases SET filing_status = 'VERIFIED_ON_TIME' WHERE filing_status = 'VERIFIED'",
            "UPDATE tax_cases SET workflow_status = 'VERIFIED_ON_TIME' WHERE workflow_status = 'VERIFIED'",
            "UPDATE filing_acknowledgements SET verification_status = 'VERIFIED_ON_TIME' WHERE verification_status = 'VERIFIED'",
        ):
            try:
                conn.execute(text(stmt))
            except Exception as exc:
                print(f"[Migration] Note normalizing legacy VERIFIED status: {exc}")


def _migration_009_investor_demo_flags(engine: Engine) -> None:
    """Adds explicit synthetic demo isolation columns to taxpayer_profiles and tax_cases."""
    _add_missing_columns(
        engine,
        "taxpayer_profiles",
        [
            ("is_synthetic_demo", "BOOLEAN DEFAULT FALSE"),
            ("synthetic_case_key", "VARCHAR(64)"),
        ],
    )
    _add_missing_columns(
        engine,
        "tax_cases",
        [
            ("is_synthetic_demo", "BOOLEAN DEFAULT FALSE"),
            ("synthetic_case_key", "VARCHAR(64)"),
        ],
    )


def _migration_010_fix_sqlite_taxpayer_pan_index(engine: Engine) -> None:
    """Drops legacy single-column unique index ix_taxpayer_profiles_pan on SQLite so multi-firm demo bootstrap never conflicts."""
    if engine.dialect.name != "sqlite":
        return
    with engine.begin() as conn:
        for stmt in (
            "DROP INDEX IF EXISTS ix_taxpayer_profiles_pan",
            "CREATE INDEX IF NOT EXISTS ix_taxpayer_profiles_pan ON taxpayer_profiles (pan)",
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_taxpayer_firm_pan ON taxpayer_profiles (firm_id, pan)",
        ):
            try:
                conn.execute(text(stmt))
            except Exception as exc:
                print(f"[Migration] Note updating taxpayer_profiles index: {exc}")


def _migration_011_phase1_local_storage_and_versions(engine: Engine) -> None:
    """Adds customer/case storage folder links, document versioning columns, and local artifact tables."""
    _add_missing_columns(
        engine,
        "taxpayer_profiles",
        [
            ("storage_folder_slug", "VARCHAR(192)"),
            ("storage_folder_path", "VARCHAR(512)"),
        ],
    )
    _add_missing_columns(
        engine,
        "tax_cases",
        [
            ("storage_case_path", "VARCHAR(512)"),
        ],
    )
    _add_missing_columns(
        engine,
        "uploaded_documents",
        [
            ("original_filename", "VARCHAR(256)"),
            ("version_number", "INTEGER DEFAULT 1"),
            ("parent_document_id", "VARCHAR(64)"),
            ("is_latest_version", "BOOLEAN DEFAULT 1"),
            ("is_duplicate", "BOOLEAN DEFAULT 0"),
            ("duplicate_of_doc_id", "VARCHAR(64)"),
            ("extracted_json_path", "VARCHAR(512)"),
        ],
    )
    with engine.begin() as conn:
        for stmt in (
            "UPDATE uploaded_documents SET original_filename = filename WHERE original_filename IS NULL",
            "UPDATE uploaded_documents SET version_number = 1 WHERE version_number IS NULL",
            "UPDATE uploaded_documents SET is_latest_version = 1 WHERE is_latest_version IS NULL",
            "UPDATE uploaded_documents SET is_duplicate = 0 WHERE is_duplicate IS NULL",
        ):
            try:
                conn.execute(text(stmt))
            except Exception as exc:
                print(f"[Migration] Note backfilling uploaded_documents version columns: {exc}")


def _migration_012_phase3_artifact_versions(engine: Engine) -> None:
    """Adds version tracking, review lock, and canonical snapshot columns on generated_artifacts."""
    _add_missing_columns(
        engine,
        "generated_artifacts",
        [
            ("version_number", "INTEGER DEFAULT 1"),
            ("is_latest", "BOOLEAN DEFAULT 1"),
            ("is_reviewed_snapshot", "BOOLEAN DEFAULT 0"),
            ("review_locked", "BOOLEAN DEFAULT 0"),
            ("supersedes_artifact_id", "VARCHAR(64)"),
            ("canonical_snapshot_version", "INTEGER"),
            ("canonical_snapshot_hash", "VARCHAR(64)"),
        ],
    )
    with engine.begin() as conn:
        for stmt in (
            "UPDATE generated_artifacts SET version_number = 1 WHERE version_number IS NULL",
            "UPDATE generated_artifacts SET is_latest = 1 WHERE is_latest IS NULL",
            "UPDATE generated_artifacts SET is_reviewed_snapshot = 0 WHERE is_reviewed_snapshot IS NULL",
            "UPDATE generated_artifacts SET review_locked = 0 WHERE review_locked IS NULL",
            "CREATE INDEX IF NOT EXISTS ix_gen_art_firm_client_case ON generated_artifacts (firm_id, client_id, case_id, artifact_type, is_latest)",
        ):
            try:
                conn.execute(text(stmt))
            except Exception as exc:
                print(f"[Migration] Note updating generated_artifacts columns: {exc}")


def _migration_013_phase9_client_archive(engine: Engine) -> None:
    """Adds reversible customer archive/deactivate metadata on taxpayer_profiles."""
    _add_missing_columns(
        engine,
        "taxpayer_profiles",
        [
            ("is_archived", "BOOLEAN DEFAULT 0"),
            ("archived_at", "DATETIME"),
            ("archived_by", "VARCHAR(128)"),
            ("archive_reason", "TEXT"),
        ],
    )
    with engine.begin() as conn:
        try:
            conn.execute(text("UPDATE taxpayer_profiles SET is_archived = 0 WHERE is_archived IS NULL"))
        except Exception as exc:
            print(f"[Migration] Note backfilling is_archived: {exc}")


MIGRATIONS = [
    ("001_part1_baseline_schema", "Part I schema columns and document provenance backfill", _migration_001_part1_columns),
    ("002_phase1_multi_firm_tenancy", "Multi-firm tenancy, users, tax_cases, case_assignments & invites", _migration_002_phase1_multi_firm_tenancy),
    ("003_phase2_canonical_tax_workbench", "Canonical tax snapshot, field provenance/audits & client clarifications", _migration_003_phase2_canonical_tax_workbench),
    ("004_phase3_governance_and_lifecycle", "Official schema validation reports, Partner approvals & 11-state filing lifecycle", _migration_004_phase3_governance_and_lifecycle),
    ("005_phase4_ops_storage_and_retention", "Full taxpayer address/identity fields, storage encryption/retention & audit indexes", _migration_005_phase4_ops_storage_and_retention),
    ("006_phase4_hardening_verification_retention", "30-day e-verification deadline, transaction ID & configurable retention policy", _migration_006_phase4_hardening_verification_retention),
    ("007_phase4_regulatory_handoff_evidence", "VERIFIED_ON_TIME/VERIFIED_LATE separation, condonation decision tracking & PDF evidence audit", _migration_007_phase4_regulatory_handoff_evidence),
    ("008_normalize_legacy_verified_lifecycle", "Normalize legacy VERIFIED filing lifecycle statuses to VERIFIED_ON_TIME", _migration_008_normalize_legacy_verified_lifecycle),
    ("009_investor_demo_flags", "Synthetic demo isolation flags cleanly separated from real taxpayer workflows", _migration_009_investor_demo_flags),
    ("010_fix_sqlite_taxpayer_pan_index", "Replace legacy global PAN unique index with firm-scoped unique index (firm_id, pan)", _migration_010_fix_sqlite_taxpayer_pan_index),
    ("011_phase1_local_storage_and_versions", "Phase 01 local storage folder links, document versions, extraction jobs, and artifacts", _migration_011_phase1_local_storage_and_versions),
    ("012_phase3_artifact_versions", "Phase 03 generated artifact version history, review lock & snapshot provenance", _migration_012_phase3_artifact_versions),
    ("013_phase9_client_archive", "Phase 09 safe reversible customer archive/restore columns", _migration_013_phase9_client_archive),
]


def has_pending_migrations(engine: Engine) -> bool:
    inspector = inspect(engine)
    if "schema_migrations" not in inspector.get_table_names():
        return True
    applied = _applied_versions(engine)
    return any(version not in applied for version, _, _ in MIGRATIONS)


def run_versioned_migrations(engine: Engine) -> None:
    _ensure_migrations_table(engine)
    applied = _applied_versions(engine)
    for version, desc, fn in MIGRATIONS:
        if version not in applied:
            fn(engine)
            _record_version(engine, version, desc)
