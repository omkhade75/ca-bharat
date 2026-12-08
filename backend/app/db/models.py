"""
SQLAlchemy ORM Models for CA Bharat AI
Canonical Multi-Firm Schema supporting:
- Firms, Users (CA_PARTNER, CA_STAFF, CLIENT), Token Revocation & Portal Invitations
- Taxpayer Profiles (tenant-scoped via firm_id + pan), Tax Cases & Case Assignments
- Uploaded Documents, 3-Way Reconciliations, Tax Computations, DPDP Consents & Audit Logs
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Float,
    Integer,
    Boolean,
    DateTime,
    Text,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from .session import Base


class DBFirm(Base):
    __tablename__ = "firms"

    id = Column(String(64), primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    icai_frn = Column(String(32), nullable=True, index=True)
    pan = Column(String(10), nullable=True)
    head_office_address = Column(Text, nullable=True)
    retention_policy_json = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    users = relationship("DBUser", back_populates="firm", cascade="all, delete-orphan")
    taxpayers = relationship("DBClientProfile", back_populates="firm", cascade="all, delete-orphan")
    tax_cases = relationship("DBTaxCase", back_populates="firm", cascade="all, delete-orphan")


class DBUser(Base):
    __tablename__ = "users"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False, default="firm-sharma-01")
    email = Column(String(160), unique=True, index=True, nullable=False)
    full_name = Column(String(128), nullable=False)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(32), nullable=False, default="CA_STAFF")  # CA_PARTNER, CA_STAFF, CLIENT
    icai_membership_no = Column(String(64), nullable=True)
    phone = Column(String(24), nullable=True)
    linked_client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), nullable=True, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    firm = relationship("DBFirm", back_populates="users")
    assignments = relationship("DBCaseAssignment", back_populates="user", cascade="all, delete-orphan")


class DBRevokedToken(Base):
    __tablename__ = "revoked_tokens"

    jti = Column(String(64), primary_key=True, index=True)
    user_id = Column(String(64), nullable=False, index=True)
    revoked_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at = Column(Integer, nullable=False)


class DBClientProfile(Base):
    __tablename__ = "taxpayer_profiles"
    __table_args__ = (
        UniqueConstraint("firm_id", "pan", name="uq_taxpayer_firm_pan"),
    )

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False, default="firm-sharma-01")
    pan = Column(String(10), index=True, nullable=False)
    name = Column(String(128), nullable=False)
    legal_type = Column(String(32), default="INDIVIDUAL")
    occupation_profile = Column(String(32), nullable=True)
    residential_status = Column(String(32), default="RESIDENT")
    dob_or_doi = Column(String(32), nullable=True)
    father_name = Column(String(128), nullable=True)
    address_line = Column(Text, nullable=True)
    city = Column(String(64), nullable=True)
    state_code = Column(String(8), nullable=True)
    pin_code = Column(String(12), nullable=True)
    category = Column(String(128), nullable=False)
    tier = Column(String(32), default="Silver")
    recommended_itr = Column(String(64), default="ITR-1")
    email = Column(String(128), nullable=True)
    mobile = Column(String(20), nullable=True)
    employer_or_trade_name = Column(String(128), nullable=True)
    tan = Column(String(10), nullable=True)

    # HUF conditional fields
    karta_name = Column(String(128), nullable=True)
    karta_pan = Column(String(10), nullable=True)
    huf_deed_date = Column(String(32), nullable=True)

    # Firm / LLP / Company / Trust conditional fields
    entity_reg_no = Column(String(64), nullable=True)
    registered_office_address = Column(Text, nullable=True)
    responsible_person_name = Column(String(128), nullable=True)
    responsible_person_pan = Column(String(10), nullable=True)
    responsible_person_designation = Column(String(64), nullable=True)

    # Intake discovery & tax questions JSON
    discovery_json = Column(Text, nullable=True)

    bank_account_no = Column(String(32), nullable=True)
    bank_ifsc = Column(String(16), nullable=True)
    bank_name = Column(String(64), nullable=True)
    bank_account_type = Column(String(16), default="SB")
    status = Column(String(32), default="Onboarding")
    is_synthetic_demo = Column(Boolean, default=False, nullable=False)
    synthetic_case_key = Column(String(64), nullable=True, index=True)
    is_archived = Column(Boolean, default=False, nullable=False)
    archived_at = Column(DateTime, nullable=True)
    archived_by = Column(String(128), nullable=True)
    archive_reason = Column(Text, nullable=True)
    storage_folder_slug = Column(String(192), nullable=True)
    storage_folder_path = Column(String(512), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    firm = relationship("DBFirm", back_populates="taxpayers")
    tax_cases = relationship("DBTaxCase", back_populates="taxpayer", cascade="all, delete-orphan")
    documents = relationship("DBUploadedDocument", back_populates="taxpayer", cascade="all, delete-orphan")
    reconciliation_items = relationship("DBReconciliationItem", back_populates="taxpayer", cascade="all, delete-orphan")
    tax_computations = relationship("DBTaxComputation", back_populates="taxpayer", cascade="all, delete-orphan")
    consents = relationship("DBDPDPConsent", back_populates="taxpayer", cascade="all, delete-orphan")


class DBTaxCase(Base):
    __tablename__ = "tax_cases"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False, default="firm-sharma-01")
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    client_pan = Column(String(16), index=True, nullable=False)
    assessment_year = Column(String(16), nullable=False, default="2025-26")
    period_type = Column(String(24), nullable=False, default="ASSESSMENT_YEAR")  # ASSESSMENT_YEAR | TAX_YEAR
    statutory_version_id = Column(String(32), nullable=False, default="1961_AY2025_26")
    selected_itr_form = Column(String(64), default="ITR-1 (Sahaj)")
    workflow_status = Column(String(32), default="DOCUMENTS_PENDING")
    ca_review_status = Column(String(32), default="PENDING_CA_REVIEW")
    is_locked = Column(Boolean, default=False)
    is_synthetic_demo = Column(Boolean, default=False, nullable=False)
    synthetic_case_key = Column(String(64), nullable=True, index=True)
    assigned_partner_id = Column(String(64), nullable=True)
    assigned_staff_id = Column(String(64), nullable=True)
    storage_case_path = Column(String(512), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    firm = relationship("DBFirm", back_populates="tax_cases")
    taxpayer = relationship("DBClientProfile", back_populates="tax_cases")
    assignments = relationship("DBCaseAssignment", back_populates="tax_case", cascade="all, delete-orphan")


class DBCaseAssignment(Base):
    __tablename__ = "case_assignments"
    __table_args__ = (
        UniqueConstraint("case_id", "user_id", name="uq_case_user_assignment"),
    )

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    user_id = Column(String(64), ForeignKey("users.id"), index=True, nullable=False)
    assignment_role = Column(String(24), nullable=False, default="STAFF")  # PARTNER | STAFF
    assigned_by = Column(String(128), nullable=True)
    assigned_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    tax_case = relationship("DBTaxCase", back_populates="assignments")
    user = relationship("DBUser", back_populates="assignments")


class DBClientInvitation(Base):
    __tablename__ = "client_invitations"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=True)
    invited_email = Column(String(160), nullable=False)
    client_name = Column(String(128), nullable=False)
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    status = Column(String(24), default="PENDING", nullable=False)  # PENDING, ACCEPTED, REVOKED, EXPIRED
    expires_at = Column(DateTime, nullable=False)
    accepted_at = Column(DateTime, nullable=True)
    created_by = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class DBUploadedDocument(Base):
    __tablename__ = "uploaded_documents"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), index=True, default="firm-sharma-01")
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), nullable=True, index=True)
    client_pan = Column(String(10), index=True, nullable=False)
    case_id = Column(String(64), nullable=True, index=True)
    assessment_year = Column(String(16), default="AY 2025-26")
    filename = Column(String(256), nullable=False)
    original_filename = Column(String(256), nullable=True)
    category = Column(String(64), nullable=False)
    checklist_item_ids_json = Column(Text, nullable=True)
    page_count = Column(Integer, default=1)
    status = Column(String(32), default="PARSED")
    processing_status = Column(String(32), default="PARSED")
    ca_review_status = Column(String(32), default="PENDING_REVIEW")
    version_number = Column(Integer, default=1, nullable=False)
    parent_document_id = Column(String(64), nullable=True, index=True)
    is_latest_version = Column(Boolean, default=True, nullable=False)
    is_duplicate = Column(Boolean, default=False, nullable=False)
    duplicate_of_doc_id = Column(String(64), nullable=True, index=True)
    file_hash_sha256 = Column(String(64), nullable=True, index=True)
    file_size_bytes = Column(Integer, default=0)
    file_type = Column(String(64), default="application/pdf")
    storage_path = Column(String(512), nullable=True)
    extracted_json_path = Column(String(512), nullable=True)
    storage_encrypted = Column(Boolean, default=False)
    retention_until = Column(DateTime, nullable=True)
    legal_hold = Column(Boolean, default=False)
    archived_at = Column(DateTime, nullable=True)
    review_notes = Column(Text, nullable=True)
    waive_reason = Column(Text, nullable=True)
    extracted_data_json = Column(Text, nullable=True)
    citations_json = Column(Text, nullable=True)
    corrected_fields_json = Column(Text, nullable=True)
    extraction_engine = Column(String(32), default="DETERMINISTIC_PDF")
    evidence_score = Column(Float, nullable=True)
    ocr_confidence = Column(Float, nullable=True)
    uploaded_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    taxpayer = relationship("DBClientProfile", back_populates="documents")


class DBReconciliationItem(Base):
    __tablename__ = "reconciliation_items"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), index=True, default="firm-sharma-01")
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), nullable=True, index=True)
    case_id = Column(String(64), nullable=True, index=True)
    client_pan = Column(String(10), index=True, nullable=False)
    row_key = Column(String(64), nullable=True, index=True)
    category = Column(String(64), nullable=True)
    source_a = Column(String(64), nullable=False)
    source_b = Column(String(64), nullable=False)
    field_name = Column(String(128), nullable=False)
    amount_a = Column(Float, nullable=True, default=None)
    amount_b = Column(Float, nullable=True, default=None)
    ais_value = Column(Float, nullable=True, default=None)
    variance = Column(Float, default=0.0)
    status = Column(String(32), default="MATCH")
    match_status = Column(String(32), nullable=True)
    notice_risk = Column(String(16), default="LOW")
    statutory_rule = Column(Text, nullable=True)
    explanation = Column(Text, nullable=True)
    resolution_action = Column(String(64), nullable=True)
    resolved_value = Column(Float, default=0.0)
    ca_notes = Column(Text, nullable=True)
    is_accepted = Column(Boolean, default=False)
    resolved_by = Column(String(128), nullable=True)
    resolved_at = Column(String(64), nullable=True)
    source_citations_json = Column(Text, nullable=True)
    original_values_json = Column(Text, nullable=True)
    corrections_applied_json = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    taxpayer = relationship("DBClientProfile", back_populates="reconciliation_items")


class DBTaxComputation(Base):
    __tablename__ = "tax_computations"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), index=True, default="firm-sharma-01")
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), nullable=True, index=True)
    case_id = Column(String(64), nullable=True, index=True)
    client_pan = Column(String(10), index=True, nullable=False)
    ay = Column(String(16), default="2025-26")
    gross_total_income = Column(Float, default=0.0)
    old_regime_tax = Column(Float, default=0.0)
    new_regime_tax = Column(Float, default=0.0)
    recommended_regime = Column(String(32), default="New Regime")
    tds_credits = Column(Float, default=0.0)
    refund_due = Column(Float, default=0.0)
    balance_payable = Column(Float, default=0.0)
    computation_json = Column(Text, nullable=True)
    data_source = Column(String(64), default="VALIDATED_BACKEND_DOCUMENTS")
    validation_status = Column(String(32), default="READY")
    validation_gate_json = Column(Text, nullable=True)
    selected_itr_form = Column(String(64), default="ITR-1")
    itr_selection_json = Column(Text, nullable=True)
    filing_package_json = Column(Text, nullable=True)
    ca_review_status = Column(String(32), default="PENDING_CA_REVIEW")
    ca_return_reason = Column(Text, nullable=True)
    is_ca_approved = Column(Boolean, default=False)
    ca_approver = Column(String(128), nullable=True)
    ca_sign_off_hash = Column(String(64), nullable=True)
    ca_notes = Column(Text, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    taxpayer = relationship("DBClientProfile", back_populates="tax_computations")


class DBDPDPConsent(Base):
    __tablename__ = "dpdp_consents"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), index=True, default="firm-sharma-01")
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), nullable=True, index=True)
    case_id = Column(String(64), nullable=True, index=True)
    pan = Column(String(10), index=True, nullable=False)
    client_name = Column(String(128), nullable=False)
    purpose = Column(Text, nullable=False)
    granted_at = Column(String(32), nullable=False)
    expires_at = Column(String(32), default="2027-03-31")
    ip_address = Column(String(45), default="127.0.0.1")
    status = Column(String(32), default="ACTIVE")
    verification_mode = Column(String(32), default="SIMULATED_OTP")
    token_hash = Column(String(64), nullable=True)

    taxpayer = relationship("DBClientProfile", back_populates="consents")


class DBAuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), index=True, default="firm-sharma-01")
    case_id = Column(String(64), nullable=True, index=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    actor = Column(String(128), nullable=False)
    action = Column(String(64), nullable=False)
    client_name = Column(String(128), nullable=True)
    pan = Column(String(10), nullable=True, index=True)
    details = Column(Text, nullable=False)
    ip_address = Column(String(45), default="127.0.0.1")
    category = Column(String(64), default="Compliance")


# ==============================================================================
# PHASE 2 — CANONICAL TAX DATA ARCHITECTURE & WORKBENCH TABLES
# ==============================================================================

class DBCanonicalTaxCase(Base):
    __tablename__ = "canonical_tax_cases"
    __table_args__ = (
        UniqueConstraint("firm_id", "case_id", name="uq_canonical_firm_case"),
    )

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), unique=True, index=True, nullable=False)
    client_pan = Column(String(10), index=True, nullable=False)
    tax_year = Column(String(16), index=True, nullable=False, default="2025-26")
    period_type = Column(String(24), nullable=False, default="ASSESSMENT_YEAR")
    statutory_version_id = Column(String(32), nullable=False, default="1961_AY2025_26")
    selected_itr_form = Column(String(64), nullable=False, default="ITR-1 (Sahaj)")
    recommended_regime = Column(String(32), nullable=False, default="NEW_REGIME_115BAC")
    snapshot_version = Column(Integer, nullable=False, default=1)
    snapshot_hash = Column(String(64), nullable=True)
    canonical_payload_json = Column(Text, nullable=False, default="{}")
    filing_status = Column(String(48), nullable=False, default="DRAFT", index=True)
    last_validated_snapshot_version = Column(Integer, nullable=True)
    last_validation_passed = Column(Boolean, nullable=False, default=False)
    last_validation_report_json = Column(Text, nullable=True)
    last_package_version = Column(String(32), nullable=True)
    last_package_checksum = Column(String(64), nullable=True)
    approved_snapshot_version = Column(Integer, nullable=True)
    approved_snapshot_hash = Column(String(64), nullable=True)
    approved_package_checksum = Column(String(64), nullable=True)
    last_synced_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_by = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    field_entries = relationship("DBCanonicalFieldEntry", back_populates="canonical_case", cascade="all, delete-orphan")
    field_audits = relationship("DBCanonicalFieldAudit", back_populates="canonical_case", cascade="all, delete-orphan")


class DBCanonicalFieldEntry(Base):
    __tablename__ = "canonical_field_entries"
    __table_args__ = (
        UniqueConstraint("canonical_case_id", "field_path", name="uq_canonical_case_field"),
    )

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=False)
    canonical_case_id = Column(String(64), ForeignKey("canonical_tax_cases.id"), index=True, nullable=False)
    tax_year = Column(String(16), nullable=False, default="2025-26")
    statutory_version_id = Column(String(32), nullable=False, default="1961_AY2025_26")
    section_key = Column(String(64), index=True, nullable=False)
    field_path = Column(String(128), index=True, nullable=False)
    field_label = Column(String(160), nullable=False)
    value_type = Column(String(24), nullable=False, default="currency")

    original_value_json = Column(Text, nullable=True)
    corrected_value_json = Column(Text, nullable=True)
    effective_value_json = Column(Text, nullable=True)

    source_document_id = Column(String(64), index=True, nullable=True)
    source_document_name = Column(String(256), nullable=True)
    source_page_number = Column(Integer, nullable=True)
    source_citation_json = Column(Text, nullable=True)

    field_status = Column(String(32), nullable=False, default="MISSING")  # AUTO_POPULATED | CLIENT_CONFIRMED | CA_CORRECTED | MISSING | REQUIRES_REVIEW
    corrected_by = Column(String(128), nullable=True)
    corrected_by_role = Column(String(32), nullable=True)
    correction_reason = Column(Text, nullable=True)
    corrected_at = Column(DateTime, nullable=True)
    client_confirmed_by = Column(String(128), nullable=True)
    client_confirmed_at = Column(DateTime, nullable=True)
    verified_by = Column(String(128), nullable=True)
    verified_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    canonical_case = relationship("DBCanonicalTaxCase", back_populates="field_entries")


class DBCanonicalFieldAudit(Base):
    __tablename__ = "canonical_field_audits"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=False)
    canonical_case_id = Column(String(64), ForeignKey("canonical_tax_cases.id"), index=True, nullable=False)
    field_path = Column(String(128), index=True, nullable=False)
    action = Column(String(48), nullable=False)  # EXTRACTED_SYNC | CLIENT_CONFIRMED | CA_CORRECTED | CA_VERIFIED | RECONCILIATION_RESOLVED | CLARIFICATION_APPLIED
    previous_value_json = Column(Text, nullable=True)
    new_value_json = Column(Text, nullable=True)
    actor_id = Column(String(64), nullable=False)
    actor_name = Column(String(128), nullable=False)
    actor_role = Column(String(32), nullable=False)
    reason = Column(Text, nullable=True)
    source_document_id = Column(String(64), nullable=True)
    source_page_number = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    canonical_case = relationship("DBCanonicalTaxCase", back_populates="field_audits")


class DBClientClarification(Base):
    __tablename__ = "client_clarifications"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=False)
    field_path = Column(String(128), index=True, nullable=False)
    question_title = Column(String(200), nullable=False)
    question_prompt = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="OPEN")  # OPEN | CLIENT_ANSWERED | CA_ACCEPTED | DISMISSED
    requested_by = Column(String(128), nullable=False)
    requested_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    client_response_text = Column(Text, nullable=True)
    client_submitted_value_json = Column(Text, nullable=True)
    responded_by = Column(String(128), nullable=True)
    responded_at = Column(DateTime, nullable=True)
    reviewed_by = Column(String(128), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    ca_internal_notes = Column(Text, nullable=True)


class DBFilingApproval(Base):
    __tablename__ = "filing_approvals"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=False)
    tax_year = Column(String(16), nullable=False, default="2025-26")
    selected_itr_form = Column(String(64), nullable=False)
    snapshot_version = Column(Integer, nullable=False)
    snapshot_hash = Column(String(64), nullable=False)
    package_version = Column(String(32), nullable=False)
    package_checksum = Column(String(64), nullable=False)
    official_schema_version = Column(String(64), nullable=False)
    official_schema_verified = Column(Boolean, nullable=False, default=False)
    action = Column(String(32), nullable=False)  # SUBMITTED_FOR_REVIEW | APPROVED | RETURNED | REJECTED
    actor_id = Column(String(64), nullable=False)
    actor_name = Column(String(128), nullable=False)
    actor_role = Column(String(32), nullable=False)
    remarks = Column(Text, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    invalidated_at = Column(DateTime, nullable=True)
    invalidation_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)


class DBFilingLifecycleEvent(Base):
    __tablename__ = "filing_lifecycle_events"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=False)
    from_status = Column(String(48), nullable=False)
    to_status = Column(String(48), nullable=False)
    snapshot_version = Column(Integer, nullable=True)
    snapshot_hash = Column(String(64), nullable=True)
    package_checksum = Column(String(64), nullable=True)
    actor_id = Column(String(64), nullable=False)
    actor_name = Column(String(128), nullable=False)
    actor_role = Column(String(32), nullable=False)
    remarks = Column(Text, nullable=True)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)


class DBFilingAcknowledgement(Base):
    __tablename__ = "filing_acknowledgements"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=False)
    client_pan = Column(String(10), index=True, nullable=False)
    tax_year = Column(String(16), index=True, nullable=False, default="2025-26")
    selected_itr_form = Column(String(64), nullable=False)
    snapshot_version = Column(Integer, nullable=False)
    package_checksum = Column(String(64), nullable=False)
    acknowledgement_number = Column(String(32), unique=True, index=True, nullable=False)
    submission_date = Column(String(24), nullable=False)
    submission_mode = Column(String(48), nullable=False)  # INCOME_TAX_PORTAL_OFFLINE_JSON | INCOME_TAX_PORTAL_ONLINE
    filing_type = Column(String(32), nullable=False, default="ORIGINAL_139_1")
    verification_status = Column(String(32), nullable=False, default="AWAITING_VERIFICATION")
    verification_mode = Column(String(48), nullable=True)
    verification_date = Column(String(24), nullable=True)
    verification_deadline_date = Column(String(24), nullable=True)
    transaction_id = Column(String(64), nullable=True)
    verified_by = Column(String(128), nullable=True)
    verified_by_id = Column(String(64), nullable=True)
    portal_outcome_confirmed = Column(Boolean, nullable=False, default=False)
    condonation_requested_at = Column(String(32), nullable=True)
    condonation_reason = Column(Text, nullable=True)
    condonation_decision = Column(String(32), nullable=True)
    condonation_decision_date = Column(String(24), nullable=True)
    condonation_evidence_ref = Column(String(128), nullable=True)
    late_filing_consequences = Column(Text, nullable=True)
    evidence_source = Column(String(64), nullable=True)
    reviewed_by = Column(String(128), nullable=True)
    reviewed_at = Column(String(32), nullable=True)
    evidence_checksum = Column(String(64), nullable=True)
    pdf_cross_check_json = Column(Text, nullable=True)
    defect_notice_ref = Column(String(64), nullable=True)
    verification_remarks = Column(Text, nullable=True)
    itrv_file_name = Column(String(256), nullable=True)
    itrv_file_sha256 = Column(String(64), nullable=True)
    itrv_file_size = Column(Integer, nullable=True)
    itrv_storage_path = Column(Text, nullable=True)
    storage_encrypted = Column(Boolean, default=False)
    retention_until = Column(DateTime, nullable=True)
    legal_hold = Column(Boolean, default=False)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    recorded_by = Column(String(128), nullable=False)
    recorded_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


# ==============================================================================
# PHASE 01 — DOCUMENT VERSIONS, EXTRACTION JOBS & GENERATED ARTIFACTS
# ==============================================================================

class DBDocumentVersion(Base):
    __tablename__ = "document_versions"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=True)
    document_id = Column(String(64), ForeignKey("uploaded_documents.id", ondelete="CASCADE"), index=True, nullable=False)
    parent_document_id = Column(String(64), nullable=True, index=True)
    version_number = Column(Integer, nullable=False, default=1)
    category = Column(String(64), nullable=False)
    original_filename = Column(String(256), nullable=False)
    sanitized_filename = Column(String(256), nullable=False)
    file_hash_sha256 = Column(String(64), index=True, nullable=False)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    storage_path = Column(String(512), nullable=False)
    is_latest = Column(Boolean, nullable=False, default=True)
    uploaded_by = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)


class DBExtractionJob(Base):
    __tablename__ = "extraction_jobs"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=True)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=True)
    document_id = Column(String(64), ForeignKey("uploaded_documents.id", ondelete="CASCADE"), index=True, nullable=False)
    extraction_engine = Column(String(64), nullable=False, default="DETERMINISTIC_PDF")
    status = Column(String(32), nullable=False, default="COMPLETED")
    evidence_score = Column(Float, nullable=True)
    page_count = Column(Integer, nullable=False, default=1)
    extracted_json_path = Column(String(512), nullable=True)
    error_detail = Column(Text, nullable=True)
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class DBGeneratedArtifact(Base):
    __tablename__ = "generated_artifacts"

    id = Column(String(64), primary_key=True, index=True)
    firm_id = Column(String(64), ForeignKey("firms.id"), index=True, nullable=False)
    client_id = Column(String(64), ForeignKey("taxpayer_profiles.id"), index=True, nullable=False)
    case_id = Column(String(64), ForeignKey("tax_cases.id"), index=True, nullable=True)
    source_document_id = Column(String(64), nullable=True, index=True)
    artifact_type = Column(String(64), nullable=False, index=True)
    stage_folder = Column(String(64), nullable=False)
    filename = Column(String(256), nullable=False)
    storage_path = Column(String(512), nullable=False)
    sha256 = Column(String(64), nullable=False)
    size_bytes = Column(Integer, nullable=False, default=0)
    version_number = Column(Integer, nullable=False, default=1)
    is_latest = Column(Boolean, nullable=False, default=True)
    is_reviewed_snapshot = Column(Boolean, nullable=False, default=False)
    review_locked = Column(Boolean, nullable=False, default=False)
    supersedes_artifact_id = Column(String(64), nullable=True)
    canonical_snapshot_version = Column(Integer, nullable=True)
    canonical_snapshot_hash = Column(String(64), nullable=True)
    created_by = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
