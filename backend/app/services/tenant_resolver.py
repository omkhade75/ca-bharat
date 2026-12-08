"""
Tenant-Aware Client & Tax Case Resolver
Unified DB-first authorization & hydration layer eliminating CaseManager RAM split-brain
and enforcing strict firm_id, role (CA_PARTNER / CA_STAFF / CLIENT), and case boundaries.
"""

import json
import uuid
from typing import Optional
from sqlalchemy.orm import Session

from ..db.repository import TaxpayerRepository
from ..db.models import DBClientProfile, DBTaxCase, DBDPDPConsent, DBReconciliationItem, DBUploadedDocument
from ..models.client_models import (
    ClientProfile,
    BankAccountDetails,
    DPDPConsentRecord,
    LegalTaxpayerTypeEnum,
    IndividualOccupationEnum,
    ResidentialStatusEnum,
)
from ..services.case_manager import case_manager
from ..api.auth_context import (
    ActorContext,
    DEFAULT_FIRM_ID,
    assert_client_case_access,
)


def db_client_to_profile(db_client: DBClientProfile, db: Session) -> ClientProfile:
    """Converts DBClientProfile ORM row + latest DPDP consent + latest case metadata into ClientProfile."""
    discovery = None
    if db_client.discovery_json:
        try:
            discovery = json.loads(db_client.discovery_json)
        except Exception:
            discovery = None

    bank = None
    if db_client.bank_account_no or db_client.bank_ifsc or db_client.bank_name:
        bank = BankAccountDetails(
            account_number=db_client.bank_account_no or "",
            ifsc_code=db_client.bank_ifsc or "",
            bank_name=db_client.bank_name or "",
        )

    latest_consent = (
        db.query(DBDPDPConsent)
        .filter(
            DBDPDPConsent.pan == db_client.pan,
            DBDPDPConsent.firm_id == db_client.firm_id,
        )
        .order_by(DBDPDPConsent.granted_at.desc())
        .first()
    )
    consent_rec = None
    if latest_consent:
        consent_rec = DPDPConsentRecord(
            consent_id=latest_consent.id,
            pan=latest_consent.pan,
            client_name=latest_consent.client_name,
            purpose=latest_consent.purpose,
            granted_at=latest_consent.granted_at,
            ip_address=latest_consent.ip_address or "127.0.0.1",
            verification_mode=latest_consent.verification_mode or "DIGITAL_OTP",
            status=latest_consent.status or "ACTIVE",
            valid_until=latest_consent.expires_at or "2027-03-31",
        )

    legal_enum = LegalTaxpayerTypeEnum.INDIVIDUAL
    try:
        if db_client.legal_type:
            legal_enum = LegalTaxpayerTypeEnum(db_client.legal_type)
    except ValueError:
        pass

    occ_enum = IndividualOccupationEnum.SALARIED
    if db_client.occupation_profile:
        try:
            occ_enum = IndividualOccupationEnum(db_client.occupation_profile)
        except ValueError:
            occ_enum = IndividualOccupationEnum.OTHER
    elif legal_enum != LegalTaxpayerTypeEnum.INDIVIDUAL:
        occ_enum = None

    res_enum = ResidentialStatusEnum.RESIDENT
    try:
        if db_client.residential_status:
            res_enum = ResidentialStatusEnum(db_client.residential_status)
    except ValueError:
        pass

    latest_case = (
        db.query(DBTaxCase)
        .filter(DBTaxCase.client_id == db_client.id, DBTaxCase.firm_id == db_client.firm_id)
        .order_by(DBTaxCase.created_at.desc())
        .first()
    )

    from ..models.client_models import DemoClientProfileView
    open_disc_count = (
        db.query(DBReconciliationItem)
        .filter(
            DBReconciliationItem.firm_id == db_client.firm_id,
            DBReconciliationItem.client_id == db_client.id,
            DBReconciliationItem.is_accepted == False,
        )
        .count()
    )
    uploaded_docs_count = (
        db.query(DBUploadedDocument)
        .filter(
            DBUploadedDocument.firm_id == db_client.firm_id,
            DBUploadedDocument.client_id == db_client.id,
        )
        .count()
    )
    ay_val = (latest_case.assessment_year if latest_case else None) or "2026-27"
    is_demo = bool(getattr(db_client, "is_synthetic_demo", False))
    common_kwargs = dict(
        id=db_client.id,
        pan=db_client.pan,
        name=db_client.name,
        legal_type=legal_enum,
        occupation_profile=occ_enum,
        residential_status=res_enum,
        category=db_client.category,
        recommended_itr=db_client.recommended_itr or "ITR-1",
        selected_itr_form=(latest_case.selected_itr_form if latest_case else None) or db_client.recommended_itr or "ITR-1",
        itr_form_type=(latest_case.selected_itr_form if latest_case else None) or db_client.recommended_itr or "ITR-1 (Sahaj)",
        dob_or_doi=db_client.dob_or_doi,
        email=db_client.email,
        mobile=db_client.mobile,
        employer_or_trade_name=db_client.employer_or_trade_name,
        tan=db_client.tan,
        entity_reg_no=db_client.entity_reg_no,
        registered_office_address=db_client.registered_office_address,
        intake_discovery=discovery,
        bank_details=bank,
        consent=consent_rec,
        advisory_tier=db_client.tier or "Gold",
        workflow_status=(latest_case.workflow_status if latest_case else None) or db_client.status or "DOCUMENTS_PENDING",
        active_case_id=latest_case.id if latest_case else None,
        assessment_year=ay_val,
        discrepancy_count=open_disc_count,
        docs_uploaded=uploaded_docs_count,
        is_synthetic_demo=is_demo,
        synthetic_case_key=getattr(db_client, "synthetic_case_key", None),
        is_archived=bool(getattr(db_client, "is_archived", False)),
        archived_at=(db_client.archived_at.isoformat() if getattr(db_client, "archived_at", None) else None),
        archived_by=getattr(db_client, "archived_by", None),
        archive_reason=getattr(db_client, "archive_reason", None),
        created_at=db_client.created_at.isoformat() if db_client.created_at else "2026-06-01T10:00:00Z",
    )
    if is_demo:
        return DemoClientProfileView(**common_kwargs)
    return ClientProfile(
        **common_kwargs,
        karta_name=db_client.karta_name,
        karta_pan=db_client.karta_pan,
        huf_deed_date=db_client.huf_deed_date,
        responsible_person_name=db_client.responsible_person_name,
        responsible_person_pan=db_client.responsible_person_pan,
        responsible_person_designation=db_client.responsible_person_designation,
    )


def resolve_authorized_client(
    db: Session,
    actor: ActorContext,
    client_id: Optional[str] = None,
    pan: Optional[str] = None,
    case_id: Optional[str] = None,
    require_ca_role: bool = False,
    require_partner_role: bool = False,
) -> Optional[ClientProfile]:
    """
    Resolves client profile from DB scoped strictly to actor.firm_id, checks cross-firm boundaries,
    and asserts role/ownership permissions via assert_client_case_access.
    """
    repo = TaxpayerRepository(db)
    db_client: Optional[DBClientProfile] = None
    target_firm_id: Optional[str] = None

    if client_id:
        db_client = repo.get_client_by_id(client_id, firm_id=actor.firm_id)
        if not db_client:
            other_firm_client = repo.get_client_by_id(client_id)
            if other_firm_client:
                target_firm_id = other_firm_client.firm_id
    if not db_client and pan:
        db_client = repo.get_client_by_pan(pan, firm_id=actor.firm_id)
        if not db_client and not target_firm_id:
            other_firm_client = repo.get_client_by_pan(pan)
            if other_firm_client:
                target_firm_id = other_firm_client.firm_id

    profile: Optional[ClientProfile] = None
    if db_client:
        target_firm_id = db_client.firm_id
        profile = db_client_to_profile(db_client, db)
        # Keep CaseManager aligned only within default firm for legacy helpers
        if db_client.firm_id == DEFAULT_FIRM_ID:
            if not profile.intake_discovery:
                mem = case_manager.get_client_by_id(db_client.id) or case_manager.get_client(db_client.pan)
                if mem and mem.intake_discovery:
                    profile.intake_discovery = mem.intake_discovery
            case_manager.clients[profile.pan] = profile
    elif not target_firm_id and actor.firm_id == DEFAULT_FIRM_ID:
        # Backward-compat ONLY for isolated memory-only test fixtures in default firm
        mem = case_manager.get_client_by_id(client_id) if client_id else (case_manager.get_client(pan) if pan else None)
        if mem:
            profile = mem
            target_firm_id = DEFAULT_FIRM_ID

    assert_client_case_access(
        actor,
        target_client_id=profile.id if profile else (client_id or "__UNOWNED__"),
        target_case_id=case_id,
        require_ca_role=require_ca_role,
        target_firm_id=target_firm_id,
        require_partner_role=require_partner_role,
    )
    return profile


def get_client_firm_id(db: Session, client_id: Optional[str] = None, pan: Optional[str] = None, fallback: str = DEFAULT_FIRM_ID) -> str:
    if client_id:
        row = db.query(DBClientProfile).filter(DBClientProfile.id == client_id).first()
        if row:
            return row.firm_id
    if pan:
        row = db.query(DBClientProfile).filter(DBClientProfile.pan == pan.upper()).first()
        if row:
            return row.firm_id
    return fallback


def ensure_tax_case_for_client(
    db: Session,
    client_id: str,
    client_pan: str,
    firm_id: str,
    selected_itr_form: str = "ITR-1",
    assessment_year: str = "2026-27",
    is_synthetic_demo: bool = False,
    synthetic_case_key: Optional[str] = None,
) -> DBTaxCase:
    from ..registry.statutory_versions import get_statutory_version
    from .storage_service import PrivateStorageService

    ay_clean = assessment_year.replace("AY ", "").strip()
    law = get_statutory_version(ay_clean)
    ay_clean = law.assessment_year

    db_client = db.query(DBClientProfile).filter(DBClientProfile.id == client_id).first()
    dir_meta = PrivateStorageService.ensure_customer_case_directories(
        firm_id=firm_id,
        client_id=client_id,
        customer_name=db_client.name if db_client else None,
        assessment_year=ay_clean,
        existing_folder_slug=getattr(db_client, "storage_folder_slug", None) if db_client else None,
    )
    if db_client and (
        not getattr(db_client, "storage_folder_slug", None)
        or not getattr(db_client, "storage_folder_path", None)
    ):
        db_client.storage_folder_slug = dir_meta["folder_slug"]
        db_client.storage_folder_path = dir_meta["customer_folder_path"]

    existing = (
        db.query(DBTaxCase)
        .filter(
            DBTaxCase.client_id == client_id,
            DBTaxCase.firm_id == firm_id,
            DBTaxCase.assessment_year == ay_clean,
        )
        .first()
    )
    if existing:
        if not getattr(existing, "storage_case_path", None):
            existing.storage_case_path = dir_meta["case_folder_path"]
        db.commit()
        db.refresh(existing)
        return existing

    tc = DBTaxCase(
        id=f"case-{client_id}-{ay_clean.lower().replace('-', '')}-{uuid.uuid4().hex[:6]}",
        firm_id=firm_id,
        client_id=client_id,
        client_pan=client_pan.upper(),
        assessment_year=ay_clean,
        period_type=law.period_type,
        statutory_version_id=law.statutory_version_id,
        selected_itr_form=selected_itr_form,
        workflow_status="DOCUMENTS_PENDING",
        ca_review_status="PENDING_CA_REVIEW",
        is_synthetic_demo=is_synthetic_demo,
        synthetic_case_key=synthetic_case_key,
        storage_case_path=dir_meta["case_folder_path"],
    )
    db.add(tc)
    db.commit()
    db.refresh(tc)
    return tc
