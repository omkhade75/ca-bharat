"""
Pydantic Models for 3-Way Reconciliation Matrix & Discrepancy Audits
Form 16 vs TRACES Form 26AS vs AIS/TIS with Section 143(1)(a) Notice Prevention
Preserves immutable original extracted values, source citations, CA corrections, and resolution history.
"""

from pydantic import BaseModel, Field, model_validator
from typing import Optional, List, Dict, Any
from enum import Enum


class MatchStatusEnum(str, Enum):
    MATCHED = "MATCHED"
    MISMATCH_VARIANCE = "MISMATCH_VARIANCE"
    MISSING_IN_CLIENT_DOC = "MISSING_IN_CLIENT_DOC"
    MISSING_IN_PORTAL_26AS = "MISSING_IN_PORTAL_26AS"
    AIS_UNRECORDED_INCOME = "AIS_UNRECORDED_INCOME"


class NoticeRiskEnum(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class ResolutionActionEnum(str, Enum):
    NO_ACTION = "NO_ACTION"
    CLAIM_PORTAL_SAFE = "CLAIM_PORTAL_SAFE"
    DRAFT_DEDUCTOR_RECTIFICATION = "DRAFT_DEDUCTOR_RECTIFICATION"
    ADD_TO_OTHER_SOURCES = "ADD_TO_OTHER_SOURCES"
    ACCEPT_CLIENT_DOCUMENT = "ACCEPT_CLIENT_DOCUMENT"
    ACCEPT_SOURCE = "ACCEPT_SOURCE"
    REQUEST_ADDITIONAL_INFO = "REQUEST_ADDITIONAL_INFO"
    CORRECT_WITH_REASON = "CORRECT_WITH_REASON"
    CLASSIFY_TRANSACTION = "CLASSIFY_TRANSACTION"
    MARK_DUPLICATE = "MARK_DUPLICATE"
    EXPLAIN_LEGITIMATE_DIFFERENCE = "EXPLAIN_LEGITIMATE_DIFFERENCE"
    RESOLVE_ISSUE = "RESOLVE_ISSUE"
    REJECT_UNSUPPORTED = "REJECT_UNSUPPORTED"
    EXCLUDE_NON_INCOME = "EXCLUDE_NON_INCOME"


class ReconciliationRow(BaseModel):
    id: str
    category: str
    field_label: str
    source_a_label: Optional[str] = None
    source_b_label: Optional[str] = None
    source_a_value: Optional[float] = None
    source_b_value: Optional[float] = None
    form_16_value: Optional[float] = None
    form_26as_value: Optional[float] = None
    ais_value: Optional[float] = None
    variance: float = 0.0
    signed_difference: Optional[float] = None
    absolute_difference: Optional[float] = None
    match_status: MatchStatusEnum = MatchStatusEnum.MATCHED
    notice_risk: NoticeRiskEnum = NoticeRiskEnum.LOW
    statutory_rule: str
    explanation: str
    simple_explanation: Optional[str] = None
    suggested_clarification_prompt: Optional[str] = None
    suggested_field_path: Optional[str] = None
    recommended_action: ResolutionActionEnum
    is_resolved: bool = True
    resolved_value: float = 0.0
    ca_notes: Optional[str] = None
    source_citations: List[Dict[str, Any]] = Field(default_factory=list)
    original_extracted_values: Dict[str, Any] = Field(default_factory=dict)
    ca_corrections_applied: List[Dict[str, Any]] = Field(default_factory=list)
    source_doc_ids: List[str] = Field(default_factory=list)
    followup_evidence_value: Optional[float] = None
    followup_doc_id: Optional[str] = None
    followup_doc_name: Optional[str] = None
    classification_label: Optional[str] = None
    discrepancy_category: Optional[str] = None
    resolved_by: Optional[str] = None
    resolved_at: Optional[str] = None
    resolution_action: Optional[str] = None

    @model_validator(mode="after")
    def _mirror_source_values(self):
        if self.source_a_value is None and self.form_16_value is not None:
            self.source_a_value = self.form_16_value
        if self.source_b_value is None:
            if self.form_26as_value is not None:
                self.source_b_value = self.form_26as_value
            elif self.ais_value is not None:
                self.source_b_value = self.ais_value
        return self


class ReconciliationMatrix(BaseModel):
    client_id: Optional[str] = None
    case_id: Optional[str] = None
    client_pan: str
    client_name: str
    assessment_year: str = "2025-26"
    rows: List[ReconciliationRow] = Field(default_factory=list)
    total_items: int = 0
    total_discrepancies: int = 0
    high_risk_count: int = 0
    all_reconciled: bool = True
    reconciled_at: Optional[str] = None
    ca_reviewer_name: Optional[str] = None
    data_source: str = "BACKEND_EXTRACTED_DOCS"
    source_documents: List[Dict[str, Any]] = Field(default_factory=list)
    validation_summary: Dict[str, Any] = Field(default_factory=dict)
