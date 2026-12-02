"""
Pydantic Schemas for the Canonical Structured Tax Data Model & Schedule-by-Schedule ITR Workbench.
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class CanonicalFieldResponse(BaseModel):
    field_path: str
    section_key: str
    field_label: str
    schedule_id: Optional[str] = None
    official_field_id: Optional[str] = None
    official_field_number: Optional[str] = None
    json_schema_path: Optional[str] = None
    official_reference_doc: Optional[str] = None
    official_reference_page: Optional[str] = None
    applicable_conditions: Optional[str] = None
    value_type: str = "currency"
    original_value: Any = None
    corrected_value: Any = None
    effective_value: Any = None
    field_status: str = "MISSING"  # AUTO_POPULATED | CLIENT_CONFIRMED | CA_CORRECTED | MISSING | REQUIRES_REVIEW
    preparation_state: str = "MISSING"  # EXTRACTED | CALCULATED | CA_CONFIRMED | MISSING | NEEDS_REVIEW | MANUAL_INPUT_REQUIRED | NOT_APPLICABLE | UNSUPPORTED
    requirement: str = "CONDITIONAL"
    validation_rule: str = "optional"
    validation_error: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_page_number: Optional[int] = None
    source_citation: Optional[Dict[str, Any]] = None
    corrected_by: Optional[str] = None
    corrected_by_role: Optional[str] = None
    correction_reason: Optional[str] = None
    corrected_at: Optional[str] = None
    verified_by: Optional[str] = None
    verified_at: Optional[str] = None
    client_confirmed_by: Optional[str] = None
    client_confirmed_at: Optional[str] = None
    client_question_prompt: Optional[str] = None


class CanonicalAuditEventView(BaseModel):
    id: str
    field_path: str
    action: str
    previous_value: Any = None
    new_value: Any = None
    actor_name: str
    actor_role: str
    reason: Optional[str] = None
    source_document_id: Optional[str] = None
    source_page_number: Optional[int] = None
    created_at: str


class ClientClarificationCAView(BaseModel):
    id: str
    field_path: str
    question_title: str
    question_prompt: str
    status: str
    requested_by: str
    requested_at: str
    client_response_text: Optional[str] = None
    client_submitted_value: Any = None
    responded_by: Optional[str] = None
    responded_at: Optional[str] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[str] = None
    ca_internal_notes: Optional[str] = None


class ClientClarificationPortalView(BaseModel):
    """Strictly strips internal CA review notes and partner metadata."""
    id: str
    field_path: str
    question_title: str
    question_prompt: str
    status: str
    requested_at: str
    client_response_text: Optional[str] = None
    client_submitted_value: Any = None
    responded_at: Optional[str] = None


class WorkbenchScheduleView(BaseModel):
    schedule_id: str
    title: str
    statutory_section: str
    populated_count: int
    missing_count: int
    review_count: int
    corrected_count: int
    not_applicable_count: int = 0
    unsupported_count: int = 0
    manual_input_count: int = 0
    applicable_count: int = 0
    completeness_pct: float = 0.0
    official_reference_doc: Optional[str] = None
    official_reference_url: Optional[str] = None
    official_reference_section: Optional[str] = None
    fields: List[CanonicalFieldResponse]


class ITRWorkbenchResponse(BaseModel):
    canonical_case_id: str
    firm_id: str
    client_id: str
    case_id: str
    client_pan: str
    client_name: str
    assessment_year: str
    period_type: str
    statutory_version_id: str
    selected_itr_form: str
    recommended_itr_form: str
    recommended_regime: str
    official_schema_version: str
    official_xsd_verified: bool = False
    official_schema_verified: bool = False
    official_cbdt_version: Optional[str] = None
    official_schema_sha256: Optional[str] = None
    official_validation_rules_url: Optional[str] = None
    official_source_url: Optional[str] = None
    schema_validation_note: str
    snapshot_version: int
    snapshot_hash: str
    filing_status: str = "DRAFT"
    filing_governance: Optional[Dict[str, Any]] = None
    ca_review_status: str
    is_ca_approved: bool
    ca_approver: Optional[str] = None
    completeness_pct: float
    total_fields: int
    applicable_fields: int = 0
    populated_fields: int
    missing_fields_count: int
    manual_input_required_count: int = 0
    unsupported_fields_count: int = 0
    not_applicable_fields_count: int = 0
    requires_review_count: int
    validation_errors: List[str]
    schedules: List[WorkbenchScheduleView]
    missing_field_prompts: List[Dict[str, Any]]
    clarifications: List[ClientClarificationCAView]
    computation_summary: Dict[str, Any]
    canonical_payload: Dict[str, Any]
    recent_field_audits: List[CanonicalAuditEventView]
