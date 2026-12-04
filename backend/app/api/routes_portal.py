"""
Dedicated Client Self-Service Portal API Routes (/api/portal)
Hard isolation:
- Restricted to CLIENT role (returns own record/cases only).
- Serializers strictly omit internal CA notes, partner return reasons, internal risk flags,
  staff assignments, and firm-wide audit streams.
"""

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, Response
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..db.models import (
    DBFirm,
    DBClientProfile,
    DBClientInvitation,
    DBTaxCase,
    DBCanonicalTaxCase,
    DBUploadedDocument,
    DBTaxComputation,
    DBDPDPConsent,
    DBClientClarification,
)
from ..db.repository import TaxpayerRepository
from ..models.canonical_models import ClientClarificationPortalView
from ..services.canonical_service import CanonicalTaxCaseService
from ..services.filing_lifecycle import FilingGovernanceLifecycleService
from ..services.storage_service import (
    PrivateStorageService,
    StorageIntegrityError,
    get_firm_retention_policy,
    sanitize_filename,
)
from ..api.routes_documents import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE_BYTES,
    _build_client_unlock_passwords,
    extract_document_bytes,
)
from .auth_context import ActorContext, require_authenticated_actor, assert_client_case_access

router = APIRouter(prefix="/api/portal", tags=["Client Self-Service Portal"])


class ClientPortalDocumentView(BaseModel):
    id: str
    filename: str
    category: str
    page_count: int
    processing_status: str
    verification_badge: str
    uploaded_at: str


class ClientPortalTaxSummary(BaseModel):
    recommended_itr_form: str
    recommended_regime: str
    gross_total_income: float
    new_regime_tax: float
    old_regime_tax: float
    tds_credits: float
    refund_due: float
    balance_payable: float
    filing_ready: bool


class ClientPortalCaseSummary(BaseModel):
    case_id: str
    firm_name: str
    client_id: str
    client_name: str
    pan: str
    assessment_year: str
    period_type: str
    statutory_version_id: str
    workflow_status: str
    client_status_label: str
    consent_status: str
    consent_granted_at: Optional[str] = None
    personal_info: Dict[str, Any]
    bank_details: Dict[str, Any]
    documents: List[ClientPortalDocumentView]
    tax_summary: Optional[ClientPortalTaxSummary] = None
    occupation_profile: str = "SALARIED"
    tax_questionnaire: Dict[str, Any] = Field(default_factory=dict)
    document_checklist: List[Dict[str, Any]] = Field(default_factory=list)
    pending_actions: List[str]
    clarifications: List[ClientClarificationPortalView] = []
    missing_prompts: List[Dict[str, Any]] = []
    filing_lifecycle: Optional[Dict[str, Any]] = None


class ClientClarificationSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    response_text: str = Field(..., min_length=1, max_length=2000)
    submitted_value: Optional[Any] = None


class PortalIncomeConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    updates: Dict[str, Any]
    note: Optional[str] = Field(None, max_length=500)


class PortalProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Optional[str] = Field(None, max_length=128)
    mobile: Optional[str] = Field(None, max_length=20)
    dob_or_doi: Optional[str] = Field(None, max_length=32)
    father_name: Optional[str] = Field(None, max_length=128)
    address_line: Optional[str] = Field(None, max_length=256)
    city: Optional[str] = Field(None, max_length=64)
    state_code: Optional[str] = Field(None, max_length=8)
    pin_code: Optional[str] = Field(None, max_length=12)
    bank_name: Optional[str] = Field(None, max_length=64)
    bank_ifsc: Optional[str] = Field(None, max_length=16)
    bank_account_no: Optional[str] = Field(None, max_length=32)
    bank_account_type: Optional[str] = Field(None, max_length=16)


class PortalQuestionnaireRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    occupation_profile: str = Field(default="SALARIED", max_length=48)
    has_salary_income: Optional[bool] = None
    has_business_income: Optional[bool] = None
    gst_registered: Optional[bool] = None
    gross_turnover: Optional[float] = Field(None, ge=0.0)
    digital_upi_receipts: Optional[float] = Field(None, ge=0.0)
    cash_receipts: Optional[float] = Field(None, ge=0.0)
    savings_interest: Optional[float] = Field(None, ge=0.0)
    fd_interest: Optional[float] = Field(None, ge=0.0)
    dividend_income: Optional[float] = Field(None, ge=0.0)
    gross_rent_received: Optional[float] = Field(None, ge=0.0)
    home_loan_interest_24b: Optional[float] = Field(None, ge=0.0)
    sec_80c: Optional[float] = Field(None, ge=0.0)
    sec_80d_health: Optional[float] = Field(None, ge=0.0)
    sec_80ccd_1b_nps: Optional[float] = Field(None, ge=0.0)
    is_director: Optional[bool] = None
    holds_unlisted_equity: Optional[bool] = None
    has_foreign_assets: Optional[bool] = None
    notes: Optional[str] = Field(None, max_length=1000)


class PortalConsentRequest(BaseModel):
    purpose: str = "Direct Tax Return Preparation, TRACES/AIS Verification & Official Portal Filing"
    otp_confirmed: bool = True


def _require_client_actor(actor: ActorContext) -> None:
    if actor.role != "CLIENT":
        raise HTTPException(
            status_code=403,
            detail="Client Portal routes are dedicated exclusively to authenticated CLIENT taxpayers.",
        )


def _friendly_client_status(case: DBTaxCase, docs: List[DBUploadedDocument], consent_active: bool) -> tuple[str, List[str]]:
    pending: List[str] = []
    if not consent_active:
        pending.append("Grant DPDP Act digital consent to authorize CA return preparation.")
    if len(docs) == 0:
        pending.append("Upload requested statutory PDFs (Form 16 / Bank Statements / 26AS / AIS).")

    status = case.workflow_status or "DOCUMENTS_PENDING"
    if case.ca_review_status == "CA_APPROVED":
        return "CA Partner Approved — Ready for Filing", pending
    if len(docs) == 0 or status == "DOCUMENTS_PENDING":
        return "Waiting for Your Documents", pending
    if status == "DISCREPANCIES_FOUND":
        pending.append("Your CA is reviewing document differences and will notify you if clarification is needed.")
        return "Under CA Verification", pending
    return "In Preparation by Your CA", pending


def _build_portal_document_checklist(
    occupation_profile: str,
    docs: List[DBUploadedDocument],
    discovery: Dict[str, Any],
) -> List[Dict[str, Any]]:
    prof = (occupation_profile or "SALARIED").upper()
    if prof == "SHOPKEEPER_RETAIL":
        specs = [
            ("BUSINESS_RECORD", "Annual Sales Tally / Daybook Summary", "Summary of total yearly shop sales (UPI/bank + cash) for Sec 44AD calculation.", True),
            ("BANK_STATEMENT", "Business Bank Statement (Apr 1 - Mar 31)", "Current or savings bank account showing UPI/merchant settlements.", True),
            ("GST_RETURN", "GST Annual / GSTR-3B Summary (if registered)", "Required if GST turnover registration applies to your shop.", bool(discovery.get("gst_registered"))),
            ("AIS", "Income Tax AIS / TIS Statement", "Verifies bank interest, TCS, and high-value reporting before filing.", True),
        ]
    elif prof == "FREELANCER_PROFESSIONAL":
        specs = [
            ("FORM_26AS", "TRACES Form 26AS (Sec 194J TDS)", "Confirms client tax deductions credited to your PAN.", True),
            ("AIS", "Income Tax AIS / TIS Statement", "Cross-checks client payments, bank interest, and dividends.", True),
            ("BANK_STATEMENT", "Professional Bank Statement", "Full year statement of consulting/fee receipts for Sec 44ADA.", True),
            ("BUSINESS_RECORD", "Fee Invoices / Receipts Summary", "Invoice total supporting Sec 44ADA 50% presumptive claim.", False),
        ]
    else:
        specs = [
            ("FORM_16", "Employer Form 16 (Part A & Part B)", "Salary certificate issued by your employer(s) after May.", True),
            ("FORM_26AS", "TRACES Form 26AS Tax Credit Statement", "Confirms salary and bank TDS actually deposited with the Government.", True),
            ("AIS", "Income Tax AIS / TIS Statement", "Annual Information Statement showing bank interest, dividends, and market sales.", True),
            ("INVESTMENT_PROOF", "80C / 80D / Home Loan Proofs (Optional)", "Required if claiming deductions under the Old Tax Regime.", False),
        ]

    checklist: List[Dict[str, Any]] = []
    for cat, title, desc, required in specs:
        matched_docs = [
            d for d in docs
            if (d.category or "").upper() == cat
            or (cat == "AIS" and (d.category or "").upper() in ("AIS", "TIS", "AIS_TIS"))
        ]
        if any(d.ca_review_status == "VERIFIED" for d in matched_docs):
            item_status = "VERIFIED"
        elif any(d.ca_review_status == "REJECTED" for d in matched_docs):
            item_status = "REUPLOAD_REQUESTED"
        elif matched_docs:
            item_status = "UPLOADED"
        else:
            item_status = "MISSING"

        checklist.append(
            {
                "category": cat,
                "title": title,
                "description": desc,
                "required": required,
                "status": item_status,
                "matching_doc_ids": [d.id for d in matched_docs],
            }
        )
    return checklist


def _build_portal_case_summary(db: Session, tax_case: DBTaxCase) -> ClientPortalCaseSummary:
    client = db.query(DBClientProfile).filter(DBClientProfile.id == tax_case.client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client record not found.")

    firm = db.query(DBFirm).filter(DBFirm.id == tax_case.firm_id).first()
    docs = (
        db.query(DBUploadedDocument)
        .filter(
            DBUploadedDocument.client_id == tax_case.client_id,
            DBUploadedDocument.firm_id == tax_case.firm_id,
            (DBUploadedDocument.case_id == tax_case.id) | (DBUploadedDocument.case_id.is_(None)),
        )
        .order_by(DBUploadedDocument.uploaded_at.desc())
        .all()
    )
    consent = (
        db.query(DBDPDPConsent)
        .filter(
            DBDPDPConsent.pan == tax_case.client_pan,
            DBDPDPConsent.firm_id == tax_case.firm_id,
            (DBDPDPConsent.case_id == tax_case.id) | (DBDPDPConsent.case_id.is_(None)),
        )
        .order_by(DBDPDPConsent.granted_at.desc())
        .first()
    )
    comp = (
        db.query(DBTaxComputation)
        .filter(
            DBTaxComputation.client_id == tax_case.client_id,
            DBTaxComputation.firm_id == tax_case.firm_id,
            (DBTaxComputation.case_id == tax_case.id)
            | ((DBTaxComputation.case_id.is_(None)) & (DBTaxComputation.ay == tax_case.assessment_year)),
        )
        .order_by(DBTaxComputation.created_at.desc())
        .first()
    )
    canon = (
        db.query(DBCanonicalTaxCase)
        .filter(DBCanonicalTaxCase.case_id == tax_case.id, DBCanonicalTaxCase.firm_id == tax_case.firm_id)
        .first()
    )

    discovery: Dict[str, Any] = {}
    if client.discovery_json:
        try:
            discovery = json.loads(client.discovery_json) or {}
        except Exception:
            discovery = {}

    consent_active = bool(consent and consent.status == "ACTIVE")
    status_label, pending_actions = _friendly_client_status(tax_case, docs, consent_active)

    if not client.father_name or not client.address_line or not client.pin_code:
        pending_actions.append("Complete your father's name and residential PIN/address for ITR Verification.")
    if not client.bank_ifsc or not client.bank_account_no:
        pending_actions.append("Confirm your refund bank account and IFSC code.")

    doc_views = [
        ClientPortalDocumentView(
            id=d.id,
            filename=d.filename,
            category=d.category,
            page_count=d.page_count or 1,
            processing_status=d.processing_status or "PARSED",
            verification_badge=(
                "Accepted" if d.ca_review_status == "VERIFIED" else ("Action Requested" if d.ca_review_status == "REJECTED" else "Submitted")
            ),
            uploaded_at=d.uploaded_at.isoformat() if d.uploaded_at else "",
        )
        for d in docs
    ]

    tax_summary = None
    if comp:
        tax_summary = ClientPortalTaxSummary(
            recommended_itr_form=comp.selected_itr_form or tax_case.selected_itr_form or "ITR-1",
            recommended_regime=comp.recommended_regime or "New Regime",
            gross_total_income=float(comp.gross_total_income or 0.0),
            new_regime_tax=float(comp.new_regime_tax or 0.0),
            old_regime_tax=float(comp.old_regime_tax or 0.0),
            tds_credits=float(comp.tds_credits or 0.0),
            refund_due=float(comp.refund_due or 0.0),
            balance_payable=float(comp.balance_payable or 0.0),
            filing_ready=bool(comp.is_ca_approved),
        )
    elif canon and canon.canonical_payload_json:
        try:
            cp = json.loads(canon.canonical_payload_json) or {}
            tc_block = cp.get("tax_computation") or {}
            tp_block = cp.get("taxes_paid") or {}
            gti = float(tc_block.get("gross_total_income") or 0.0)
            if gti > 0 or tc_block.get("chosen_tax_liability"):
                tax_summary = ClientPortalTaxSummary(
                    recommended_itr_form=canon.selected_itr_form or tax_case.selected_itr_form or "ITR-1 (Sahaj)",
                    recommended_regime=str(tc_block.get("chosen_regime") or "NEW_REGIME_115BAC"),
                    gross_total_income=gti,
                    new_regime_tax=float(tc_block.get("chosen_tax_liability") or 0.0),
                    old_regime_tax=float(tc_block.get("chosen_tax_liability") or 0.0),
                    tds_credits=float(tp_block.get("total_taxes_paid") or 0.0),
                    refund_due=float(tc_block.get("refund_due") or 0.0),
                    balance_payable=float(tc_block.get("net_tax_payable") or 0.0),
                    filing_ready=bool(canon.filing_status in ("CA_APPROVED", "READY_FOR_FILING", "EXPORTED_FOR_OFFLINE_UTILITY", "EXTERNALLY_SUBMITTED", "AWAITING_VERIFICATION", "VERIFIED_ON_TIME", "VERIFIED_LATE", "CONDONATION_PENDING")),
                )
        except Exception:
            pass

    clarifs = CanonicalTaxCaseService.get_sanitized_clarifications_for_portal(
        db=db, firm_id=tax_case.firm_id, case_id=tax_case.id
    )
    open_clarifs = [c for c in clarifs if c.status == "OPEN"]
    for oc in open_clarifs:
        pending_actions.append(f"Clarification Requested: {oc.question_title}")

    checklist = _build_portal_document_checklist(
        occupation_profile=client.occupation_profile or "SALARIED",
        docs=docs,
        discovery=discovery,
    )

    missing_prompts: List[Dict[str, Any]] = []
    if not client.dob_or_doi:
        missing_prompts.append(
            {"field_path": "personal_info.dob_or_doi", "label": "Date of Birth / Incorporation", "prompt": "Enter your Date of Birth (YYYY-MM-DD)."}
        )
    if not (client.father_name or client.karta_name):
        missing_prompts.append(
            {"field_path": "personal_info.father_name", "label": "Father's Name", "prompt": "Enter father's full name as on PAN for ITR verification."}
        )
    if not (client.address_line or client.registered_office_address) or not client.pin_code:
        missing_prompts.append(
            {"field_path": "personal_info.address_line", "label": "Residential Address & PIN Code", "prompt": "Provide flat/street address, city, state code, and 6-digit PIN code."}
        )
    if not client.bank_ifsc or not client.bank_account_no:
        missing_prompts.append(
            {"field_path": "bank_details.ifsc_code", "label": "Refund Bank IFSC & Account", "prompt": "Confirm your pre-validated bank account & IFSC code above."}
        )
    for chk in checklist:
        if chk["required"] and chk["status"] == "MISSING":
            missing_prompts.append(
                {
                    "field_path": f"document.{chk['category']}",
                    "label": chk["title"],
                    "prompt": f"Please upload {chk['title']}: {chk['description']}",
                }
            )

    return ClientPortalCaseSummary(
        case_id=tax_case.id,
        firm_name=firm.name if firm else "Chartered Accountant Firm",
        client_id=client.id,
        client_name=client.name,
        pan=client.pan,
        assessment_year=tax_case.assessment_year,
        period_type=tax_case.period_type,
        statutory_version_id=tax_case.statutory_version_id,
        workflow_status=tax_case.workflow_status,
        client_status_label=status_label,
        consent_status=consent.status if consent else "PENDING",
        consent_granted_at=consent.granted_at if consent else None,
        personal_info={
            "email": client.email or "",
            "mobile": client.mobile or "",
            "dob_or_doi": client.dob_or_doi or "",
            "father_name": client.father_name or client.karta_name or "",
            "address_line": client.address_line or client.registered_office_address or "",
            "city": client.city or "",
            "state_code": client.state_code or "27",
            "pin_code": client.pin_code or "",
            "legal_type": client.legal_type or "INDIVIDUAL",
            "residential_status": client.residential_status or "RESIDENT",
        },
        bank_details={
            "bank_name": client.bank_name or "",
            "ifsc_code": client.bank_ifsc or "",
            "account_number": client.bank_account_no or "",
            "account_type": client.bank_account_type or "SB",
        },
        documents=doc_views,
        tax_summary=tax_summary,
        occupation_profile=client.occupation_profile or "SALARIED",
        tax_questionnaire=discovery,
        document_checklist=checklist,
        pending_actions=pending_actions,
        clarifications=clarifs,
        missing_prompts=missing_prompts,
        filing_lifecycle=FilingGovernanceLifecycleService.get_portal_lifecycle_summary(db, tax_case.firm_id, tax_case.id),
    )


@router.get("/me")
def get_portal_me(
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Returns client's own taxpayer identity and list of their own tax cases."""
    _require_client_actor(actor)
    if not actor.linked_client_id:
        raise HTTPException(status_code=403, detail="No taxpayer profile linked to this portal login.")

    client = (
        db.query(DBClientProfile)
        .filter(DBClientProfile.id == actor.linked_client_id, DBClientProfile.firm_id == actor.firm_id)
        .first()
    )
    if not client:
        raise HTTPException(status_code=404, detail="Linked taxpayer profile not found.")

    firm = db.query(DBFirm).filter(DBFirm.id == actor.firm_id).first()
    cases = (
        db.query(DBTaxCase)
        .filter(DBTaxCase.client_id == client.id, DBTaxCase.firm_id == actor.firm_id)
        .order_by(DBTaxCase.created_at.desc())
        .all()
    )
    return {
        "actor_name": actor.actor_name,
        "client_id": client.id,
        "name": client.name,
        "pan": client.pan,
        "firm_name": firm.name if firm else "Chartered Accountant Firm",
        "cases": [
            {
                "case_id": c.id,
                "assessment_year": c.assessment_year,
                "statutory_version_id": c.statutory_version_id,
                "selected_itr_form": c.selected_itr_form,
                "workflow_status": c.workflow_status,
                "ca_review_status": "APPROVED" if c.ca_review_status == "CA_APPROVED" else "IN_PROGRESS",
            }
            for c in cases
        ],
    }


@router.get("/cases/{case_id}", response_model=ClientPortalCaseSummary)
def get_portal_case_summary(
    case_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Returns client-safe tax case view (strips all CA internal notes & audit controls)."""
    _require_client_actor(actor)
    tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tax_case:
        raise HTTPException(status_code=404, detail="Tax case not found.")

    assert_client_case_access(
        actor,
        target_client_id=tax_case.client_id,
        target_case_id=tax_case.id,
        target_firm_id=tax_case.firm_id,
        require_ca_role=False,
    )
    return _build_portal_case_summary(db, tax_case)


@router.put("/cases/{case_id}/profile")
def update_portal_personal_bank_info(
    case_id: str,
    payload: PortalProfileUpdateRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Client updates and confirms personal contact and bank refund mandate details."""
    _require_client_actor(actor)
    tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tax_case:
        raise HTTPException(status_code=404, detail="Tax case not found.")

    assert_client_case_access(
        actor,
        target_client_id=tax_case.client_id,
        target_case_id=tax_case.id,
        target_firm_id=tax_case.firm_id,
        require_ca_role=False,
    )

    client = db.query(DBClientProfile).filter(DBClientProfile.id == tax_case.client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client record not found.")

    if payload.email is not None:
        clean_email = payload.email.strip()
        if clean_email and "@" not in clean_email:
            raise HTTPException(status_code=400, detail="Valid email address is required.")
        client.email = clean_email
    if payload.mobile is not None:
        client.mobile = payload.mobile.strip()
    if payload.dob_or_doi is not None:
        client.dob_or_doi = payload.dob_or_doi.strip()
    if payload.father_name is not None:
        client.father_name = payload.father_name.strip()
    if payload.address_line is not None:
        client.address_line = payload.address_line.strip()
    if payload.city is not None:
        client.city = payload.city.strip()
    if payload.state_code is not None:
        client.state_code = payload.state_code.strip().upper()[:8]
    if payload.pin_code is not None:
        clean_pin = payload.pin_code.strip()
        if clean_pin and not re.match(r"^\d{6}$", clean_pin):
            raise HTTPException(status_code=400, detail="PIN code must be 6 numeric digits.")
        client.pin_code = clean_pin
    if payload.bank_name is not None:
        client.bank_name = payload.bank_name.strip()
    if payload.bank_ifsc is not None:
        clean_ifsc = payload.bank_ifsc.strip().upper()
        if clean_ifsc and not re.match(r"^[A-Z]{4}0[A-Z0-9]{6}$", clean_ifsc):
            raise HTTPException(status_code=400, detail="Bank IFSC code must match standard 11-character format (e.g. HDFC0000060).")
        client.bank_ifsc = clean_ifsc
    if payload.bank_account_no is not None:
        clean_acc = payload.bank_account_no.strip()
        if clean_acc and len(clean_acc) < 6:
            raise HTTPException(status_code=400, detail="Bank account number appears too short.")
        client.bank_account_no = clean_acc
    if payload.bank_account_type is not None:
        client.bank_account_type = payload.bank_account_type.strip().upper()[:16] or "SB"

    client.updated_at = datetime.now(timezone.utc)
    db.commit()

    # Synchronize personal & bank updates into Canonical Tax Case as CLIENT_CONFIRMED
    try:
        CanonicalTaxCaseService.ensure_and_sync_canonical_case(
            db=db, firm_id=tax_case.firm_id, client_id=client.id, case_id=tax_case.id
        )
        updates_map = {
            "personal_info.email": client.email,
            "personal_info.mobile": client.mobile,
            "personal_info.dob_or_doi": client.dob_or_doi,
            "personal_info.father_name": client.father_name,
            "personal_info.address_line": client.address_line,
            "personal_info.city": client.city,
            "personal_info.state_code": client.state_code,
            "personal_info.pin_code": client.pin_code,
            "bank_details.bank_name": client.bank_name,
            "bank_details.ifsc_code": client.bank_ifsc,
            "bank_details.account_number": client.bank_account_no,
            "bank_details.account_type": client.bank_account_type,
        }
        payload_dict = payload.model_dump(exclude_unset=True)
        field_key_map = {
            "email": "personal_info.email",
            "mobile": "personal_info.mobile",
            "dob_or_doi": "personal_info.dob_or_doi",
            "father_name": "personal_info.father_name",
            "address_line": "personal_info.address_line",
            "city": "personal_info.city",
            "state_code": "personal_info.state_code",
            "pin_code": "personal_info.pin_code",
            "bank_name": "bank_details.bank_name",
            "bank_ifsc": "bank_details.ifsc_code",
            "bank_account_no": "bank_details.account_number",
            "bank_account_type": "bank_details.account_type",
        }
        for req_k, cpath in field_key_map.items():
            if req_k in payload_dict and updates_map.get(cpath) is not None:
                CanonicalTaxCaseService.apply_client_clarification_or_confirmation(
                    db=db,
                    firm_id=tax_case.firm_id,
                    case_id=tax_case.id,
                    field_path=cpath,
                    submitted_value=updates_map[cpath],
                    actor_id=actor.actor_id,
                    actor_name=actor.actor_name,
                )
    except Exception:
        pass

    TaxpayerRepository(db).add_audit_log(
        firm_id=tax_case.firm_id,
        case_id=tax_case.id,
        actor=f"{actor.actor_name} (CLIENT)",
        action="PORTAL_PROFILE_CONFIRMED",
        client_name=client.name,
        pan=client.pan,
        details="Taxpayer updated and confirmed identity, address & bank account details via Client Portal.",
        category="Client Portal",
    )
    return {"status": "UPDATED", "client_id": client.id, "case_id": case_id}


@router.put("/cases/{case_id}/questionnaire", response_model=ClientPortalCaseSummary)
def submit_portal_questionnaire(
    case_id: str,
    payload: PortalQuestionnaireRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Captures simple plain-language client income & deduction answers (Salaried / Kirana 44AD / Freelancer)
    and synchronizes approved fields into the Canonical Tax Case.
    """
    _require_client_actor(actor)
    tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tax_case:
        raise HTTPException(status_code=404, detail="Tax case not found.")

    assert_client_case_access(
        actor,
        target_client_id=tax_case.client_id,
        target_case_id=tax_case.id,
        target_firm_id=tax_case.firm_id,
        require_ca_role=False,
    )

    client = db.query(DBClientProfile).filter(DBClientProfile.id == tax_case.client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client record not found.")

    existing_disc: Dict[str, Any] = {}
    if client.discovery_json:
        try:
            existing_disc = json.loads(client.discovery_json) or {}
        except Exception:
            existing_disc = {}

    allowed_profiles = {
        "SALARIED",
        "SHOPKEEPER_RETAIL",
        "FREELANCER_PROFESSIONAL",
        "INVESTOR_CAPITAL_GAINS",
        "RETIRED_SENIOR",
        "OTHER",
    }
    clean_profile = (payload.occupation_profile or client.occupation_profile or "SALARIED").strip().upper()
    if clean_profile not in allowed_profiles:
        clean_profile = "OTHER"
    client.occupation_profile = clean_profile

    payload_dict = payload.model_dump(exclude_unset=True)
    for k, v in payload_dict.items():
        if v is not None:
            existing_disc[k] = v

    if payload.digital_upi_receipts is not None or payload.cash_receipts is not None:
        if payload.gross_turnover is None:
            tot_calc = round(
                float(payload.digital_upi_receipts or existing_disc.get("digital_upi_receipts") or 0.0)
                + float(payload.cash_receipts or existing_disc.get("cash_receipts") or 0.0),
                2,
            )
            if tot_calc > 0:
                existing_disc["gross_turnover"] = tot_calc

    client.discovery_json = json.dumps(existing_disc)
    client.updated_at = datetime.now(timezone.utc)
    db.commit()

    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=tax_case.firm_id,
        client_id=client.id,
        case_id=tax_case.id,
        actor_id=actor.actor_id,
        actor_name=actor.actor_name,
        actor_role="CLIENT",
        force_refresh_sources=False,
    )

    canonical_field_map = {
        "gross_turnover": "business_profession.gross_turnover",
        "digital_upi_receipts": "business_profession.digital_receipts",
        "cash_receipts": "business_profession.cash_receipts",
        "savings_interest": "other_sources.savings_interest",
        "fd_interest": "other_sources.fd_interest",
        "dividend_income": "other_sources.dividend_income",
        "gross_rent_received": "house_property.gross_rent_received",
        "home_loan_interest_24b": "house_property.home_loan_interest_24b",
        "sec_80c": "deductions.sec_80c",
        "sec_80d_health": "deductions.sec_80d_health",
        "sec_80ccd_1b_nps": "deductions.sec_80ccd_1b_nps",
        "is_director": "disclosures.is_director",
        "holds_unlisted_equity": "disclosures.holds_unlisted_equity",
        "has_foreign_assets": "disclosures.has_foreign_assets",
    }
    try:
        if "gross_turnover" in existing_disc and "gross_turnover" not in payload_dict:
            CanonicalTaxCaseService.apply_client_clarification_or_confirmation(
                db=db,
                firm_id=tax_case.firm_id,
                case_id=tax_case.id,
                field_path="business_profession.gross_turnover",
                submitted_value=existing_disc["gross_turnover"],
                actor_id=actor.actor_id,
                actor_name=actor.actor_name,
                reason="Auto-summed from digital/UPI + cash receipts in Client Portal questionnaire",
            )
        for qkey, cpath in canonical_field_map.items():
            if qkey in payload_dict and payload_dict[qkey] is not None:
                CanonicalTaxCaseService.apply_client_clarification_or_confirmation(
                    db=db,
                    firm_id=tax_case.firm_id,
                    case_id=tax_case.id,
                    field_path=cpath,
                    submitted_value=payload_dict[qkey],
                    actor_id=actor.actor_id,
                    actor_name=actor.actor_name,
                    reason="Submitted via Client Portal income & deduction questionnaire",
                )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    TaxpayerRepository(db).add_audit_log(
        firm_id=tax_case.firm_id,
        case_id=tax_case.id,
        actor=f"{actor.actor_name} (CLIENT)",
        action="PORTAL_QUESTIONNAIRE_SUBMITTED",
        client_name=client.name,
        pan=client.pan,
        details=f"Taxpayer submitted income & deduction questionnaire (profile={clean_profile}).",
        category="Client Portal",
    )
    return _build_portal_case_summary(db, tax_case)


@router.post("/cases/{case_id}/consent")
def grant_portal_dpdp_consent(
    case_id: str,
    payload: PortalConsentRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Records taxpayer DPDP Act 2023 digital consent directly from the Client Portal."""
    _require_client_actor(actor)
    if not payload.otp_confirmed:
        raise HTTPException(status_code=400, detail="Taxpayer confirmation checkbox is required.")

    tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tax_case:
        raise HTTPException(status_code=404, detail="Tax case not found.")

    assert_client_case_access(
        actor,
        target_client_id=tax_case.client_id,
        target_case_id=tax_case.id,
        target_firm_id=tax_case.firm_id,
        require_ca_role=False,
    )

    client = db.query(DBClientProfile).filter(DBClientProfile.id == tax_case.client_id).first()
    now_iso = datetime.now(timezone.utc).isoformat()
    token_hash = hashlib.sha256(f"{client.pan}:{tax_case.id}:{now_iso}".encode("utf-8")).hexdigest()

    consent = DBDPDPConsent(
        id=f"dpdp-{uuid.uuid4().hex[:10]}",
        firm_id=tax_case.firm_id,
        client_id=client.id,
        case_id=tax_case.id,
        pan=client.pan,
        client_name=client.name,
        purpose=payload.purpose,
        granted_at=now_iso,
        status="ACTIVE",
        verification_mode="PORTAL_CONSENT_LOG",
        token_hash=token_hash,
    )
    db.add(consent)
    db.commit()

    TaxpayerRepository(db).add_audit_log(
        firm_id=tax_case.firm_id,
        case_id=tax_case.id,
        actor=f"{actor.actor_name} (CLIENT)",
        action="DPDP_CONSENT_GRANTED",
        client_name=client.name,
        pan=client.pan,
        details=f"Taxpayer granted DPDP Act digital consent (Token: {token_hash[:12]}).",
        category="DPDP Consent",
    )
    return {
        "consent_id": consent.id,
        "status": consent.status,
        "granted_at": consent.granted_at,
        "token_hash": consent.token_hash,
    }


@router.put("/cases/{case_id}/clarifications/{clarification_id}", response_model=ClientClarificationPortalView)
def respond_portal_clarification(
    case_id: str,
    clarification_id: str,
    payload: ClientClarificationSubmitRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Client responds to a CA clarification request cleanly (does not bypass CA approval)."""
    _require_client_actor(actor)
    tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tax_case:
        raise HTTPException(status_code=404, detail="Tax case not found.")

    assert_client_case_access(
        actor,
        target_client_id=tax_case.client_id,
        target_case_id=tax_case.id,
        target_firm_id=tax_case.firm_id,
        require_ca_role=False,
    )

    clar = (
        db.query(DBClientClarification)
        .filter(
            DBClientClarification.id == clarification_id,
            DBClientClarification.case_id == tax_case.id,
            DBClientClarification.firm_id == tax_case.firm_id,
        )
        .first()
    )
    if not clar:
        raise HTTPException(status_code=404, detail="Clarification task not found.")

    clar.client_response_text = payload.response_text.strip()
    if payload.submitted_value is not None:
        clar.client_submitted_value_json = json.dumps(payload.submitted_value)
    clar.status = "CLIENT_ANSWERED"
    clar.responded_by = actor.actor_name
    clar.responded_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(clar)

    TaxpayerRepository(db).add_audit_log(
        firm_id=tax_case.firm_id,
        case_id=tax_case.id,
        actor=f"{actor.actor_name} (CLIENT)",
        action="CLIENT_CLARIFICATION_RESPONDED",
        pan=tax_case.client_pan,
        details=f"Taxpayer submitted response to clarification '{clar.question_title}' ({clar.field_path}).",
        category="Client Portal",
    )

    return ClientClarificationPortalView(
        id=clar.id,
        field_path=clar.field_path,
        question_title=clar.question_title,
        question_prompt=clar.question_prompt,
        status=clar.status,
        requested_at=clar.requested_at.isoformat() if clar.requested_at else "",
        client_response_text=clar.client_response_text,
        client_submitted_value=payload.submitted_value if payload.submitted_value is not None else json.loads(clar.client_submitted_value_json) if clar.client_submitted_value_json else None,
        responded_at=clar.responded_at.isoformat() if clar.responded_at else None,
    )


@router.put("/cases/{case_id}/income-confirm")
def confirm_portal_income_fields(
    case_id: str,
    payload: PortalIncomeConfirmRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Client submits/confirms allowed personal, disclosure, or simple income details for CA review."""
    _require_client_actor(actor)
    tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tax_case:
        raise HTTPException(status_code=404, detail="Tax case not found.")

    assert_client_case_access(
        actor,
        target_client_id=tax_case.client_id,
        target_case_id=tax_case.id,
        target_firm_id=tax_case.firm_id,
        require_ca_role=False,
    )

    # Strictly enforce field-level allowlist for client mutations
    forbidden = [k for k in payload.updates.keys() if k not in CanonicalTaxCaseService.CLIENT_EDITABLE_FIELDS]
    if forbidden:
        raise HTTPException(
            status_code=403,
            detail=f"Client Portal cannot modify CA-controlled fields: {', '.join(forbidden)}",
        )

    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db, firm_id=tax_case.firm_id, client_id=tax_case.client_id, case_id=tax_case.id
    )
    updated_case = None
    for fpath, val in payload.updates.items():
        updated_case = CanonicalTaxCaseService.apply_client_clarification_or_confirmation(
            db=db,
            firm_id=tax_case.firm_id,
            case_id=tax_case.id,
            field_path=fpath,
            submitted_value=val,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            reason=payload.note or "Confirmed via Client Portal",
        )

    return {
        "status": "CONFIRMED",
        "case_id": tax_case.id,
        "updated_fields": list(payload.updates.keys()),
        "snapshot_version": updated_case.snapshot_version if updated_case else 1,
    }


@router.post("/cases/{case_id}/documents", response_model=ClientPortalDocumentView)
async def upload_portal_supporting_document(
    case_id: str,
    file: UploadFile = File(...),
    category: str = Form("OTHER_PROOF"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Allows an authenticated CLIENT taxpayer to upload supporting documents strictly into their own case."""
    _require_client_actor(actor)
    tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tax_case:
        raise HTTPException(status_code=404, detail="Tax case not found.")

    assert_client_case_access(
        actor,
        target_client_id=tax_case.client_id,
        target_case_id=tax_case.id,
        target_firm_id=tax_case.firm_id,
        require_ca_role=False,
    )

    filename = file.filename or "supporting_document.pdf"
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    content = await file.read()
    file_size = len(content)
    if file_size == 0 or file_size > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="File must be non-empty and under 25MB.")

    cat_upper = category.strip().upper() or "OTHER_PROOF"
    firm_policy = get_firm_retention_policy(db, tax_case.firm_id)
    try:
        storage_meta = PrivateStorageService.save_private_file(
            data=content,
            firm_id=tax_case.firm_id,
            client_id=tax_case.client_id,
            case_id=tax_case.id,
            bucket="documents",
            filename=filename,
            assessment_year=tax_case.assessment_year,
            document_category=cat_upper,
            firm_policy=firm_policy,
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    sha256_hash = storage_meta["sha256"]
    storage_path = storage_meta["storage_path"]

    client = db.query(DBClientProfile).filter(DBClientProfile.id == tax_case.client_id).first()
    unlock_pw = _build_client_unlock_passwords(client, tax_case.client_pan)
    outcome = extract_document_bytes(
        content=content,
        cat_upper=cat_upper,
        ext=ext,
        filename=filename,
        unlock_passwords=unlock_pw,
        default_page_count=1,
    )

    repo = TaxpayerRepository(db)
    db_doc = repo.save_document(
        pan=tax_case.client_pan,
        filename=filename,
        category=cat_upper,
        page_count=outcome["page_count"],
        extracted_data=outcome["extracted_data"],
        citations=outcome["citations"],
        client_id=tax_case.client_id,
        case_id=tax_case.id,
        assessment_year=f"AY {tax_case.assessment_year}",
        file_size_bytes=file_size,
        file_hash_sha256=sha256_hash,
        file_type=file.content_type or "application/pdf",
        storage_path=storage_path,
        processing_status=outcome["processing_status"],
        ca_review_status="PENDING_REVIEW",
        extraction_engine=outcome["extraction_engine"],
        evidence_score=outcome["evidence_score"],
        firm_id=tax_case.firm_id,
        storage_encrypted=bool(storage_meta["storage_encrypted"]),
        retention_until=storage_meta["retention_until"],
    )

    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=tax_case.firm_id,
        client_id=tax_case.client_id,
        case_id=tax_case.id,
        actor_id=actor.actor_id,
        actor_name=actor.actor_name,
        actor_role="CLIENT",
    )

    repo.add_audit_log(
        firm_id=tax_case.firm_id,
        case_id=tax_case.id,
        actor=f"{actor.actor_name} (CLIENT)",
        action="PORTAL_DOCUMENT_UPLOADED",
        client_name=client.name if client else tax_case.client_pan,
        pan=tax_case.client_pan,
        details=(
            f"Taxpayer uploaded '{filename}' ({cat_upper}) via Client Portal "
            f"[Encrypted={storage_meta['storage_encrypted']}, SHA-256={sha256_hash[:12]}...]."
        ),
        category="Client Portal",
    )

    return ClientPortalDocumentView(
        id=db_doc.id,
        filename=db_doc.filename,
        category=db_doc.category,
        page_count=db_doc.page_count or 1,
        processing_status=db_doc.processing_status or "PARSED",
        verification_badge="Submitted",
        uploaded_at=db_doc.uploaded_at.isoformat() if db_doc.uploaded_at else "",
    )


@router.get("/cases/{case_id}/documents/{doc_id}/download")
def download_portal_document(
    case_id: str,
    doc_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Authenticated client self-service download with strict ownership & SHA-256 verification."""
    _require_client_actor(actor)
    tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == case_id).first()
    if not tax_case:
        raise HTTPException(status_code=404, detail="Tax case not found.")

    assert_client_case_access(
        actor,
        target_client_id=tax_case.client_id,
        target_case_id=tax_case.id,
        target_firm_id=tax_case.firm_id,
        require_ca_role=False,
    )

    doc = (
        db.query(DBUploadedDocument)
        .filter(
            DBUploadedDocument.id == doc_id,
            DBUploadedDocument.client_id == tax_case.client_id,
            DBUploadedDocument.firm_id == tax_case.firm_id,
        )
        .first()
    )
    if not doc or (doc.case_id and doc.case_id != tax_case.id):
        raise HTTPException(status_code=404, detail="Document not found in this tax case.")

    try:
        file_bytes = PrivateStorageService.read_private_file(
            storage_path=doc.storage_path,
            expected_sha256=doc.file_hash_sha256,
            is_encrypted=bool(getattr(doc, "storage_encrypted", False)),
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    clean_filename = sanitize_filename(doc.filename or f"{doc.id}.pdf")
    TaxpayerRepository(db).add_audit_log(
        firm_id=tax_case.firm_id,
        case_id=tax_case.id,
        actor=f"{actor.actor_name} (CLIENT)",
        action="PORTAL_DOCUMENT_ACCESSED",
        pan=tax_case.client_pan,
        details=f"Taxpayer downloaded own document '{clean_filename}' ({doc.id}) from Client Portal.",
        category="Client Portal",
    )
    return Response(
        content=file_bytes,
        media_type=doc.file_type or "application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{clean_filename}"',
            "X-Content-Type-Options": "nosniff",
            "X-File-SHA256": doc.file_hash_sha256 or "",
            "Cache-Control": "no-store, private",
        },
    )


def _resolve_active_upload_link(db: Session, token: str) -> tuple:
    token_hash = hashlib.sha256(token.strip().encode("utf-8")).hexdigest()
    link = db.query(DBClientInvitation).filter(DBClientInvitation.token_hash == token_hash).first()
    if not link or link.status != "UPLOAD_LINK":
        raise HTTPException(status_code=404, detail="Secure upload link is invalid or has been revoked.")
    exp = link.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        link.status = "EXPIRED"
        db.commit()
        raise HTTPException(status_code=410, detail="This upload link has expired. Please request a new link from your CA.")
    client = db.query(DBClientProfile).filter(DBClientProfile.id == link.client_id, DBClientProfile.firm_id == link.firm_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Associated client profile not found.")
    tax_case = None
    if link.case_id:
        tax_case = db.query(DBTaxCase).filter(DBTaxCase.id == link.case_id, DBTaxCase.firm_id == link.firm_id).first()
    if not tax_case:
        tax_case = (
            db.query(DBTaxCase)
            .filter(DBTaxCase.client_id == client.id, DBTaxCase.firm_id == link.firm_id)
            .order_by(DBTaxCase.created_at.desc())
            .first()
        )
    return link, client, tax_case


@router.get("/upload-link/{token}")
def preview_client_upload_link(token: str, db: Session = Depends(get_db)):
    """Public token-gated preview for a client's isolated document upload link."""
    link, client, tax_case = _resolve_active_upload_link(db, token)
    firm = db.query(DBFirm).filter(DBFirm.id == link.firm_id).first()
    pan = client.pan or ""
    masked_pan = f"{pan[:2]}XXXX{pan[-4:]}" if len(pan) == 10 else pan

    docs_q = db.query(DBUploadedDocument).filter(
        DBUploadedDocument.firm_id == link.firm_id,
        DBUploadedDocument.client_id == client.id,
        DBUploadedDocument.archived_at.is_(None),
    )
    if tax_case:
        docs_q = docs_q.filter(DBUploadedDocument.case_id == tax_case.id)
    docs = docs_q.order_by(DBUploadedDocument.uploaded_at.desc()).all()

    consent = (
        db.query(DBDPDPConsent)
        .filter(DBDPDPConsent.firm_id == link.firm_id, DBDPDPConsent.client_id == client.id, DBDPDPConsent.status == "ACTIVE")
        .first()
    )
    return {
        "firm_name": firm.name if firm else "Chartered Accountant Practice",
        "client_name": client.name,
        "masked_pan": masked_pan,
        "assessment_year": f"AY {tax_case.assessment_year}" if tax_case else "AY 2025-26",
        "case_id": tax_case.id if tax_case else None,
        "expires_at": link.expires_at.isoformat(),
        "consent_granted": bool(consent),
        "uploaded_documents": [
            {
                "id": d.id,
                "filename": d.filename,
                "category": d.category,
                "processing_status": d.processing_status or "PARSED",
                "uploaded_at": d.uploaded_at.isoformat() if d.uploaded_at else "",
            }
            for d in docs
        ],
    }


@router.post("/upload-link/{token}/files", response_model=ClientPortalDocumentView)
async def upload_via_client_link(
    token: str,
    file: UploadFile = File(...),
    category: str = Form("FORM_16"),
    consent_accepted: bool = Form(True),
    db: Session = Depends(get_db),
):
    """Stores a client-uploaded file strictly in that client's isolated local vault and runs Python extraction."""
    if not consent_accepted:
        raise HTTPException(status_code=400, detail="DPDP Act data processing consent must be confirmed before upload.")

    link, client, tax_case = _resolve_active_upload_link(db, token)
    case_id = tax_case.id if tax_case else link.case_id
    ay_raw = tax_case.assessment_year if tax_case else "2025-26"

    filename = file.filename or "tax_document.pdf"
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}")

    content = await file.read()
    file_size = len(content)
    if file_size == 0 or file_size > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="File must be non-empty and under 25MB.")

    cat_upper = category.strip().upper() or "OTHER_PROOF"
    firm_policy = get_firm_retention_policy(db, link.firm_id)
    try:
        storage_meta = PrivateStorageService.save_private_file(
            data=content,
            firm_id=link.firm_id,
            client_id=client.id,
            case_id=case_id,
            bucket="documents",
            filename=filename,
            assessment_year=ay_raw,
            document_category=cat_upper,
            firm_policy=firm_policy,
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    unlock_pw = _build_client_unlock_passwords(client, client.pan)
    outcome = extract_document_bytes(
        content=content,
        cat_upper=cat_upper,
        ext=ext,
        filename=filename,
        unlock_passwords=unlock_pw,
        default_page_count=1,
    )

    repo = TaxpayerRepository(db)
    existing_consent = (
        db.query(DBDPDPConsent)
        .filter(DBDPDPConsent.firm_id == link.firm_id, DBDPDPConsent.client_id == client.id, DBDPDPConsent.status == "ACTIVE")
        .first()
    )
    if not existing_consent:
        now_iso = datetime.now(timezone.utc).isoformat()
        db.add(
            DBDPDPConsent(
                id=f"cns-{uuid.uuid4().hex[:10]}",
                firm_id=link.firm_id,
                client_id=client.id,
                case_id=case_id,
                pan=client.pan,
                client_name=client.name,
                purpose="Direct Tax Return Preparation & Local Vault Storage via Client Upload Link",
                granted_at=now_iso,
                verification_mode="UPLOAD_LINK_CONSENT",
                status="ACTIVE",
                token_hash=hashlib.sha256(f"{client.pan}:{case_id}:{now_iso}".encode("utf-8")).hexdigest(),
            )
        )
        db.flush()

    db_doc = repo.save_document(
        pan=client.pan,
        filename=filename,
        category=cat_upper,
        page_count=outcome["page_count"],
        extracted_data=outcome["extracted_data"],
        citations=outcome["citations"],
        client_id=client.id,
        case_id=case_id,
        assessment_year=f"AY {ay_raw}",
        file_size_bytes=file_size,
        file_hash_sha256=storage_meta["sha256"],
        file_type=file.content_type or "application/pdf",
        storage_path=storage_meta["storage_path"],
        processing_status=outcome["processing_status"],
        ca_review_status="PENDING_REVIEW",
        extraction_engine=outcome["extraction_engine"],
        evidence_score=outcome["evidence_score"],
        firm_id=link.firm_id,
        storage_encrypted=bool(storage_meta["storage_encrypted"]),
        retention_until=storage_meta["retention_until"],
    )

    CanonicalTaxCaseService.ensure_and_sync_canonical_case(
        db=db,
        firm_id=link.firm_id,
        client_id=client.id,
        case_id=case_id,
        actor_id=client.id,
        actor_name=client.name,
        actor_role="CLIENT",
    )

    repo.add_audit_log(
        firm_id=link.firm_id,
        case_id=case_id,
        actor=f"{client.name} (Upload Link)",
        action="CLIENT_UPLOAD_LINK_SUBMITTED",
        client_name=client.name,
        pan=client.pan,
        details=f"Uploaded '{filename}' ({cat_upper}) into isolated local client folder.",
        category="Client Upload Link",
    )

    return ClientPortalDocumentView(
        id=db_doc.id,
        filename=db_doc.filename,
        category=db_doc.category,
        page_count=db_doc.page_count or 1,
        processing_status=db_doc.processing_status or "PARSED",
        verification_badge="Submitted",
        uploaded_at=db_doc.uploaded_at.isoformat() if db_doc.uploaded_at else "",
    )
