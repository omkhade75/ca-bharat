"""
Document Intelligence & Zero-LLM Extraction API Routes (Legacy Direct Endpoints)
Handles Form 16, Form 26AS, and AIS/TIS with coordinate bounding box citations.
Enforces authentication, CA role checks, multi-firm tenancy, and client ownership validation.
"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
import shutil
import tempfile
import os
from sqlalchemy.orm import Session
from ..db.session import get_db
from ..models.document_models import ExtractionResult
from ..parsers.form16_parser import Form16Parser
from ..parsers.form26as_parser import Form26ASParser
from ..parsers.ais_tis_parser import AISTISParser
from ..services.case_manager import case_manager
from ..services.tenant_resolver import resolve_authorized_client
from .auth_context import ActorContext, require_authenticated_actor

router = APIRouter(prefix="/api/extract", tags=["Document Intelligence Extraction"])

MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024


async def _write_bounded_temp_pdf(file: UploadFile) -> str:
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Cannot extract empty PDF file.")
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds maximum allowed limit of 25MB.")
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(content)
        return tmp.name


def _verify_legacy_extract_access(db: Session, actor: ActorContext, client_pan: str) -> str:
    pan_upper = client_pan.upper()
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        pan=pan_upper,
        require_ca_role=True,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Taxpayer with PAN {pan_upper} not found.")
    return pan_upper


@router.post("/form16", response_model=ExtractionResult)
async def extract_form16(
    file: UploadFile = File(...),
    client_pan: str = Form("ABCPA1092F"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Uploads Form 16 PDF and runs zero-LLM deterministic extraction with coordinate citations."""
    pan_upper = _verify_legacy_extract_access(db, actor, client_pan)
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF format is supported for Form 16.")

    tmp_path = await _write_bounded_temp_pdf(file)

    try:
        parser = Form16Parser()
        result = parser.parse(tmp_path, file_name=file.filename or "Form16.pdf")
        if pan_upper not in case_manager.documents:
            case_manager.documents[pan_upper] = []
        case_manager.documents[pan_upper].append(result.model_dump())

        case_manager.log_event(
            actor=f"{actor.actor_name} ({actor.role})",
            action="FORM_16_EXTRACTED",
            details=f"Extracted Form 16 for PAN {pan_upper} with {len(result.citations)} coordinate citations.",
            pan=pan_upper,
        )
        return result
    finally:
        from ..services.storage_service import secure_delete_file
        secure_delete_file(tmp_path)


@router.post("/form26as", response_model=ExtractionResult)
async def extract_form26as(
    file: UploadFile = File(...),
    client_pan: str = Form("ABCPA1092F"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Uploads Form 26AS (TRACES) PDF and extracts Part I, Part II TDS, and Part IV Advance Tax."""
    pan_upper = _verify_legacy_extract_access(db, actor, client_pan)
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF format is supported for Form 26AS.")

    tmp_path = await _write_bounded_temp_pdf(file)

    try:
        parser = Form26ASParser()
        result = parser.parse(tmp_path, file_name=file.filename or "Form26AS.pdf")
        if pan_upper not in case_manager.documents:
            case_manager.documents[pan_upper] = []
        case_manager.documents[pan_upper].append(result.model_dump())

        case_manager.log_event(
            actor=f"{actor.actor_name} ({actor.role})",
            action="FORM_26AS_EXTRACTED",
            details=f"Extracted Form 26AS for PAN {pan_upper} with TRACES TDS credit verification.",
            pan=pan_upper,
        )
        return result
    finally:
        from ..services.storage_service import secure_delete_file
        secure_delete_file(tmp_path)


@router.post("/ais-tis", response_model=ExtractionResult)
async def extract_ais_tis(
    file: UploadFile = File(...),
    client_pan: str = Form("ABCPA1092F"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Uploads AIS / TIS PDF and extracts SFT transactions, interest, and dividends."""
    pan_upper = _verify_legacy_extract_access(db, actor, client_pan)
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF format is supported for AIS/TIS.")

    tmp_path = await _write_bounded_temp_pdf(file)

    try:
        parser = AISTISParser()
        result = parser.parse(tmp_path, file_name=file.filename or "AIS_TIS.pdf")
        if pan_upper not in case_manager.documents:
            case_manager.documents[pan_upper] = []
        case_manager.documents[pan_upper].append(result.model_dump())

        case_manager.log_event(
            actor=f"{actor.actor_name} ({actor.role})",
            action="AIS_TIS_EXTRACTED",
            details=f"Extracted AIS/TIS for PAN {pan_upper} with SFT interest & dividend discovery.",
            pan=pan_upper,
        )
        return result
    finally:
        from ..services.storage_service import secure_delete_file
        secure_delete_file(tmp_path)
