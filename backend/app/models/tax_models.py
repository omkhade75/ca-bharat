"""
Pydantic Models for 5 Statutory Heads of Income, Regime Optimization & Tax Computation
Governed by Finance Act, 2024 and Section 115BAC (AY 2025-26 & AY 2024-25)
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum

class TaxRegimeEnum(str, Enum):
    NEW_REGIME_115BAC = "NEW_REGIME_115BAC"
    OLD_REGIME = "OLD_REGIME"
    CORPORATE_PENDING_CA_INPUT = "CORPORATE_PENDING_CA_INPUT"

class IncomeHeadDetails(BaseModel):
    # Head 1: Salaries (Sec 15-17)
    income_salaries: float = 0.0
    salary_basic_plus_da: Optional[float] = None
    employer_category: Optional[str] = None  # CGOV | SGOV | PSU | PE | PESG | PEPS | PEO | OTH | NA

    # Head 2: House Property (Sec 22-27)
    income_house_property: float = 0.0  # Can be negative for interest u/s 24(b)
    house_properties: List[Dict[str, Any]] = Field(default_factory=list)

    # Head 3: Profits and Gains of Business / Profession (Sec 28-44)
    # Includes Sec 44ADA 50% deemed profit, Sec 44AD 6%/8% profit, Sec 44AE carriage, and actual books PGBP
    income_pgbp: float = 0.0
    is_presumptive_44ada: bool = False
    gross_professional_receipts: float = 0.0
    presumptive_election: Optional[str] = None  # 44AD | 44ADA | 44AE | None
    gross_turnover: float = 0.0
    digital_receipts: float = 0.0
    cash_receipts: float = 0.0
    any_other_mode_receipts: float = 0.0
    goods_carriages: List[Dict[str, Any]] = Field(default_factory=list)
    business_financials: Optional[Dict[str, Any]] = None
    depreciation_blocks: List[Dict[str, Any]] = Field(default_factory=list)
    business_adjustments_oi: Dict[str, Any] = Field(default_factory=dict)
    tax_audit_44ab: Dict[str, Any] = Field(default_factory=dict)
    gst_reconciliation: List[Dict[str, Any]] = Field(default_factory=list)

    # Head 4: Capital Gains (Sec 45-55), VDA (Sec 115BBH) & FII/FPI (Sec 115AD)
    stcg_111a: float = 0.0
    stcg_slab: float = 0.0
    ltcg_112a: float = 0.0
    ltcg_112: float = 0.0
    total_capital_gains: float = 0.0
    capital_gains_scrips_112a: List[Dict[str, Any]] = Field(default_factory=list)
    brought_forward_losses: Dict[str, Any] = Field(default_factory=dict)
    foreign_assets: Dict[str, Any] = Field(default_factory=dict)
    assets_and_liabilities: Dict[str, Any] = Field(default_factory=dict)
    vda_transactions: List[Dict[str, Any]] = Field(default_factory=list)
    vda_gross_income: float = 0.0
    sec_115ad_details: Dict[str, Any] = Field(default_factory=dict)
    manufacturing_account: Dict[str, Any] = Field(default_factory=dict)
    entity_inputs: Dict[str, Any] = Field(default_factory=dict)

    # Head 5: Other Sources (Sec 56-59)
    savings_interest: float = 0.0
    fd_interest: float = 0.0
    dividend_income: float = 0.0
    family_pension_income: float = 0.0
    other_sources_misc: float = 0.0
    total_other_sources: float = 0.0

    # Total Gross Income
    gross_total_income: float = 0.0

class DeductionsDetail(BaseModel):
    standard_deduction: float = 75000.0  # 75k New / 50k Old
    professional_tax: float = 0.0
    sec_80c: float = 0.0
    sec_80ccd_1b_nps: float = 0.0
    sec_80ccd_2_employer_nps: float = 0.0
    employer_category: Optional[str] = None
    sec_80d_health: float = 0.0
    sec_80d_self_family: Optional[float] = None
    sec_80d_parents: Optional[float] = None
    sec_80d_preventive_checkup: float = 0.0
    sec_80d_preventive_checkup_parents: Optional[float] = None
    sec_80d_preventive_paid_in_cash: bool = False
    sec_80d_medical_exp_senior_self: float = 0.0
    sec_80d_medical_exp_senior_parents: float = 0.0
    self_or_spouse_senior_citizen: bool = False
    parents_senior_citizen: bool = False
    sec_80d_self_has_insurance: bool = True
    sec_80d_parents_has_insurance: bool = True
    sec_80d_paid_in_cash: bool = False
    sec_80e_education_loan: float = 0.0
    sec_80dd_claim: bool = False
    sec_80dd_severe: bool = False
    sec_80dd_nature_of_disability: Optional[str] = None
    sec_80dd_type_of_disability: str = "2"
    sec_80dd_dependent_type: Optional[str] = None
    sec_80dd_dependent_pan: Optional[str] = None
    sec_80dd_dependent_aadhaar: Optional[str] = None
    sec_80dd_form_10ia_date: Optional[str] = None
    sec_80dd_form_10ia_ack: Optional[str] = None
    sec_80dd_udid: Optional[str] = None
    sec_80g_donations: float = 0.0
    sec_80g_entries: List[Dict[str, Any]] = Field(default_factory=list)
    sec_80gga_donations: float = 0.0
    sec_80gga_entries: List[Dict[str, Any]] = Field(default_factory=list)
    sec_80tta_ttb_interest: float = 0.0
    sec_80u_disability: float = 0.0
    sec_80u_severe: bool = False
    sec_80u_certificate_ref: Optional[str] = None
    sec_80u_udid_number: Optional[str] = None
    relief_us_89: float = 0.0
    relief_us_89_source: Optional[str] = None  # CA_MANUAL_VERIFIED | UNVERIFIED_MANUAL
    form_10e_filed: bool = False
    form_10e_ack_number: Optional[str] = None
    total_chapter_via_deductions: float = 0.0

class TaxComputationResult(BaseModel):
    regime: TaxRegimeEnum
    assessment_year: str = "2025-26"
    gross_total_income: float
    total_deductions: float
    total_taxable_income: float
    basic_tax: float
    rebate_87a: float
    tax_after_rebate: float
    surcharge: float
    health_and_education_cess: float
    total_tax_liability: float
    tds_tcs_credit: float
    advance_tax_paid: float
    self_assessment_tax_paid: float = 0.0
    total_prepaid_tax: float
    net_tax_payable_or_refund: float  # Negative indicates Refund
    effective_tax_rate: float
    is_refund: bool
    refund_amount: float
    tax_due_amount: float
    tax_before_rounding: Optional[float] = None
    rounded_base_tax_liability: Optional[float] = None
    base_tax_payable_before_interest_fees: Optional[float] = None
    statutory_version_id: Optional[str] = None
    taxpayer_age_used: Optional[int] = None
    age_bracket_label: Optional[str] = None
    family_pension_deduction: float = 0.0
    deduction_80ccd_2: float = 0.0
    deduction_80d_eligible: float = 0.0
    deduction_80dd_eligible: float = 0.0
    deduction_80g_eligible: float = 0.0
    deduction_80gga_eligible: float = 0.0
    deduction_80u_eligible: float = 0.0
    vda_taxable_income: float = 0.0
    vda_tax_115bbh: float = 0.0
    vda_disallowed_loss: float = 0.0
    sec_115ad_tax: float = 0.0
    amt_115jc_tax: float = 0.0
    amt_115jc_applicable: bool = False
    amt_credit_carried_forward_115jd: float = 0.0
    entity_tax_details: Dict[str, Any] = Field(default_factory=dict)
    relief_us_89: float = 0.0
    relief_us_89_source: Optional[str] = None
    form_10e_warning: Optional[str] = None
    sec_80u_certificate_warning: Optional[str] = None
    tax_after_relief_89: Optional[float] = None
    interest_234a: float = 0.0
    interest_234b: float = 0.0
    interest_234c: float = 0.0
    late_fee_234f: float = 0.0
    total_interest_and_fee: float = 0.0
    presumptive_summary: Dict[str, Any] = Field(default_factory=dict)
    loss_setoff_summary: Dict[str, Any] = Field(default_factory=dict)
    itr3_business_summary: Dict[str, Any] = Field(default_factory=dict)
    special_rate_income_tax: float = 0.0
    slab_trace: List[Dict[str, Any]] = Field(default_factory=list)
    interest_fee_status: str = "UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS"
    unresolved_adjustments_note: Optional[str] = (
        "Base tax liability only: Sections 234A/234B/234C interest, Section 234F late fees, "
        "filing date, and post-year challans are unresolved and excluded from remaining base tax payable."
    )

class RegimeComparisonResult(BaseModel):
    client_id: Optional[str] = None
    case_id: Optional[str] = None
    client_pan: str
    client_name: str
    assessment_year: str = "2025-26"
    is_corporate_preview: bool = False
    tax_liability_note: Optional[str] = None
    new_regime: Optional[TaxComputationResult] = None
    old_regime: Optional[TaxComputationResult] = None
    recommended_regime: TaxRegimeEnum = TaxRegimeEnum.NEW_REGIME_115BAC
    tax_savings: float = 0.0
    ca_sign_off_status: str = "PENDING_CA_REVIEW"  # PENDING_CA_REVIEW / CA_APPROVED
    ca_approver: Optional[str] = None
    ca_approval_timestamp: Optional[str] = None
    verification_hash: Optional[str] = None
    ca_notes: Optional[str] = None
    data_source: str = "VALIDATED_BACKEND_DOCUMENTS"
    validation_status: str = "READY"  # READY / UNVERIFIED_DOCS / UNRESOLVED_DISCREPANCIES
    validation_gate: Dict[str, Any] = Field(default_factory=dict)
    income_summary: Dict[str, Any] = Field(default_factory=dict)
    deductions_summary: Dict[str, Any] = Field(default_factory=dict)
    taxes_paid: Dict[str, Any] = Field(default_factory=dict)
    business_financials: Dict[str, Any] = Field(default_factory=dict)
    balance_sheet_financials: Dict[str, Any] = Field(default_factory=dict)
    house_property_details: Dict[str, Any] = Field(default_factory=dict)
    classified_non_revenue_items: Dict[str, Any] = Field(default_factory=dict)
    agricultural_financials: Dict[str, Any] = Field(default_factory=dict)
    financial_validation: Dict[str, Any] = Field(default_factory=dict)
    selected_itr_form: str = "ITR-1 (Sahaj)"
    missing_information_flags: List[str] = Field(default_factory=list)
    ca_return_reason: Optional[str] = None
    regime_comparison_reason: str = ""
    calculation_breakdown: Dict[str, Any] = Field(default_factory=dict)
