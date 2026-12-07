"""
Database Session and Engine Management for CA Bharat AI
Supports SQLite (Local Dev & Testing) and PostgreSQL (Production Render)
"""

import os
import re
from pathlib import Path
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import declarative_base, sessionmaker
from ..config import settings

_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
POSTGRES_SCHEMA = re.sub(r"[^a-zA-Z0-9_]", "", os.getenv("POSTGRES_SCHEMA", "ca_bharat")) or "ca_bharat"


def is_local_only_mode() -> bool:
    raw = os.getenv("LOCAL_ONLY_MODE")
    if raw is not None and raw.strip() != "":
        return raw.strip().lower() in ("1", "true", "yes")
    return bool(getattr(settings, "LOCAL_ONLY_MODE", True))


def get_local_data_root() -> Path:
    raw = (os.getenv("CA_BHARAT_DATA_ROOT") or getattr(settings, "CA_BHARAT_DATA_ROOT", "") or "").strip()
    if raw:
        # Windows drive-letter paths (e.g. "D:/CA_Bharat_Local_Data") must not be treated as
        # relative POSIX subdirectories when running on Linux/Render containers.
        if os.name != "nt" and re.match(r"^[A-Za-z]:[/\\]", raw):
            return _BACKEND_DIR / "local_data"
        candidate = Path(raw).expanduser()
        return candidate if candidate.is_absolute() else (_BACKEND_DIR / candidate)
    return _BACKEND_DIR / "local_data"


def get_database_url() -> str:
    url = (os.getenv("DATABASE_URL") or settings.DATABASE_URL or "").strip()
    allow_supabase = os.getenv("ALLOW_SUPABASE", "false").strip().lower() == "true"
    local_only = is_local_only_mode()
    if not url or ((not allow_supabase) and (".supabase.co" in url or ".supabase.com" in url)):
        db_dir = get_local_data_root() / "database"
        db_dir.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{(db_dir / 'ca_bharat.db').as_posix()}"
    elif local_only and (not allow_supabase) and not url.startswith("sqlite"):
        db_dir = get_local_data_root() / "database"
        db_dir.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{(db_dir / 'ca_bharat.db').as_posix()}"
    elif url.startswith("sqlite:///./") or url == "sqlite:///ca_bharat.db":
        rel = url.replace("sqlite:///", "", 1).lstrip("./")
        url = f"sqlite:///{(_BACKEND_DIR / rel).as_posix()}"
    # Render/Heroku sometimes provide postgres:// or postgres+<driver>:// which SQLAlchemy deprecated
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    elif url.startswith("postgres+"):
        url = url.replace("postgres+", "postgresql+", 1)
    # Supabase PostgreSQL requires SSL on external connections (for both postgresql:// and postgresql+driver://)
    is_pg = url.startswith("postgresql://") or url.startswith("postgresql+")
    if is_pg and (".supabase.co" in url or ".supabase.com" in url) and "sslmode=" not in url:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}sslmode=require"
    return url

DATABASE_URL = get_database_url()

# Configure engine based on database dialect
connect_args = {}
engine_kwargs = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False
    connect_args["timeout"] = 15
else:
    connect_args["connect_timeout"] = 10
    engine_kwargs["pool_size"] = 5
    engine_kwargs["max_overflow"] = 10
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    **engine_kwargs,
)

if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def _configure_sqlite_pragmas(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
        finally:
            cursor.close()
elif engine.dialect.name == "postgresql":
    @event.listens_for(engine, "connect")
    def _set_postgres_search_path(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(f'SET search_path TO "{POSTGRES_SCHEMA}", public')
        except Exception:
            try:
                cursor.execute("SET search_path TO public")
            except Exception:
                pass
        finally:
            cursor.close()
        dbapi_connection.commit()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    """FastAPI Dependency for database session injection"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def _run_migrations(engine):
    """Safely adds missing columns to existing SQLite/Postgres tables without data loss."""
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    
    if "uploaded_documents" in tables:
        existing_cols = {col["name"] for col in inspector.get_columns("uploaded_documents")}
        cols_to_add = [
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
        ]
        with engine.begin() as conn:
            for col_name, col_type in cols_to_add:
                if col_name not in existing_cols:
                    try:
                        conn.execute(text(f"ALTER TABLE uploaded_documents ADD COLUMN {col_name} {col_type}"))
                    except Exception as e:
                        print(f"Migration note for uploaded_documents.{col_name}: {e}")

            # Safe idempotent backfill of client_id, case_id, and extraction_engine for existing rows
            try:
                if "taxpayer_profiles" in tables:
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
            except Exception as e:
                print(f"Migration backfill note for uploaded_documents: {e}")

    if "reconciliation_items" in tables:
        existing_cols = {col["name"] for col in inspector.get_columns("reconciliation_items")}
        cols_to_add = [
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
        ]
        with engine.begin() as conn:
            for col_name, col_type in cols_to_add:
                if col_name not in existing_cols:
                    try:
                        conn.execute(text(f"ALTER TABLE reconciliation_items ADD COLUMN {col_name} {col_type}"))
                    except Exception as e:
                        print(f"Migration note for reconciliation_items.{col_name}: {e}")

    if "tax_computations" in tables:
        existing_cols = {col["name"] for col in inspector.get_columns("tax_computations")}
        cols_to_add = [
            ("client_id", "VARCHAR(64)"),
            ("case_id", "VARCHAR(64)"),
            ("data_source", "VARCHAR(64) DEFAULT 'VALIDATED_BACKEND_DOCUMENTS'"),
            ("validation_status", "VARCHAR(32) DEFAULT 'READY'"),
            ("validation_gate_json", "TEXT"),
            ("ca_approver", "VARCHAR(128)"),
            ("selected_itr_form", "VARCHAR(32) DEFAULT 'ITR-1'"),
            ("itr_selection_json", "TEXT"),
            ("filing_package_json", "TEXT"),
            ("ca_review_status", "VARCHAR(32) DEFAULT 'PENDING_CA_REVIEW'"),
            ("ca_return_reason", "TEXT"),
        ]
        with engine.begin() as conn:
            for col_name, col_type in cols_to_add:
                if col_name not in existing_cols:
                    try:
                        conn.execute(text(f"ALTER TABLE tax_computations ADD COLUMN {col_name} {col_type}"))
                    except Exception as e:
                        print(f"Migration note for tax_computations.{col_name}: {e}")

    if "taxpayer_profiles" in tables:
        existing_cols = {col["name"] for col in inspector.get_columns("taxpayer_profiles")}
        cols_to_add = [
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
        ]
        with engine.begin() as conn:
            for col_name, col_type in cols_to_add:
                if col_name not in existing_cols:
                    try:
                        conn.execute(text(f"ALTER TABLE taxpayer_profiles ADD COLUMN {col_name} {col_type}"))
                    except Exception as e:
                        print(f"Migration note for taxpayer_profiles.{col_name}: {e}")
            if engine.dialect.name == "postgresql":
                for widen_stmt in (
                    "ALTER TABLE taxpayer_profiles ALTER COLUMN recommended_itr TYPE VARCHAR(64)",
                    "ALTER TABLE tax_computations ALTER COLUMN selected_itr_form TYPE VARCHAR(64)",
                ):
                    try:
                        conn.execute(text(widen_stmt))
                    except Exception as e:
                        print(f"Migration column widen note: {e}")

def _backup_database_if_sqlite(migrations_pending: bool = False):
    """Takes a single rolling pre-migration backup inside backups/ when pending schema migrations exist."""
    if not migrations_pending:
        return
    db_url = get_database_url()
    if db_url.startswith("sqlite"):
        db_path = db_url.replace("sqlite:///", "").replace("sqlite://", "")
        if os.path.exists(db_path):
            try:
                import shutil
                backups_dir = get_local_data_root() / "backups"
                backups_dir.mkdir(parents=True, exist_ok=True)
                backup_path = backups_dir / f"{Path(db_path).stem}.pre_migration.bak"
                shutil.copy2(db_path, backup_path)
                print(f"[DB Safety] Pre-migration SQLite backup updated at {backup_path}")
            except Exception as e:
                print(f"[DB Safety] Warning during pre-migration backup: {e}")


def init_db():
    """Initializes all database tables, runs pending versioned migrations, and seeds defaults if needed."""
    from . import models
    from .migrations import run_versioned_migrations, has_pending_migrations

    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{POSTGRES_SCHEMA}"'))
            conn.execute(text(f'SET search_path TO "{POSTGRES_SCHEMA}"'))

    Base.metadata.create_all(bind=engine)
    try:
        pending = has_pending_migrations(engine)
        _backup_database_if_sqlite(migrations_pending=pending)
        run_versioned_migrations(engine)
    except Exception as e:
        print(f"Warning during DB migrations: {e}")
    from .seed import seed_initial_data
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
