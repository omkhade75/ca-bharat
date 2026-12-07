"""
Isolated Investor Demonstration Mode Routes (/api/demo)
Loads ONLY synthetic customer profiles from demo_data/CA_Bharat_AI_Demo_Data/*/profile.json
into explicitly tagged `is_synthetic_demo=True` DB rows.
NEVER reads `qa_expected/`, NEVER preloads extracted financial figures, and NEVER weakens
real 10-character PAN validation on `/api/clients`.
"""

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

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
    DBGeneratedArtifact,
    DBReconciliationItem,
    DBTaxCase,
    DBTaxComputation,
    DBUploadedDocument,
    DBUser,
)
from ..db.repository import TaxpayerRepository
from ..db.session import get_db
from ..models.client_models import DemoClientProfileView
from ..services.storage_service import secure_delete_file
from ..services.tenant_resolver import db_client_to_profile, ensure_tax_case_for_client
from .auth_context import (
    CA_PRIVILEGED_ROLES,
    ActorContext,
    require_authenticated_actor,
)

router = APIRouter(prefix="/api/demo", tags=["Investor Demo Mode (Isolated)"])


def _locate_demo_data_dir() -> Path:
    candidates = [
        Path(os.getenv("CA_BHARAT_DEMO_DATA_DIR", "")) if os.getenv("CA_BHARAT_DEMO_DATA_DIR") else None,
        Path(__file__).resolve().parents[3] / "demo_data" / "CA_Bharat_AI_Demo_Data",
        Path(__file__).resolve().parents[3] / "CA_Bharat_AI_Demo_Data",
        Path.cwd() / "demo_data" / "CA_Bharat_AI_Demo_Data",
        Path.cwd() / "CA_Bharat_AI_Demo_Data",
    ]
    for cand in candidates:
        if cand and cand.is_dir() and (cand / "manifest.json").is_file():
            return cand
    raise HTTPException(
        status_code=404,
        detail="CA_Bharat_AI_Demo_Data directory not found in workspace.",
    )


def _map_demo_profile_metadata(profile: Dict[str, Any]) -> Dict[str, Any]:
    cid = str(profile.get("id") or "").strip()
    taxpayer_type = str(profile.get("taxpayer_type") or "").lower()
    occ_raw = str(profile.get("occupation") or "").lower()
    income_sources = [str(x).lower() for x in (profile.get("income_sources") or [])]

    if "company" in taxpayer_type or cid == "03_company":
        legal_type = "COMPANY"
        occ_profile = None
        category = "Domestic Company (Private & Public Limited)"
        recommended_itr = "ITR-6"
    elif "shopkeeper" in occ_raw or "proprietor" in occ_raw or "business" in income_sources:
        legal_type = "INDIVIDUAL"
        occ_profile = "SHOPKEEPER_RETAIL"
        category = "Individual - Proprietorship / Multi-Income (Actual Profit)"
        recommended_itr = "ITR-3"
    elif cid == "05_consultant_property" or ("cloud" in occ_raw or "capital_gains" in income_sources):
        legal_type = "INDIVIDUAL"
        occ_profile = "CONSULTANT_CAPITAL_GAINS"
        category = "Individual - Consultant (44ADA), Capital Gains & Property"
        recommended_itr = "ITR-3"
    elif "student" in occ_raw or "freelance" in occ_raw or "profession" in income_sources:
        legal_type = "INDIVIDUAL"
        occ_profile = "STUDENT"
        category = "Individual - Student & Freelance Consultant"
        recommended_itr = "ITR-3"
    else:
        legal_type = "INDIVIDUAL"
        occ_profile = "SALARIED"
        category = "Individual - Salaried"
        recommended_itr = "ITR-1"

    return {
        "legal_type": legal_type,
        "occupation_profile": occ_profile,
        "category": category,
        "recommended_itr": recommended_itr,
        "residential_status": "NON_RESIDENT" if "non-resident" in taxpayer_type else "RESIDENT",
    }


def _build_initial_discovery_from_profile(profile: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    """Stores ONLY onboarding answers from profile.json — NEVER extracted document figures."""
    income_sources = set(profile.get("income_sources") or [])
    return {
        "assessment_year": profile.get("assessment_year", "2026-27"),
        "financial_year": profile.get("financial_year", "2025-26"),
        "income_sources": list(income_sources),
        "occupation": profile.get("occupation"),
        "accounting_basis": profile.get("accounting_basis"),
        "presumptive_election_note": profile.get("presumptive_election"),
        "regime_preference": profile.get("regime_preference"),
        "is_section_11_exempt": profile.get("is_section_11_exempt"),
        "company_id": profile.get("company_id"),
        "synthetic": True,
        "salary": {"hasIncome": "YES" if "salary" in income_sources else "NO"},
        "houseProperty": {"hasIncome": "YES" if "house_property" in income_sources else "NO"},
        "businessProfession": {
            "hasIncome": "YES" if ("business" in income_sources or "profession" in income_sources) else "NO",
            "presumptiveElection": "NONE",
            "caPresumptiveValidated": False,
        },
        "otherSources": {"hasIncome": "YES" if "interest" in income_sources else "NO"},
        "legalType": meta["legal_type"],
        "occupationProfile": meta["occupation_profile"],
    }


@router.get("/clients", response_model=List[DemoClientProfileView])
def list_demo_clients(
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Returns ONLY synthetic investor demo clients scoped strictly to actor.firm_id."""
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(status_code=403, detail="Investor Demo Sandbox is restricted to CA Partner and CA Staff.")
    repo = TaxpayerRepository(db)
    demo_rows = repo.get_demo_clients(firm_id=actor.firm_id)
    if actor.role == "CA_STAFF" and actor.assigned_client_ids:
        allowed = set(actor.assigned_client_ids)
        demo_rows = [c for c in demo_rows if c.id in allowed]
    return [db_client_to_profile(c, db) for c in demo_rows]


@router.post("/bootstrap", response_model=List[DemoClientProfileView])
def bootstrap_investor_demo_clients(
    case_key: Optional[str] = Query(None, description="Optional single synthetic demo case key (e.g. 02_shopkeeper)"),
    include_all: bool = Query(False, description="When true, includes the 5th Consultant + Capital Gains & Property case"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Creates isolated synthetic demo customer profiles (`DEMO-01`..`DEMO-05`) from `profile.json`
    under AY 2026-27 without preloading any extracted document numbers or QA results.
    """
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(status_code=403, detail="CA role required to initialize investor demo customers.")

    core_cases = ["01_salary", "02_shopkeeper", "03_company", "04_student"]
    all_cases = core_cases + ["05_consultant_property"]
    if case_key and case_key not in all_cases:
        raise HTTPException(status_code=400, detail=f"Invalid synthetic case_key '{case_key}'. Allowed: {all_cases}")

    demo_dir = _locate_demo_data_dir()
    repo = TaxpayerRepository(db)
    created_views: List[DemoClientProfileView] = []

    case_dirs = [case_key] if case_key else (all_cases if include_all else core_cases)
    for curr_key in case_dirs:
        pfile = demo_dir / curr_key / "profile.json"
        if not pfile.is_file():
            continue
        profile = json.loads(pfile.read_text(encoding="utf-8"))
        taxpayer_id = str(profile.get("taxpayer_id") or f"DEMO-{curr_key[:2]}").strip().upper()
        meta = _map_demo_profile_metadata(profile)
        discovery = _build_initial_discovery_from_profile(profile, meta)

        stable_client_id = f"demo-{actor.firm_id[:12]}-{curr_key}"
        existing = (
            db.query(DBClientProfile)
            .filter(
                DBClientProfile.firm_id == actor.firm_id,
                DBClientProfile.pan == taxpayer_id,
            )
            .first()
        )
        client_id = existing.id if existing else stable_client_id

        db_payload = {
            "id": client_id,
            "firm_id": actor.firm_id,
            "pan": taxpayer_id,
            "name": profile.get("name") or taxpayer_id,
            "legal_type": meta["legal_type"],
            "occupation_profile": meta["occupation_profile"],
            "residential_status": meta["residential_status"],
            "address_line": profile.get("address"),
            "registered_office_address": profile.get("address") if meta["legal_type"] == "COMPANY" else None,
            "employer_or_trade_name": profile.get("employer") or (profile.get("name") if meta["legal_type"] in ("COMPANY",) else None),
            "entity_reg_no": profile.get("company_id"),
            "category": meta["category"],
            "tier": "Demo",
            "recommended_itr": meta["recommended_itr"],
            "bank_account_no": profile.get("bank_account"),
            "bank_ifsc": None,
            "bank_name": "Synthetic Demo Bank" if profile.get("bank_account") else None,
            "discovery_json": json.dumps(discovery),
            "status": "DOCUMENTS_PENDING",
            "is_synthetic_demo": True,
            "synthetic_case_key": curr_key,
        }
        saved_db = repo.create_or_update_client(db_payload)

        # Ensure isolated synthetic AY 2026-27 TaxCase exists cleanly
        tc = ensure_tax_case_for_client(
            db=db,
            client_id=saved_db.id,
            client_pan=saved_db.pan,
            firm_id=actor.firm_id,
            selected_itr_form=meta["recommended_itr"],
            assessment_year=profile.get("assessment_year", "2026-27"),
            is_synthetic_demo=True,
            synthetic_case_key=curr_key,
        )

        # Ensure DPDP test consent placeholder row exists cleanly
        existing_consent = (
            db.query(DBDPDPConsent)
            .filter(DBDPDPConsent.firm_id == actor.firm_id, DBDPDPConsent.pan == saved_db.pan)
            .first()
        )
        if not existing_consent:
            db.add(
                DBDPDPConsent(
                    id=f"cst-{saved_db.id[:28]}",
                    firm_id=actor.firm_id,
                    client_id=saved_db.id,
                    pan=saved_db.pan,
                    client_name=saved_db.name,
                    purpose=f"Synthetic investor demonstration only ({profile.get('consent') or 'synthetic testing only'})",
                    ip_address="127.0.0.1",
                    verification_mode="SYNTHETIC_DEMO",
                    status="ACTIVE",
                    granted_at=datetime.now(timezone.utc).isoformat(),
                    expires_at="2027-03-31",
                )
            )
            db.commit()

        if actor.role == "CA_STAFF":
            exists_assign = (
                db.query(DBCaseAssignment)
                .filter(DBCaseAssignment.case_id == tc.id, DBCaseAssignment.user_id == actor.actor_id)
                .first()
            )
            if not exists_assign:
                db.add(
                    DBCaseAssignment(
                        id=f"assign-{uuid.uuid4().hex[:10]}",
                        firm_id=actor.firm_id,
                        case_id=tc.id,
                        client_id=saved_db.id,
                        user_id=actor.actor_id,
                        assignment_role="STAFF",
                        assigned_by=actor.actor_name,
                    )
                )
                db.commit()

        created_views.append(db_client_to_profile(saved_db, db))

    repo.add_audit_log(
        firm_id=actor.firm_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="INVESTOR_DEMO_BOOTSTRAPPED",
        details=f"Initialized {len(created_views)} isolated synthetic demo customer profiles for AY 2026-27 (zero preloaded financials).",
        category="Investor Demo",
    )
    return created_views


@router.post("/reset", response_model=List[DemoClientProfileView])
def reset_investor_demo_clients(
    case_key: Optional[str] = Query(None, description="Optional single synthetic demo case key to reset exclusively"),
    include_all: bool = Query(False, description="When true, includes Case 05 when recreating demo cases"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Wipes synthetic demo data (`is_synthetic_demo=True`) for actor.firm_id (optionally filtered to one case_key) and recreates fresh empty demo cases."""
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(status_code=403, detail="CA role required to reset investor demo workspace.")

    valid_cases = {"01_salary", "02_shopkeeper", "03_company", "04_student", "05_consultant_property"}
    if case_key and case_key not in valid_cases:
        raise HTTPException(status_code=400, detail=f"Invalid synthetic case_key '{case_key}'.")

    q = db.query(DBClientProfile).filter(
        DBClientProfile.firm_id == actor.firm_id,
        DBClientProfile.is_synthetic_demo == True,
    )
    if case_key:
        q = q.filter(DBClientProfile.synthetic_case_key == case_key)
    demo_clients = q.all()
    demo_client_ids = [c.id for c in demo_clients]
    if demo_client_ids:
        demo_case_ids = [
            tc.id
            for tc in db.query(DBTaxCase)
            .filter(DBTaxCase.firm_id == actor.firm_id, DBTaxCase.client_id.in_(demo_client_ids))
            .all()
        ]
        # Clean stored vault files for demo docs safely (remove dependent child rows first for FK integrity)
        docs = (
            db.query(DBUploadedDocument)
            .filter(DBUploadedDocument.firm_id == actor.firm_id, DBUploadedDocument.client_id.in_(demo_client_ids))
            .all()
        )
        demo_doc_ids = [d.id for d in docs]
        if demo_doc_ids:
            db.query(DBExtractionJob).filter(DBExtractionJob.document_id.in_(demo_doc_ids)).delete(synchronize_session=False)
            db.query(DBDocumentVersion).filter(DBDocumentVersion.document_id.in_(demo_doc_ids)).delete(synchronize_session=False)
            db.query(DBGeneratedArtifact).filter(DBGeneratedArtifact.source_document_id.in_(demo_doc_ids)).delete(synchronize_session=False)
        db.query(DBExtractionJob).filter(DBExtractionJob.client_id.in_(demo_client_ids)).delete(synchronize_session=False)
        db.query(DBDocumentVersion).filter(DBDocumentVersion.client_id.in_(demo_client_ids)).delete(synchronize_session=False)
        db.query(DBGeneratedArtifact).filter(DBGeneratedArtifact.client_id.in_(demo_client_ids)).delete(synchronize_session=False)
        for d in docs:
            if d.storage_path:
                secure_delete_file(d.storage_path)
            if getattr(d, "extracted_json_path", None):
                secure_delete_file(d.extracted_json_path)
            db.delete(d)
        db.flush()

        if demo_case_ids:
            canon_ids = [
                c.id
                for c in db.query(DBCanonicalTaxCase)
                .filter(DBCanonicalTaxCase.case_id.in_(demo_case_ids))
                .all()
            ]
            if canon_ids:
                db.query(DBCanonicalFieldAudit).filter(DBCanonicalFieldAudit.canonical_case_id.in_(canon_ids)).delete(synchronize_session=False)
                db.query(DBCanonicalFieldEntry).filter(DBCanonicalFieldEntry.canonical_case_id.in_(canon_ids)).delete(synchronize_session=False)
            db.query(DBClientClarification).filter(DBClientClarification.case_id.in_(demo_case_ids)).delete(synchronize_session=False)
            db.query(DBFilingApproval).filter(DBFilingApproval.case_id.in_(demo_case_ids)).delete(synchronize_session=False)
            db.query(DBFilingLifecycleEvent).filter(DBFilingLifecycleEvent.case_id.in_(demo_case_ids)).delete(synchronize_session=False)
            db.query(DBFilingAcknowledgement).filter(DBFilingAcknowledgement.case_id.in_(demo_case_ids)).delete(synchronize_session=False)
            db.query(DBCanonicalTaxCase).filter(DBCanonicalTaxCase.case_id.in_(demo_case_ids)).delete(synchronize_session=False)
            db.query(DBCaseAssignment).filter(DBCaseAssignment.case_id.in_(demo_case_ids)).delete(synchronize_session=False)

        db.query(DBUser).filter(DBUser.firm_id == actor.firm_id, DBUser.linked_client_id.in_(demo_client_ids)).update({"linked_client_id": None}, synchronize_session=False)
        db.query(DBClientInvitation).filter(DBClientInvitation.firm_id == actor.firm_id, DBClientInvitation.client_id.in_(demo_client_ids)).delete(synchronize_session=False)
        db.query(DBReconciliationItem).filter(DBReconciliationItem.firm_id == actor.firm_id, DBReconciliationItem.client_id.in_(demo_client_ids)).delete(synchronize_session=False)
        db.query(DBTaxComputation).filter(DBTaxComputation.firm_id == actor.firm_id, DBTaxComputation.client_id.in_(demo_client_ids)).delete(synchronize_session=False)
        db.query(DBDPDPConsent).filter(DBDPDPConsent.firm_id == actor.firm_id, DBDPDPConsent.client_id.in_(demo_client_ids)).delete(synchronize_session=False)
        db.query(DBTaxCase).filter(DBTaxCase.firm_id == actor.firm_id, DBTaxCase.client_id.in_(demo_client_ids)).delete(synchronize_session=False)
        db.query(DBClientProfile).filter(DBClientProfile.id.in_(demo_client_ids)).delete(synchronize_session=False)
        db.commit()

    bootstrap_investor_demo_clients(case_key=case_key, include_all=include_all, actor=actor, db=db)
    return list_demo_clients(actor=actor, db=db)


@router.get("/manifest")
def get_demo_dataset_manifest(
    actor: ActorContext = Depends(require_authenticated_actor),
):
    """Lists synthetic source document paths from `manifest.json` (NEVER returns `qa_expected` or precomputed numbers)."""
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(status_code=403, detail="CA role required to access demo dataset manifest.")
    demo_dir = _locate_demo_data_dir()
    entries = json.loads((demo_dir / "manifest.json").read_text(encoding="utf-8"))
    safe_entries = [
        e for e in entries if isinstance(e, dict) and not str(e.get("file", "")).startswith("qa_expected")
    ]
    return {"dataset_root": "CA_Bharat_AI_Demo_Data", "files": safe_entries}


@router.get("/sample-file")
def download_demo_source_file(
    relative_path: str = Query(..., description="Relative file path inside manifest.json (excluding qa_expected)"),
    actor: ActorContext = Depends(require_authenticated_actor),
):
    """Streams an unparsed synthetic source document so a demonstrator can upload it into the live extraction pipeline."""
    if actor.role not in CA_PRIVILEGED_ROLES:
        raise HTTPException(status_code=403, detail="CA role required.")
    norm = relative_path.replace("\\", "/").lstrip("/")
    if ".." in norm or norm.startswith("qa_expected"):
        raise HTTPException(status_code=403, detail="Invalid or restricted path.")
    demo_dir = _locate_demo_data_dir()
    target = (demo_dir / norm).resolve()
    if not str(target).startswith(str(demo_dir.resolve())) or not target.is_file():
        raise HTTPException(status_code=404, detail="Sample file not found.")
    return FileResponse(path=str(target), filename=target.name)
