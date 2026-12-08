"""
Version-Controlled ITR Schedule Mapping Registry
Maps Canonical Tax Data Model paths -> Official ITR Schedule & Field Identifiers across
ITR-1, ITR-2, ITR-3, ITR-4, ITR-5, ITR-6, and ITR-7 for multiple Assessment Years.

Honesty Notice: Official CBDT XSD / JSON Schema files are external government artifacts.
This registry provides deterministic structural mapping and internal statutory rule checks,
and explicitly sets `official_xsd_verified=False` unless an official CBDT schema artifact is validated.
"""

import re
from typing import Dict, Any, List, Optional
from pydantic import BaseModel
from .statutory_versions import get_statutory_version, normalize_assessment_year
from .official_schema_registry import OfficialSchemaRegistry


class SchemaVersionSpec(BaseModel):
    itr_form: str
    assessment_year: str
    statutory_version_id: str
    official_schema_version: str
    official_xsd_verified: bool = False
    schema_validation_note: str
    official_schema_registry_id: Optional[str] = None
    official_cbdt_version: Optional[str] = None
    official_schema_sha256: Optional[str] = None
    official_schema_source_url: Optional[str] = None
    official_schema_available: bool = False


class ScheduleFieldMapping(BaseModel):
    itr_form: str
    assessment_year: str
    official_schema_version: str
    schedule_id: str
    field_id: str
    official_field_number: Optional[str] = None
    json_schema_path: Optional[str] = None
    official_reference_doc: Optional[str] = None
    official_reference_page: Optional[str] = None
    label: str
    source_canonical_field: str
    value_type: str = "currency"  # currency | text | enum | boolean | integer
    transformation_rule: str = "direct"
    validation_rule: str = "optional"
    requirement: str = "CONDITIONAL"  # MANDATORY | CONDITIONAL | OPTIONAL | UNSUPPORTED
    condition_note: Optional[str] = None
    client_question_prompt: Optional[str] = None
    manual_input_required: bool = False
    is_unsupported: bool = False


class ScheduleDefinition(BaseModel):
    schedule_id: str
    title: str
    statutory_section: str
    fields: List[ScheduleFieldMapping]


_SCHEMA_VERSION_BY_AY: Dict[str, Dict[str, str]] = {
    "2024-25": {
        "ITR-1": "CBDT-ITR1-AY2024-25-STRUCT-V1",
        "ITR-2": "CBDT-ITR2-AY2024-25-STRUCT-V1",
        "ITR-3": "CBDT-ITR3-AY2024-25-STRUCT-V1",
        "ITR-4": "CBDT-ITR4-AY2024-25-STRUCT-V1",
        "ITR-5": "CBDT-ITR5-AY2024-25-STRUCT-V1",
        "ITR-6": "CBDT-ITR6-AY2024-25-STRUCT-V1",
        "ITR-7": "CBDT-ITR7-AY2024-25-STRUCT-V1",
    },
    "2025-26": {
        "ITR-1": "CBDT-ITR1-AY2025-26-STRUCT-V1",
        "ITR-2": "CBDT-ITR2-AY2025-26-STRUCT-V1",
        "ITR-3": "CBDT-ITR3-AY2025-26-STRUCT-V1",
        "ITR-4": "CBDT-ITR4-AY2025-26-STRUCT-V1",
        "ITR-5": "CBDT-ITR5-AY2025-26-STRUCT-V1",
        "ITR-6": "CBDT-ITR6-AY2025-26-STRUCT-V1",
        "ITR-7": "CBDT-ITR7-AY2025-26-STRUCT-V1",
    },
    "2026-27": {
        "ITR-1": "CBDT-ITR1-AY2026-27-STRUCT-V1",
        "ITR-2": "CBDT-ITR2-AY2026-27-STRUCT-V1",
        "ITR-3": "CBDT-ITR3-AY2026-27-STRUCT-V1",
        "ITR-4": "CBDT-ITR4-AY2026-27-STRUCT-V1",
        "ITR-5": "CBDT-ITR5-AY2026-27-STRUCT-V1",
        "ITR-6": "CBDT-ITR6-AY2026-27-STRUCT-V1",
        "ITR-7": "CBDT-ITR7-AY2026-27-STRUCT-V1",
    },
}


def normalize_itr_form_code(form: Optional[str]) -> str:
    raw = str(form or "ITR-1").upper().strip()
    for code in ("ITR-1", "ITR-2", "ITR-3", "ITR-4", "ITR-5", "ITR-6", "ITR-7"):
        if raw.startswith(code):
            return code
    return "ITR-1"


_OFFICIAL_SCHEMA_PATH_MAP: Dict[str, Dict[str, Optional[str]]] = {
    "ITR-1": {
        "personal_info.pan": "ITR.ITR1.PersonalInfo.PAN",
        "personal_info.name": "ITR.ITR1.PersonalInfo.AssesseeName.SurNameOrOrgName",
        "personal_info.dob_or_doi": "ITR.ITR1.PersonalInfo.DOB",
        "personal_info.father_name": "ITR.ITR1.Verification.Declaration.FatherName",
        "personal_info.address_line": "ITR.ITR1.PersonalInfo.Address.LocalityOrArea",
        "personal_info.city": "ITR.ITR1.PersonalInfo.Address.CityOrTownOrDistrict",
        "personal_info.state_code": "ITR.ITR1.PersonalInfo.Address.StateCode",
        "personal_info.pin_code": "ITR.ITR1.PersonalInfo.Address.PinCode",
        "personal_info.email": "ITR.ITR1.PersonalInfo.Address.EmailAddress",
        "personal_info.mobile": "ITR.ITR1.PersonalInfo.Address.MobileNo",
        "residential_status.status": None,  # Resident-only statutory eligibility rule for ITR-1
        "residential_status.filing_section": "ITR.ITR1.FilingStatus.ReturnFileSec",
        "tax_computation.chosen_regime": "ITR.ITR1.FilingStatus.OptOutNewTaxRegime",
        "metadata.assessment_year": "ITR.ITR1.Form_ITR1.AssessmentYear",
        "salary.salary_17_1": "ITR.ITR1.ITR1_IncomeDeductions.Salary",
        "salary.perquisites_17_2": "ITR.ITR1.ITR1_IncomeDeductions.PerquisitesValue",
        "salary.exemptions_us_10": "ITR.ITR1.ITR1_IncomeDeductions.AllwncExemptUs10.TotalAllwncExemptUs10",
        "salary.standard_deduction_16ia": "ITR.ITR1.ITR1_IncomeDeductions.DeductionUs16ia",
        "salary.professional_tax_16iii": "ITR.ITR1.ITR1_IncomeDeductions.ProfessionalTaxUs16iii",
        "salary.net_salary": "ITR.ITR1.ITR1_IncomeDeductions.IncomeFromSal",
        "house_property.gross_rent_received": "ITR.ITR1.ITR1_IncomeDeductions.PropertyDetails[].Rentdetails.AnnualLetableValue",
        "house_property.municipal_tax_paid": "ITR.ITR1.ITR1_IncomeDeductions.PropertyDetails[].Rentdetails.LocalTaxes",
        "house_property.home_loan_interest_24b": "ITR.ITR1.ITR1_IncomeDeductions.PropertyDetails[].Rentdetails.IntOnBorwCap",
        "house_property.net_hp_income": "ITR.ITR1.ITR1_IncomeDeductions.TotalIncomeChargeableUnHP",
        "other_sources.savings_interest": "ITR.ITR1.ITR1_IncomeDeductions.OthersInc.OthersIncDtlsOthSrc[].OthSrcOthAmount",
        "other_sources.fd_interest": "ITR.ITR1.ITR1_IncomeDeductions.OthersInc.OthersIncDtlsOthSrc[].OthSrcOthAmount",
        "other_sources.dividend_income": "ITR.ITR1.ITR1_IncomeDeductions.OthersInc.OthersIncDtlsOthSrc[].DividendInc.DateRange.Upto15Of6",
        "other_sources.total_other_sources": "ITR.ITR1.ITR1_IncomeDeductions.IncomeOthSrc",
        "deductions.sec_80c": "ITR.ITR1.ITR1_IncomeDeductions.UsrDeductUndChapVIA.Section80C",
        "deductions.sec_80ccd_1b_nps": "ITR.ITR1.ITR1_IncomeDeductions.UsrDeductUndChapVIA.Section80CCD1B",
        "deductions.sec_80d_health": "ITR.ITR1.ITR1_IncomeDeductions.UsrDeductUndChapVIA.Section80D",
        "deductions.sec_80tta_ttb": "ITR.ITR1.ITR1_IncomeDeductions.UsrDeductUndChapVIA.Section80TTA",
        "taxes_paid.tds_salary_192": "ITR.ITR1.TDSonSalaries.TotalTDSonSalaries",
        "taxes_paid.tds_non_salary": "ITR.ITR1.TDSonOthThanSals.TotalTDSonOthThanSals",
        "taxes_paid.tcs_credits": "ITR.ITR1.ScheduleTCS.TotalSchTCS",
        "taxes_paid.advance_tax": "ITR.ITR1.TaxPaid.TaxesPaid.AdvanceTax",
        "taxes_paid.self_assessment_tax": "ITR.ITR1.TaxPaid.TaxesPaid.SelfAssessmentTax",
        "taxes_paid.total_taxes_paid": "ITR.ITR1.TaxPaid.TaxesPaid.TotalTaxesPaid",
        "tax_computation.gross_total_income": "ITR.ITR1.ITR1_IncomeDeductions.GrossTotIncome",
        "tax_computation.chosen_total_deductions": "ITR.ITR1.ITR1_IncomeDeductions.DeductUndChapVIA.TotalChapVIADeductions",
        "tax_computation.chosen_taxable_income": "ITR.ITR1.ITR1_IncomeDeductions.TotalIncome",
        "tax_computation.chosen_basic_tax": "ITR.ITR1.ITR1_TaxComputation.TotalTaxPayable",
        "tax_computation.chosen_rebate_87a": "ITR.ITR1.ITR1_TaxComputation.Rebate87A",
        "tax_computation.chosen_cess": "ITR.ITR1.ITR1_TaxComputation.EducationCess",
        "tax_computation.chosen_tax_liability": "ITR.ITR1.ITR1_TaxComputation.GrossTaxLiability",
        "tax_computation.net_tax_payable": "ITR.ITR1.TaxPaid.BalTaxPayable",
        "tax_computation.refund_due": "ITR.ITR1.Refund.RefundDue",
        "bank_details.bank_name": "ITR.ITR1.Refund.BankAccountDtls.AddtnlBankDetails[].BankName",
        "bank_details.ifsc_code": "ITR.ITR1.Refund.BankAccountDtls.AddtnlBankDetails[].IFSCCode",
        "bank_details.account_number": "ITR.ITR1.Refund.BankAccountDtls.AddtnlBankDetails[].BankAccountNo",
        "bank_details.account_type": "ITR.ITR1.Refund.BankAccountDtls.AddtnlBankDetails[].AccountType",
        "verification.capacity": "ITR.ITR1.Verification.Capacity",
        "verification.place": "ITR.ITR1.Verification.Place",
        "verification.ca_review_status": None,
    },
    "ITR-4": {
        "personal_info.pan": "ITR.ITR4.PersonalInfo.PAN",
        "personal_info.name": "ITR.ITR4.PersonalInfo.AssesseeName.SurNameOrOrgName",
        "personal_info.dob_or_doi": "ITR.ITR4.PersonalInfo.DOB",
        "personal_info.father_name": "ITR.ITR4.Verification.Declaration.FatherName",
        "personal_info.address_line": "ITR.ITR4.PersonalInfo.Address.LocalityOrArea",
        "personal_info.city": "ITR.ITR4.PersonalInfo.Address.CityOrTownOrDistrict",
        "personal_info.state_code": "ITR.ITR4.PersonalInfo.Address.StateCode",
        "personal_info.pin_code": "ITR.ITR4.PersonalInfo.Address.PinCode",
        "personal_info.email": "ITR.ITR4.PersonalInfo.Address.EmailAddress",
        "personal_info.mobile": "ITR.ITR4.PersonalInfo.Address.MobileNo",
        "residential_status.status": None,
        "residential_status.filing_section": "ITR.ITR4.FilingStatus.ReturnFileSec",
        "tax_computation.chosen_regime": "ITR.ITR4.FilingStatus.Form10IEAEarlierAYOldRegime",
        "metadata.assessment_year": "ITR.ITR4.Form_ITR4.AssessmentYear",
        "salary.salary_17_1": "ITR.ITR4.IncomeDeductions.Salary",
        "salary.perquisites_17_2": "ITR.ITR4.IncomeDeductions.PerquisitesValue",
        "salary.exemptions_us_10": "ITR.ITR4.IncomeDeductions.AllwncExemptUs10.TotalAllwncExemptUs10",
        "salary.standard_deduction_16ia": "ITR.ITR4.IncomeDeductions.DeductionUs16ia",
        "salary.professional_tax_16iii": "ITR.ITR4.IncomeDeductions.ProfessionalTaxUs16iii",
        "salary.net_salary": "ITR.ITR4.IncomeDeductions.IncomeFromSal",
        "house_property.gross_rent_received": "ITR.ITR4.IncomeDeductions.AnnualValue",
        "house_property.municipal_tax_paid": "ITR.ITR4.IncomeDeductions.AnnualValue",
        "house_property.home_loan_interest_24b": "ITR.ITR4.IncomeDeductions.InterestPayable",
        "house_property.net_hp_income": "ITR.ITR4.IncomeDeductions.TotalIncomeChargeableUnHP",
        "business_profession.gross_turnover": "ITR.ITR4.ScheduleBP.PersumptiveInc44AD.GrsTotalTrnOver",
        "business_profession.digital_receipts": "ITR.ITR4.ScheduleBP.PersumptiveInc44AD.GrsTrnOverBank",
        "business_profession.cash_receipts": "ITR.ITR4.ScheduleBP.PersumptiveInc44AD.GrsTotalTrnOverInCash",
        "business_profession.net_pgbp_profit": "ITR.ITR4.IncomeDeductions.IncomeFromBusinessProf",
        "other_sources.savings_interest": "ITR.ITR4.IncomeDeductions.IncomeOthSrc",
        "other_sources.fd_interest": "ITR.ITR4.IncomeDeductions.IncomeOthSrc",
        "other_sources.dividend_income": "ITR.ITR4.IncomeDeductions.IncomeOthSrc",
        "other_sources.total_other_sources": "ITR.ITR4.IncomeDeductions.IncomeOthSrc",
        "deductions.sec_80c": "ITR.ITR4.IncomeDeductions.UsrDeductUndChapVIA.Section80C",
        "deductions.sec_80ccd_1b_nps": "ITR.ITR4.IncomeDeductions.UsrDeductUndChapVIA.Section80CCD1B",
        "deductions.sec_80d_health": "ITR.ITR4.IncomeDeductions.UsrDeductUndChapVIA.Section80D",
        "deductions.sec_80tta_ttb": "ITR.ITR4.IncomeDeductions.UsrDeductUndChapVIA.Section80TTA",
        "taxes_paid.tds_salary_192": "ITR.ITR4.TDSonSalaries.TotalTDSonSalaries",
        "taxes_paid.tds_non_salary": "ITR.ITR4.TDSonOthThanSals.TotalTDSonOthThanSals",
        "taxes_paid.tcs_credits": "ITR.ITR4.ScheduleTCS.TotalSchTCS",
        "taxes_paid.advance_tax": "ITR.ITR4.TaxPaid.TaxesPaid.AdvanceTax",
        "taxes_paid.self_assessment_tax": "ITR.ITR4.TaxPaid.TaxesPaid.SelfAssessmentTax",
        "taxes_paid.total_taxes_paid": "ITR.ITR4.TaxPaid.TaxesPaid.TotalTaxesPaid",
        "tax_computation.gross_total_income": "ITR.ITR4.IncomeDeductions.GrossTotIncome",
        "tax_computation.chosen_total_deductions": "ITR.ITR4.IncomeDeductions.DeductUndChapVIA.TotalChapVIADeductions",
        "tax_computation.chosen_taxable_income": "ITR.ITR4.IncomeDeductions.TotalIncome",
        "tax_computation.chosen_basic_tax": "ITR.ITR4.TaxComputation.TotalTaxPayable",
        "tax_computation.chosen_rebate_87a": "ITR.ITR4.TaxComputation.Rebate87A",
        "tax_computation.chosen_cess": "ITR.ITR4.TaxComputation.EducationCess",
        "tax_computation.chosen_tax_liability": "ITR.ITR4.TaxComputation.GrossTaxLiability",
        "tax_computation.net_tax_payable": "ITR.ITR4.TaxPaid.BalTaxPayable",
        "tax_computation.refund_due": "ITR.ITR4.Refund.RefundDue",
        "bank_details.bank_name": "ITR.ITR4.Refund.BankAccountDtls.AddtnlBankDetails[].BankName",
        "bank_details.ifsc_code": "ITR.ITR4.Refund.BankAccountDtls.AddtnlBankDetails[].IFSCCode",
        "bank_details.account_number": "ITR.ITR4.Refund.BankAccountDtls.AddtnlBankDetails[].BankAccountNo",
        "bank_details.account_type": "ITR.ITR4.Refund.BankAccountDtls.AddtnlBankDetails[].AccountType",
        "verification.capacity": "ITR.ITR4.Verification.Capacity",
        "verification.place": "ITR.ITR4.Verification.Place",
        "verification.ca_review_status": None,
    },
    "ITR-2": {
        "personal_info.pan": "ITR.ITR2.PartA_GEN1.PersonalInfo.PAN",
        "personal_info.name": "ITR.ITR2.PartA_GEN1.PersonalInfo.AssesseeName.SurNameOrOrgName",
        "personal_info.dob_or_doi": "ITR.ITR2.PartA_GEN1.PersonalInfo.DOB",
        "personal_info.father_name": "ITR.ITR2.Verification.Declaration.FatherName",
        "personal_info.address_line": "ITR.ITR2.PartA_GEN1.PersonalInfo.Address.LocalityOrArea",
        "personal_info.city": "ITR.ITR2.PartA_GEN1.PersonalInfo.Address.CityOrTownOrDistrict",
        "personal_info.state_code": "ITR.ITR2.PartA_GEN1.PersonalInfo.Address.StateCode",
        "personal_info.pin_code": "ITR.ITR2.PartA_GEN1.PersonalInfo.Address.PinCode",
        "personal_info.email": "ITR.ITR2.PartA_GEN1.PersonalInfo.Address.EmailAddress",
        "personal_info.mobile": "ITR.ITR2.PartA_GEN1.PersonalInfo.Address.MobileNo",
        "residential_status.status": "ITR.ITR2.PartA_GEN1.FilingStatus.ResidentialStatus",
        "residential_status.filing_section": "ITR.ITR2.PartA_GEN1.FilingStatus.ReturnFileSec",
        "tax_computation.chosen_regime": "ITR.ITR2.PartA_GEN1.FilingStatus.OptOutNewTaxRegime",
        "metadata.assessment_year": "ITR.ITR2.Form_ITR2.AssessmentYear",
        "salary.salary_17_1": "ITR.ITR2.ScheduleS.Salaries[].Salarys.Salary",
        "salary.perquisites_17_2": "ITR.ITR2.ScheduleS.Salaries[].Salarys.ValueOfPerquisites",
        "salary.exemptions_us_10": "ITR.ITR2.ScheduleS.AllwncExemptUs10.AllwncExemptUs10Dtls[].SalOthAmount",
        "salary.standard_deduction_16ia": "ITR.ITR2.ScheduleS.DeductionUnderSection16ia",
        "salary.professional_tax_16iii": "ITR.ITR2.ScheduleS.ProfessionalTaxUs16iii",
        "salary.net_salary": "ITR.ITR2.ScheduleS.TotIncUnderHeadSalaries",
        "house_property.gross_rent_received": "ITR.ITR2.ScheduleHP.PropertyDetails[].Rentdetails.AnnualLetableValue",
        "house_property.municipal_tax_paid": "ITR.ITR2.ScheduleHP.PropertyDetails[].Rentdetails.LocalTaxes",
        "house_property.home_loan_interest_24b": "ITR.ITR2.ScheduleHP.PropertyDetails[].Rentdetails.IntOnBorwCap",
        "house_property.net_hp_income": "ITR.ITR2.ScheduleHP.TotalIncomeChargeableUnHP",
        "capital_gains.stcg_111a": "ITR.ITR2.ScheduleCGFor23.CurrYrLosses.InStcg20Per.CurrYrCapGain",
        "capital_gains.ltcg_112a": "ITR.ITR2.Schedule112A.TotalBalance112A",
        "capital_gains.ltcg_112": "ITR.ITR2.ScheduleCGFor23.LongTermCapGain23.SaleofLandBuild.TotalLTCGImmblPrprty",
        "capital_gains.total_capital_gains": "ITR.ITR2.ScheduleCGFor23.TotScheduleCGFor23",
        "other_sources.savings_interest": "ITR.ITR2.ScheduleOS.IncOthThanOwnRaceHorse.IntrstFrmSavingBank",
        "other_sources.fd_interest": "ITR.ITR2.ScheduleOS.IncOthThanOwnRaceHorse.IntrstFrmTermDeposit",
        "other_sources.dividend_income": "ITR.ITR2.ScheduleOS.IncOthThanOwnRaceHorse.DividendGross",
        "other_sources.total_other_sources": "ITR.ITR2.ScheduleOS.TotOthSrcNoRaceHorse",
        "deductions.sec_80c": "ITR.ITR2.ScheduleVIA.UsrDeductUndChapVIA.Section80C",
        "deductions.sec_80ccd_1b_nps": "ITR.ITR2.ScheduleVIA.UsrDeductUndChapVIA.Section80CCD1B",
        "deductions.sec_80d_health": "ITR.ITR2.ScheduleVIA.UsrDeductUndChapVIA.Section80D",
        "deductions.sec_80tta_ttb": "ITR.ITR2.ScheduleVIA.UsrDeductUndChapVIA.Section80TTA",
        "taxes_paid.tds_salary_192": "ITR.ITR2.ScheduleTDS1.TotalTDSonSalaries",
        "taxes_paid.tds_non_salary": "ITR.ITR2.ScheduleTDS2.TotalTDSonOthThanSals",
        "taxes_paid.tcs_credits": "ITR.ITR2.ScheduleTCS.TotalSchTCS",
        "taxes_paid.advance_tax": "ITR.ITR2.PartB_TTI.TaxPaid.TaxesPaid.AdvanceTax",
        "taxes_paid.self_assessment_tax": "ITR.ITR2.PartB_TTI.TaxPaid.TaxesPaid.SelfAssessmentTax",
        "taxes_paid.total_taxes_paid": "ITR.ITR2.PartB_TTI.TaxPaid.TaxesPaid.TotalTaxesPaid",
        "disclosures.is_director": "ITR.ITR2.PartA_GEN1.FilingStatus.CompDirectorPrvYrFlg",
        "disclosures.holds_unlisted_equity": "ITR.ITR2.PartA_GEN1.FilingStatus.HeldUnlistedEqShrPrYrFlg",
        "disclosures.has_foreign_assets": "ITR.ITR2.PartB_TTI.AssetOutIndiaFlag",
        "tax_computation.gross_total_income": "ITR.ITR2.PartB-TI.GrossTotalIncome",
        "tax_computation.chosen_total_deductions": "ITR.ITR2.PartB-TI.DeductionsUnderScheduleVIA",
        "tax_computation.chosen_taxable_income": "ITR.ITR2.PartB-TI.TotalIncome",
        "tax_computation.chosen_basic_tax": "ITR.ITR2.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.TaxPayableOnTotInc",
        "tax_computation.chosen_rebate_87a": "ITR.ITR2.PartB_TTI.ComputationOfTaxLiability.Rebate87A",
        "tax_computation.chosen_cess": "ITR.ITR2.PartB_TTI.ComputationOfTaxLiability.EducationCess",
        "tax_computation.chosen_tax_liability": "ITR.ITR2.PartB_TTI.ComputationOfTaxLiability.GrossTaxLiability",
        "tax_computation.net_tax_payable": "ITR.ITR2.PartB_TTI.TaxPaid.BalTaxPayable",
        "tax_computation.refund_due": "ITR.ITR2.PartB_TTI.Refund.RefundDue",
        "bank_details.bank_name": "ITR.ITR2.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].BankName",
        "bank_details.ifsc_code": "ITR.ITR2.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].IFSCCode",
        "bank_details.account_number": "ITR.ITR2.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].BankAccountNo",
        "bank_details.account_type": "ITR.ITR2.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].AccountType",
        "verification.capacity": "ITR.ITR2.Verification.Capacity",
        "verification.place": "ITR.ITR2.Verification.Place",
        "verification.ca_review_status": None,
    },
    "ITR-3": {
        "personal_info.pan": "ITR.ITR3.PartA_GEN1.PersonalInfo.PAN",
        "personal_info.name": "ITR.ITR3.PartA_GEN1.PersonalInfo.AssesseeName.SurNameOrOrgName",
        "personal_info.dob_or_doi": "ITR.ITR3.PartA_GEN1.PersonalInfo.DOB",
        "personal_info.father_name": "ITR.ITR3.Verification.Declaration.FatherName",
        "personal_info.address_line": "ITR.ITR3.PartA_GEN1.PersonalInfo.Address.LocalityOrArea",
        "personal_info.city": "ITR.ITR3.PartA_GEN1.PersonalInfo.Address.CityOrTownOrDistrict",
        "personal_info.state_code": "ITR.ITR3.PartA_GEN1.PersonalInfo.Address.StateCode",
        "personal_info.pin_code": "ITR.ITR3.PartA_GEN1.PersonalInfo.Address.PinCode",
        "personal_info.email": "ITR.ITR3.PartA_GEN1.PersonalInfo.Address.EmailAddress",
        "personal_info.mobile": "ITR.ITR3.PartA_GEN1.PersonalInfo.Address.MobileNo",
        "residential_status.status": "ITR.ITR3.PartA_GEN1.FilingStatus.ResidentialStatus",
        "residential_status.filing_section": "ITR.ITR3.PartA_GEN1.FilingStatus.ReturnFileSec",
        "tax_computation.chosen_regime": "ITR.ITR3.PartA_GEN1.FilingStatus.IncFrmBusOrProf",
        "metadata.assessment_year": "ITR.ITR3.Form_ITR3.AssessmentYear",
        "salary.salary_17_1": "ITR.ITR3.ScheduleS.Salaries[].Salarys.Salary",
        "salary.perquisites_17_2": "ITR.ITR3.ScheduleS.Salaries[].Salarys.ValueOfPerquisites",
        "salary.exemptions_us_10": "ITR.ITR3.ScheduleS.AllwncExemptUs10.AllwncExemptUs10Dtls[].SalOthAmount",
        "salary.standard_deduction_16ia": "ITR.ITR3.ScheduleS.DeductionUnderSection16ia",
        "salary.professional_tax_16iii": "ITR.ITR3.ScheduleS.ProfessionalTaxUs16iii",
        "salary.net_salary": "ITR.ITR3.ScheduleS.TotIncUnderHeadSalaries",
        "house_property.gross_rent_received": "ITR.ITR3.ScheduleHP.PropertyDetails[].Rentdetails.AnnualLetableValue",
        "house_property.municipal_tax_paid": "ITR.ITR3.ScheduleHP.PropertyDetails[].Rentdetails.LocalTaxes",
        "house_property.home_loan_interest_24b": "ITR.ITR3.ScheduleHP.PropertyDetails[].Rentdetails.IntOnBorwCap",
        "house_property.net_hp_income": "ITR.ITR3.ScheduleHP.TotalIncomeChargeableUnHP",
        "business_profession.gross_turnover": "ITR.ITR3.TradingAccount.SalesGrossReceiptsTotal",
        "business_profession.total_expenses": "ITR.ITR3.TradingAccount.DirectExpensesTotal",
        "business_profession.digital_receipts": "ITR.ITR3.PARTA_PL.NoBooksOfAccPL.GrsRcptAccPayeeOrBankMode",
        "business_profession.cash_receipts": "ITR.ITR3.PARTA_PL.NoBooksOfAccPL.GrsRcptOtherMode",
        "business_profession.net_pgbp_profit": "ITR.ITR3.ITR3ScheduleBP.BusinessIncOthThanSpec.ProfBfrTaxPL",
        "balance_sheet.fixed_assets": "ITR.ITR3.PARTA_BS.FundApply.FixedAsset.NetBlock",
        "balance_sheet.receivables": "ITR.ITR3.PARTA_BS.FundApply.CurrAssetLoanAdv.CurrAsset.SndryDebtors",
        "balance_sheet.bank_balance": "ITR.ITR3.PARTA_BS.FundApply.CurrAssetLoanAdv.CurrAsset.CashOrBankBal.TotCashOrBankBal",
        "balance_sheet.total_assets": "ITR.ITR3.PARTA_BS.FundApply.TotFundApply",
        "balance_sheet.share_capital": "ITR.ITR3.PARTA_BS.FundSrc.PropFund.PropCap",
        "balance_sheet.borrowings": "ITR.ITR3.PARTA_BS.FundSrc.LoanFunds.TotLoanFund",
        "balance_sheet.payables": "ITR.ITR3.PARTA_BS.FundApply.CurrAssetLoanAdv.CurrLiabilitiesProv.CurrLiabilities.SundryCred",
        "balance_sheet.total_liabilities_and_equity": "ITR.ITR3.PARTA_BS.FundSrc.TotFundSrc",
        "capital_gains.stcg_111a": "ITR.ITR3.ScheduleCGFor23.CurrYrLosses.InStcg20Per.CurrYrCapGain",
        "capital_gains.ltcg_112a": "ITR.ITR3.ScheduleCGFor23.LongTermCapGain23.SaleOfEquityShareUs112A.CapgainonAssets",
        "capital_gains.ltcg_112": "ITR.ITR3.ScheduleCGFor23.LongTermCapGain23.SaleofLandBuild.TotalLTCGImmblPrprty",
        "capital_gains.total_capital_gains": "ITR.ITR3.ScheduleCGFor23.TotScheduleCGFor23",
        "other_sources.savings_interest": "ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.IntrstFrmSavingBank",
        "other_sources.fd_interest": "ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.IntrstFrmTermDeposit",
        "other_sources.dividend_income": "ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.DividendGross",
        "other_sources.total_other_sources": "ITR.ITR3.ScheduleOS.IncOthThanOwnRaceHorse.GrossIncChrgblTaxAtAppRate",
        "deductions.sec_80c": "ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80C",
        "deductions.sec_80ccd_1b_nps": "ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80CCD1B",
        "deductions.sec_80d_health": "ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80D",
        "deductions.sec_80tta_ttb": "ITR.ITR3.ScheduleVIA.UsrDeductUndChapVIA.Section80TTA",
        "taxes_paid.tds_salary_192": "ITR.ITR3.ScheduleTDS1.TotalTDSonSalaries",
        "taxes_paid.tds_non_salary": "ITR.ITR3.ScheduleTDS2.TotalTDSonOthThanSals",
        "taxes_paid.tcs_credits": "ITR.ITR3.ScheduleTCS.TotalSchTCS",
        "taxes_paid.advance_tax": "ITR.ITR3.PartB_TTI.TaxPaid.TaxesPaid.AdvanceTax",
        "taxes_paid.self_assessment_tax": "ITR.ITR3.PartB_TTI.TaxPaid.TaxesPaid.SelfAssessmentTax",
        "taxes_paid.total_taxes_paid": "ITR.ITR3.PartB_TTI.TaxPaid.TaxesPaid.TotalTaxesPaid",
        "disclosures.is_director": "ITR.ITR3.PartA_GEN1.FilingStatus.CompDirectorPrvYrFlg",
        "disclosures.holds_unlisted_equity": "ITR.ITR3.PartA_GEN1.FilingStatus.HeldUnlistedEqShrPrYrFlg",
        "disclosures.has_foreign_assets": "ITR.ITR3.PartB_TTI.AssetOutIndiaFlag",
        "tax_computation.gross_total_income": "ITR.ITR3.PartB-TI.GrossTotalIncome",
        "tax_computation.chosen_total_deductions": "ITR.ITR3.PartB-TI.DeductionsUndSchVIADtl.TotDeductUndSchVIA",
        "tax_computation.chosen_taxable_income": "ITR.ITR3.PartB-TI.TotalIncome",
        "tax_computation.chosen_basic_tax": "ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.TaxPayableOnTotInc",
        "tax_computation.chosen_rebate_87a": "ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.Rebate87A",
        "tax_computation.chosen_cess": "ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.EducationCess",
        "tax_computation.chosen_tax_liability": "ITR.ITR3.PartB_TTI.ComputationOfTaxLiability.TaxPayableOnTI.GrossTaxLiability",
        "tax_computation.net_tax_payable": "ITR.ITR3.PartB_TTI.TaxPaid.BalTaxPayable",
        "tax_computation.refund_due": "ITR.ITR3.PartB_TTI.Refund.RefundDue",
        "bank_details.bank_name": "ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].BankName",
        "bank_details.ifsc_code": "ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].IFSCCode",
        "bank_details.account_number": "ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].BankAccountNo",
        "bank_details.account_type": "ITR.ITR3.PartB_TTI.Refund.BankAccountDtls.AddtnlBankDetails[].AccountType",
        "verification.capacity": "ITR.ITR3.Verification.Capacity",
        "verification.place": "ITR.ITR3.Verification.Place",
        "verification.ca_review_status": None,
    },
}


def _mk_field(
    form_code: str,
    ay: str,
    schema_ver: str,
    schedule_id: str,
    field_id: str,
    label: str,
    canonical_field: str,
    value_type: str = "currency",
    transformation_rule: str = "direct",
    validation_rule: str = "non_negative",
    requirement: str = "CONDITIONAL",
    condition_note: Optional[str] = None,
    client_question_prompt: Optional[str] = None,
    official_field_number: Optional[str] = None,
    json_schema_path: Optional[str] = None,
    is_unsupported: bool = False,
) -> ScheduleFieldMapping:
    root_form = form_code.replace("-", "")
    form_map = _OFFICIAL_SCHEMA_PATH_MAP.get(form_code)
    if form_map is not None and canonical_field in form_map:
        resolved_json_path = form_map[canonical_field]
    elif canonical_field == "verification.ca_review_status":
        resolved_json_path = None
    elif form_code in ("ITR-5", "ITR-6", "ITR-7"):
        resolved_json_path = None
    else:
        resolved_json_path = json_schema_path or f"ITR.{root_form}.{field_id}"
    return ScheduleFieldMapping(
        itr_form=form_code,
        assessment_year=ay,
        official_schema_version=schema_ver,
        schedule_id=schedule_id,
        field_id=field_id,
        official_field_number=official_field_number or field_id.split(".")[-1],
        json_schema_path=resolved_json_path,
        label=label,
        source_canonical_field=canonical_field,
        value_type=value_type,
        transformation_rule=transformation_rule,
        validation_rule=validation_rule,
        requirement=requirement,
        condition_note=condition_note,
        client_question_prompt=client_question_prompt,
        is_unsupported=is_unsupported,
    )


class ITRScheduleRegistry:
    """Central registry building versioned ITR schedules & running field-level statutory rules."""

    @classmethod
    def get_schema_spec(cls, itr_form: Optional[str], assessment_year: Optional[str] = None) -> SchemaVersionSpec:
        form_code = normalize_itr_form_code(itr_form)
        law = get_statutory_version(assessment_year)
        ay = law.assessment_year
        schema_ver = _SCHEMA_VERSION_BY_AY.get(ay, _SCHEMA_VERSION_BY_AY["2025-26"]).get(form_code, f"CBDT-{form_code}-STRUCT-V1")
        off_meta = OfficialSchemaRegistry.get_schema_metadata(form_code, ay)
        note = (
            f"Registered official CBDT schema {off_meta.official_schema_version} (SHA-256 {off_meta.actual_sha256[:12]}...) "
            f"under {law.governing_law} ({law.finance_act}, effective {law.effective_date}). Validation executes local Draft-04 + Category-A checks; never proves live portal acceptance."
            if off_meta.supported_for_validation
            else f"{off_meta.status_note} Internal schedule mapping ({schema_ver}) is not officially verified."
        )
        return SchemaVersionSpec(
            itr_form=form_code,
            assessment_year=ay,
            statutory_version_id=law.statutory_version_id,
            official_schema_version=schema_ver,
            official_xsd_verified=False,
            schema_validation_note=note,
            official_schema_registry_id=off_meta.schema_id,
            official_cbdt_version=off_meta.official_schema_version,
            official_schema_sha256=off_meta.actual_sha256 or off_meta.expected_sha256,
            official_schema_source_url=off_meta.official_source_url,
            official_schema_available=off_meta.supported_for_validation,
        )

    @classmethod
    def get_schedules_for_form(
        cls, itr_form: Optional[str], assessment_year: Optional[str] = None
    ) -> List[ScheduleDefinition]:
        spec = cls.get_schema_spec(itr_form, assessment_year)
        fc = spec.itr_form
        ay = spec.assessment_year
        sv = spec.official_schema_version

        def fld(sid: str, fid: str, lbl: str, cpath: str, **kw) -> ScheduleFieldMapping:
            return _mk_field(fc, ay, sv, sid, fid, lbl, cpath, **kw)

        schedules: List[ScheduleDefinition] = []

        # 1. Personal Information
        schedules.append(
            ScheduleDefinition(
                schedule_id="PartA_GEN",
                title="Personal Information",
                statutory_section="Rule 12 & Section 139A",
                fields=[
                    fld("PartA_GEN", "PersonalInfo.PAN", "Permanent Account Number (PAN)", "personal_info.pan", value_type="text", validation_rule="pan_regex", requirement="MANDATORY"),
                    fld("PartA_GEN", "PersonalInfo.AssesseeName", "Taxpayer Legal Name", "personal_info.name", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY"),
                    fld("PartA_GEN", "PersonalInfo.DOB", "Date of Birth / Incorporation (YYYY-MM-DD)", "personal_info.dob_or_doi", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY", client_question_prompt="Please confirm your Date of Birth / Date of Incorporation (YYYY-MM-DD)."),
                    fld("PartA_GEN", "PersonalInfo.FatherName", "Father's Name (Verification Declaration)", "personal_info.father_name", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY", client_question_prompt="Please provide your Father's full name as on PAN card."),
                    fld("PartA_GEN", "PersonalInfo.Address", "Street / Flat / Locality Address", "personal_info.address_line", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY", client_question_prompt="Confirm your complete residential address."),
                    fld("PartA_GEN", "PersonalInfo.City", "City / Town / District", "personal_info.city", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY"),
                    fld("PartA_GEN", "PersonalInfo.StateCode", "State Code (CBDT 01-37)", "personal_info.state_code", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY"),
                    fld("PartA_GEN", "PersonalInfo.PinCode", "PIN Code (6 digits)", "personal_info.pin_code", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY"),
                    fld("PartA_GEN", "PersonalInfo.EmailAddress", "Registered Email", "personal_info.email", value_type="text", validation_rule="required_email", requirement="MANDATORY", client_question_prompt="Confirm your active email address for Income Tax notices."),
                    fld("PartA_GEN", "PersonalInfo.MobileNo", "Mobile Number", "personal_info.mobile", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY", client_question_prompt="Confirm your Aadhaar-linked mobile number."),
                ],
            )
        )

        # 2. Filing Status
        schedules.append(
            ScheduleDefinition(
                schedule_id="FilingStatus",
                title="Filing & Residential Status",
                statutory_section="Section 6 & Section 139(1)",
                fields=[
                    fld("FilingStatus", "FilingStatus.ResidentialStatus", "Residential Status", "residential_status.status", value_type="enum", validation_rule="required_non_empty", requirement="MANDATORY"),
                    fld("FilingStatus", "FilingStatus.ReturnFileSec", "Filing Section (139(1)/139(4))", "residential_status.filing_section", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY"),
                    fld("FilingStatus", "FilingStatus.OptOutNewTaxRegime", "Tax Regime Selection", "tax_computation.chosen_regime", value_type="enum", transformation_rule="opt_out_115bac_flag", validation_rule="required_non_empty", requirement="MANDATORY"),
                    fld("FilingStatus", "FilingStatus.TaxYear", "Assessment Year / Tax Year", "metadata.assessment_year", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY"),
                ],
            )
        )

        # 3. Salary Schedule (ITR-1, ITR-2, ITR-3, ITR-4)
        if fc in ("ITR-1", "ITR-2", "ITR-3", "ITR-4"):
            schedules.append(
                ScheduleDefinition(
                    schedule_id="Schedule_S",
                    title="Salary",
                    statutory_section="Sections 15 to 17",
                    fields=[
                        fld("Schedule_S", "ScheduleS.SalaryUs17_1", "Salary u/s 17(1)", "salary.salary_17_1", validation_rule="non_negative", requirement="CONDITIONAL", client_question_prompt="Confirm your total basic & taxable salary received during the year."),
                        fld("Schedule_S", "ScheduleS.PerquisitesUs17_2", "Value of Perquisites u/s 17(2)", "salary.perquisites_17_2", validation_rule="non_negative", requirement="OPTIONAL"),
                        fld("Schedule_S", "ScheduleS.ExemptAllowances10", "Exempt Allowances u/s 10 (HRA/LTA)", "salary.exemptions_us_10", validation_rule="non_negative", requirement="OPTIONAL"),
                        fld("Schedule_S", "ScheduleS.StandardDeduction16ia", "Standard Deduction u/s 16(ia)", "salary.standard_deduction_16ia", transformation_rule="new_or_old_regime_std_ded", validation_rule="non_negative", requirement="CONDITIONAL"),
                        fld("Schedule_S", "ScheduleS.ProfessionalTax16iii", "Professional Tax u/s 16(iii)", "salary.professional_tax_16iii", validation_rule="non_negative", requirement="OPTIONAL"),
                        fld("Schedule_S", "ScheduleS.NetSalaryIncome", "Income Chargeable under Head Salaries", "salary.net_salary", transformation_rule="net_salary_calc", validation_rule="non_negative", requirement="CONDITIONAL"),
                    ],
                )
            )

        # 4. House Property (ITR-1..ITR-6)
        if fc in ("ITR-1", "ITR-2", "ITR-3", "ITR-4", "ITR-5", "ITR-6"):
            schedules.append(
                ScheduleDefinition(
                    schedule_id="Schedule_HP",
                    title="House Property",
                    statutory_section="Sections 22 to 27",
                    fields=[
                        fld("Schedule_HP", "ScheduleHP.AnnualRentReceived", "Gross Annual Rent Received", "house_property.gross_rent_received", validation_rule="non_negative", requirement="CONDITIONAL", client_question_prompt="Confirm if you received any rental income during the financial year."),
                        fld("Schedule_HP", "ScheduleHP.MunicipalTaxPaid", "Municipal Taxes Paid", "house_property.municipal_tax_paid", validation_rule="non_negative", requirement="OPTIONAL"),
                        fld("Schedule_HP", "ScheduleHP.InterestBorrowedCapital24b", "Home Loan Interest u/s 24(b)", "house_property.home_loan_interest_24b", validation_rule="non_negative", requirement="CONDITIONAL", client_question_prompt="Provide home loan interest certificate amount u/s 24(b), if applicable."),
                        fld("Schedule_HP", "ScheduleHP.NetHousePropertyIncome", "Net Income / (Loss) from House Property", "house_property.net_hp_income", transformation_rule="net_hp_calc", validation_rule="optional", requirement="CONDITIONAL"),
                    ],
                )
            )

        # 5. Business / Profession Schedule (ITR-4 presumptive vs ITR-3/5/6 books & Corporate Schedules)
        if fc in ("ITR-3", "ITR-4", "ITR-5", "ITR-6"):
            schedules.append(
                ScheduleDefinition(
                    schedule_id="Schedule_BP",
                    title="Business / Profession (PGBP)",
                    statutory_section="Sections 28 to 44ADA",
                    fields=[
                        fld("Schedule_BP", "ScheduleBP.GrossTurnoverOrReceipts", "Gross Business Turnover / Revenue / Receipts", "business_profession.gross_turnover", validation_rule="sec_44ad_or_44ada_cap", requirement="CONDITIONAL", official_field_number="PartA_PL.1" if fc in ("ITR-3", "ITR-6") else "E1", client_question_prompt="Confirm total annual business turnover or professional receipts."),
                        fld("Schedule_BP", "ScheduleBP.TotalBusinessExpenses", "Total Recorded Business Expenses", "business_profession.total_expenses", validation_rule="non_negative", requirement="CONDITIONAL", official_field_number="PartA_PL.TotExp"),
                        fld("Schedule_BP", "ScheduleBP.DigitalUPIReceipts", "Digital / UPI / Bank Turnover", "business_profession.digital_receipts", validation_rule="non_negative", requirement="CONDITIONAL", official_field_number="E2(i)"),
                        fld("Schedule_BP", "ScheduleBP.CashReceipts", "Cash Turnover / Counter Sales", "business_profession.cash_receipts", validation_rule="non_negative", requirement="CONDITIONAL", official_field_number="E2(ii)", client_question_prompt="Confirm total cash sales outside banking/UPI channels."),
                        fld("Schedule_BP", "ScheduleBP.PresumptiveOrNetProfit", "Book Profit / Declared Presumptive Profit", "business_profession.net_pgbp_profit", transformation_rule="pgbp_profit_calc", validation_rule="non_negative", requirement="CONDITIONAL", official_field_number="BP.A1"),
                    ],
                )
            )

        if fc in ("ITR-3", "ITR-5", "ITR-6"):
            bs_sched_id = "PartA_BS"
            schedules.append(
                ScheduleDefinition(
                    schedule_id=bs_sched_id,
                    title="Part A - Balance Sheet (Assets, Liabilities & Equity)",
                    statutory_section=f"Official {fc} Part A-BS Schedule",
                    fields=[
                        fld(bs_sched_id, "PARTA_BS.FixedAssetsNet", "Fixed Assets (Net Block)", "balance_sheet.fixed_assets", official_field_number="II.1", json_schema_path=f"ITR.{fc.replace('-', '')}.PARTA_BS.ApplicationOfFunds.FixedAssets.TotalFixedAssets"),
                        fld(bs_sched_id, "PARTA_BS.SundryDebtors", "Trade Receivables / Sundry Debtors", "balance_sheet.receivables", official_field_number="II.3(b)(ii)", json_schema_path=f"ITR.{fc.replace('-', '')}.PARTA_BS.ApplicationOfFunds.CurrentAssets.CurrentAssetsLoanAdv.CurrentAssets.SundryDebtors"),
                        fld(bs_sched_id, "PARTA_BS.CashAndBankBalance", "Bank & Cash Balances", "balance_sheet.bank_balance", official_field_number="II.3(b)(iii)", json_schema_path=f"ITR.{fc.replace('-', '')}.PARTA_BS.ApplicationOfFunds.CurrentAssets.CurrentAssetsLoanAdv.CurrentAssets.CashAndBankBalances"),
                        fld(bs_sched_id, "PARTA_BS.TotalAssets", "Total Application of Funds (Assets)", "balance_sheet.total_assets", official_field_number="II.Total", json_schema_path=f"ITR.{fc.replace('-', '')}.PARTA_BS.ApplicationOfFunds.TotApplicationOfFunds"),
                        fld(bs_sched_id, "PARTA_BS.ShareOrOwnCapital", "Share Capital / Proprietor Capital", "balance_sheet.share_capital", official_field_number="I.1(a)", json_schema_path=f"ITR.{fc.replace('-', '')}.PARTA_BS.FundApply.SourcesOfFunds.ProprietorsFund.PropCapital"),
                        fld(bs_sched_id, "PARTA_BS.Borrowings", "Total Borrowings / Loan Funds", "balance_sheet.borrowings", official_field_number="I.2", json_schema_path=f"ITR.{fc.replace('-', '')}.PARTA_BS.FundApply.SourcesOfFunds.LoanFunds.TotalLoanFunds"),
                        fld(bs_sched_id, "PARTA_BS.SundryCreditors", "Trade Payables / Current Liabilities", "balance_sheet.payables", official_field_number="II.3(c)(i)", json_schema_path=f"ITR.{fc.replace('-', '')}.PARTA_BS.ApplicationOfFunds.CurrentAssets.CurrLiabilitiesProv.CurrLiabilities.SundryCreditors"),
                        fld(bs_sched_id, "PARTA_BS.TotalSourcesOfFunds", "Total Liabilities & Equity", "balance_sheet.total_liabilities_and_equity", official_field_number="I.Total", json_schema_path=f"ITR.{fc.replace('-', '')}.PARTA_BS.FundApply.SourcesOfFunds.TotalSourcesOfFunds"),
                    ],
                )
            )

        if fc == "ITR-6":
            schedules.append(
                ScheduleDefinition(
                    schedule_id="ITR6_StatutoryPending",
                    title="ITR-6 Statutory Corporate Schedules (Pending CA / Unsupported)",
                    statutory_section="Sections 32, 43B, 115BAA & 115JB (MAT)",
                    fields=[
                        fld("ITR6_StatutoryPending", "ScheduleDEP.TaxDepreciation32", "Income-tax Act Depreciation u/s 32 (Unsupported Preview)", "corporate.tax_depreciation_32", requirement="UNSUPPORTED", is_unsupported=True, condition_note="Book depreciation cannot substitute statutory Sec 32 block depreciation; CA input required."),
                        fld("ITR6_StatutoryPending", "ScheduleMAT.BookProfit115JB", "Minimum Alternate Tax u/s 115JB / 115BAA Election (Unsupported Preview)", "corporate.mat_115jb_or_115baa", requirement="UNSUPPORTED", is_unsupported=True, condition_note="Corporate tax computation and ITR-6 official export require certified corporate tax module / CA manual filing."),
                    ],
                )
            )

        # 6. Capital Gains (ITR-2, ITR-3, ITR-5, ITR-6)
        if fc in ("ITR-2", "ITR-3", "ITR-5", "ITR-6"):
            schedules.append(
                ScheduleDefinition(
                    schedule_id="Schedule_CG",
                    title="Capital Gains",
                    statutory_section="Sections 45, 111A & 112A",
                    fields=[
                        fld("Schedule_CG", "ScheduleCG.STCG111A", "Short-Term Capital Gains (u/s 111A Equity)", "capital_gains.stcg_111a", validation_rule="optional", requirement="CONDITIONAL", client_question_prompt="Provide broker Capital Gains P&L statement for short-term equity sales."),
                        fld("Schedule_CG", "ScheduleCG.LTCG112A", "Long-Term Capital Gains (u/s 112A Listed Equity)", "capital_gains.ltcg_112a", validation_rule="optional", requirement="CONDITIONAL"),
                        fld("Schedule_CG", "ScheduleCG.LTCG112", "Long-Term Capital Gains (Property / Other u/s 112)", "capital_gains.ltcg_112", validation_rule="optional", requirement="CONDITIONAL"),
                        fld("Schedule_CG", "ScheduleCG.TotalCapitalGains", "Total Capital Gains", "capital_gains.total_capital_gains", transformation_rule="sum_cg", validation_rule="optional", requirement="CONDITIONAL"),
                    ],
                )
            )

        # 7. Other Sources
        schedules.append(
            ScheduleDefinition(
                schedule_id="Schedule_OS",
                title="Other Sources",
                statutory_section="Sections 56 to 59",
                fields=[
                    fld("Schedule_OS", "ScheduleOS.SavingsInterest", "Savings Bank Interest", "other_sources.savings_interest", validation_rule="non_negative", requirement="CONDITIONAL", client_question_prompt="Confirm savings interest across all active bank accounts."),
                    fld("Schedule_OS", "ScheduleOS.FDAndOtherInterest", "Fixed Deposit / Other Interest", "other_sources.fd_interest", validation_rule="non_negative", requirement="OPTIONAL"),
                    fld("Schedule_OS", "ScheduleOS.DividendIncome", "Dividend Income", "other_sources.dividend_income", validation_rule="non_negative", requirement="CONDITIONAL"),
                    fld("Schedule_OS", "ScheduleOS.TotalOtherSources", "Total Income from Other Sources", "other_sources.total_other_sources", transformation_rule="sum_os", validation_rule="non_negative", requirement="CONDITIONAL"),
                ],
            )
        )

        # 8. Deductions (Chapter VI-A)
        schedules.append(
            ScheduleDefinition(
                schedule_id="Schedule_VIA",
                title="Deductions (Chapter VI-A)",
                statutory_section="Sections 80C to 80U",
                fields=[
                    fld("Schedule_VIA", "ScheduleVIA.Sec80C", "Section 80C (PPF, ELSS, LIC, EPF)", "deductions.sec_80c", validation_rule="cap_80c", requirement="OPTIONAL"),
                    fld("Schedule_VIA", "ScheduleVIA.Sec80CCD1B", "Section 80CCD(1B) NPS", "deductions.sec_80ccd_1b_nps", validation_rule="cap_80ccd1b", requirement="OPTIONAL"),
                    fld("Schedule_VIA", "ScheduleVIA.Sec80D", "Section 80D Health Insurance", "deductions.sec_80d_health", validation_rule="non_negative", requirement="OPTIONAL"),
                    fld("Schedule_VIA", "ScheduleVIA.Sec80TTA", "Section 80TTA/80TTB Interest Deduction", "deductions.sec_80tta_ttb", validation_rule="non_negative", requirement="OPTIONAL"),
                ],
            )
        )

        # 9. Tax Paid
        schedules.append(
            ScheduleDefinition(
                schedule_id="Schedule_TaxesPaid",
                title="Tax Paid (TDS / TCS / Advance Tax)",
                statutory_section="Rule 37BA & Form 26AS",
                fields=[
                    fld("Schedule_TaxesPaid", "TaxesPaid.TDSSalary", "TDS on Salary (Sec 192 / Form 16)", "taxes_paid.tds_salary_192", validation_rule="non_negative", requirement="CONDITIONAL"),
                    fld("Schedule_TaxesPaid", "TaxesPaid.TDSNonSalary", "TDS Non-Salary (194A / 194J / Other)", "taxes_paid.tds_non_salary", validation_rule="non_negative", requirement="CONDITIONAL"),
                    fld("Schedule_TaxesPaid", "TaxesPaid.TCSCredits", "TCS Collected (Form 26AS)", "taxes_paid.tcs_credits", validation_rule="non_negative", requirement="OPTIONAL"),
                    fld("Schedule_TaxesPaid", "TaxesPaid.AdvanceTax", "Advance Tax Paid", "taxes_paid.advance_tax", validation_rule="non_negative", requirement="OPTIONAL"),
                    fld("Schedule_TaxesPaid", "TaxesPaid.SelfAssessmentTax", "Self-Assessment Tax Paid", "taxes_paid.self_assessment_tax", validation_rule="non_negative", requirement="OPTIONAL"),
                    fld("Schedule_TaxesPaid", "TaxesPaid.TotalTaxesPaid", "Total Prepaid Taxes", "taxes_paid.total_taxes_paid", transformation_rule="sum_taxes_paid", validation_rule="non_negative", requirement="MANDATORY"),
                ],
            )
        )

        # 10. Foreign Assets / Special Disclosures (ITR-2 / ITR-3)
        if fc in ("ITR-2", "ITR-3"):
            schedules.append(
                ScheduleDefinition(
                    schedule_id="Schedule_FA_Disclosures",
                    title="Directorship, Unlisted Equity & Foreign Assets",
                    statutory_section="Schedule FA & Part A-GEN Disclosures",
                    fields=[
                        fld("Schedule_FA_Disclosures", "Disclosures.IsDirector", "Directorship in Any Company", "disclosures.is_director", value_type="boolean", requirement="MANDATORY", validation_rule="optional", client_question_prompt="Were you a Director in any Indian or foreign company during the year?"),
                        fld("Schedule_FA_Disclosures", "Disclosures.UnlistedShares", "Held Unlisted Equity Shares", "disclosures.holds_unlisted_equity", value_type="boolean", requirement="MANDATORY", validation_rule="optional", client_question_prompt="Did you hold any unlisted equity shares during the year?"),
                        fld("Schedule_FA_Disclosures", "Disclosures.ForeignAssets", "Foreign Assets / Foreign Income", "disclosures.has_foreign_assets", value_type="boolean", requirement="MANDATORY", validation_rule="optional", client_question_prompt="Did you hold any foreign bank account, ESOPs/RSUs abroad, or foreign income?"),
                    ],
                )
            )

        # 11. Total Income (Part B TI)
        schedules.append(
            ScheduleDefinition(
                schedule_id="PartB_TI",
                title="Total Income (Part B - TI)",
                statutory_section="Section 14 & Chapter VI",
                fields=[
                    fld("PartB_TI", "PartBTI.GrossTotalIncome", "Gross Total Income (5 Heads)", "tax_computation.gross_total_income", validation_rule="non_negative", requirement="MANDATORY"),
                    fld("PartB_TI", "PartBTI.TotalDeductionsApplied", "Total Deductions Allowed (Chosen Regime)", "tax_computation.chosen_total_deductions", validation_rule="non_negative", requirement="MANDATORY"),
                    fld("PartB_TI", "PartBTI.TotalIncome", "Net Taxable Total Income (Sec 288A)", "tax_computation.chosen_taxable_income", validation_rule="non_negative", requirement="MANDATORY"),
                ],
            )
        )

        # 12. Tax Computation (Part B TTI)
        schedules.append(
            ScheduleDefinition(
                schedule_id="PartB_TTI",
                title="Tax Computation (Part B - TTI)",
                statutory_section="Finance Act Slab Rates & Sec 87A / 288B",
                fields=[
                    fld("PartB_TTI", "PartBTTI.BasicTax", "Tax Payable on Total Income", "tax_computation.chosen_basic_tax", validation_rule="non_negative", requirement="MANDATORY"),
                    fld("PartB_TTI", "PartBTTI.Rebate87A", "Rebate u/s 87A", "tax_computation.chosen_rebate_87a", validation_rule="non_negative", requirement="CONDITIONAL"),
                    fld("PartB_TTI", "PartBTTI.Cess4Pct", "Health & Education Cess (4%)", "tax_computation.chosen_cess", validation_rule="non_negative", requirement="MANDATORY"),
                    fld("PartB_TTI", "PartBTTI.TotalTaxLiability", "Gross Tax Liability", "tax_computation.chosen_tax_liability", validation_rule="non_negative", requirement="MANDATORY"),
                    fld("PartB_TTI", "PartBTTI.NetTaxPayable", "Net Tax Payable (Sec 288B)", "tax_computation.net_tax_payable", validation_rule="non_negative", requirement="MANDATORY"),
                    fld("PartB_TTI", "PartBTTI.RefundDue", "Direct Tax Refund Due", "tax_computation.refund_due", validation_rule="non_negative", requirement="MANDATORY"),
                ],
            )
        )

        # 13. Bank Account
        schedules.append(
            ScheduleDefinition(
                schedule_id="Schedule_Bank",
                title="Bank Account (Refund Mandate)",
                statutory_section="Section 139A & Rule 12",
                fields=[
                    fld("Schedule_Bank", "BankAccountDtls.BankName", "Primary Bank Name", "bank_details.bank_name", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY", client_question_prompt="Enter the bank name of your pre-validated refund account."),
                    fld("Schedule_Bank", "BankAccountDtls.IFSCCode", "IFSC Code (11 chars)", "bank_details.ifsc_code", value_type="text", validation_rule="ifsc_regex", requirement="MANDATORY", client_question_prompt="Confirm your 11-character bank IFSC code (e.g., HDFC0000060)."),
                    fld("Schedule_Bank", "BankAccountDtls.BankAccountNo", "Refund Bank Account Number", "bank_details.account_number", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY", client_question_prompt="Confirm your bank account number for Income Tax Refund credit."),
                    fld("Schedule_Bank", "BankAccountDtls.AccountType", "Account Type (SB/CA)", "bank_details.account_type", value_type="enum", validation_rule="required_non_empty", requirement="MANDATORY"),
                ],
            )
        )

        # 14. Verification
        schedules.append(
            ScheduleDefinition(
                schedule_id="Verification",
                title="Verification & Statutory Declaration",
                statutory_section="Section 140",
                fields=[
                    fld("Verification", "Verification.Capacity", "Verification Capacity (Self / Karta / Partner / Director)", "verification.capacity", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY"),
                    fld("Verification", "Verification.Place", "Verification Place", "verification.place", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY"),
                    fld("Verification", "Verification.CAReviewStatus", "CA Review & Partner Sign-Off Status", "verification.ca_review_status", value_type="text", validation_rule="required_non_empty", requirement="MANDATORY"),
                ],
            )
        )

        return schedules

    @classmethod
    def validate_field_value(
        cls,
        mapping: ScheduleFieldMapping,
        effective_value: Any,
        assessment_year: str,
        allow_synthetic_demo: bool = False,
    ) -> Optional[str]:
        """Validates a mapped field against its statutory rule; returns human-readable error or None."""
        rule = mapping.validation_rule
        law = get_statutory_version(assessment_year)

        if mapping.requirement == "UNSUPPORTED" or mapping.is_unsupported:
            return None

        if mapping.requirement == "MANDATORY":
            if effective_value is None or (isinstance(effective_value, str) and not effective_value.strip()):
                return f"{mapping.label} is mandatory for {mapping.itr_form} ({mapping.assessment_year})."

        if effective_value is None or (isinstance(effective_value, str) and not effective_value.strip()):
            return None

        if rule == "pan_regex":
            val_upper = str(effective_value).strip().upper()
            if allow_synthetic_demo and val_upper.startswith("DEMO-"):
                return None
            if not re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]$", val_upper):
                return "PAN must be valid 10-character alphanumeric format (e.g., ABCPA1092F)."
        elif rule == "ifsc_regex":
            if not re.match(r"^[A-Z]{4}0[A-Z0-9]{6}$", str(effective_value).strip().upper()):
                return "IFSC must match standard 11-character format (e.g., HDFC0000060)."
        elif rule == "required_email":
            if "@" not in str(effective_value):
                return "Valid email address is required."
        elif rule == "non_negative":
            try:
                if float(effective_value) < 0:
                    return f"{mapping.label} cannot be negative."
            except (ValueError, TypeError):
                return f"{mapping.label} must be numeric."
        elif rule == "cap_80c":
            try:
                if float(effective_value) > law.max_80c_limit:
                    return f"Section 80C deduction claim exceeds statutory ceiling of ₹{law.max_80c_limit:,.0f}."
            except (ValueError, TypeError):
                return None
        elif rule == "cap_80ccd1b":
            try:
                if float(effective_value) > law.max_80ccd_1b_limit:
                    return f"Section 80CCD(1B) NPS claim exceeds ceiling of ₹{law.max_80ccd_1b_limit:,.0f}."
            except (ValueError, TypeError):
                return None
        elif rule == "sec_44ad_or_44ada_cap":
            try:
                if float(effective_value) > law.sec_44ad_turnover_limit and mapping.itr_form == "ITR-4":
                    return f"Turnover exceeds ₹{law.sec_44ad_turnover_limit:,.0f} ceiling for ITR-4 / Sec 44AD."
            except (ValueError, TypeError):
                return None

        return None


class OfficialFieldInventoryItem(BaseModel):
    field_order: int
    section_order: int
    section_id: str
    field_id: str
    official_label: str
    json_schema_path: str
    data_type: str
    required: bool
    is_container: bool = False
    is_array_item: bool = False
    allowed_enum: Optional[List[Any]] = None
    pattern: Optional[str] = None
    minimum: Optional[Any] = None
    maximum: Optional[Any] = None
    official_schema_version: str
    official_pdf_page_ref: str = "UNAVAILABLE_GAZETTE_PDF_HTTP_403_BLOCKED"
    validation_rule_refs: List[str] = []
    applicability_rule: str = "ALWAYS_CHECK"


def _resolve_schema_node(root_doc: Dict[str, Any], node: Any) -> Dict[str, Any]:
    seen = set()
    cur = node
    while isinstance(cur, dict) and "$ref" in cur:
        ref = cur["$ref"]
        if ref in seen or not isinstance(ref, str) or not ref.startswith("#/"):
            break
        seen.add(ref)
        target: Any = root_doc
        for part in ref[2:].split("/"):
            p_dec = part.replace("~1", "/").replace("~0", "~")
            if isinstance(target, dict) and p_dec in target:
                target = target[p_dec]
            else:
                target = {}
                break
        if isinstance(target, dict):
            merged = dict(target)
            for k, v in cur.items():
                if k != "$ref":
                    merged[k] = v
            cur = merged
        else:
            break
    if isinstance(cur, dict) and isinstance(cur.get("allOf"), list):
        merged_all: Dict[str, Any] = {k: v for k, v in cur.items() if k != "allOf"}
        for sub in cur["allOf"]:
            rs = _resolve_schema_node(root_doc, sub)
            if isinstance(rs, dict):
                for sk, sv in rs.items():
                    if sk not in merged_all or merged_all[sk] is None:
                        merged_all[sk] = sv
        cur = merged_all
    return cur if isinstance(cur, dict) else {}


def build_complete_itr_field_inventory(
    itr_form: str = "ITR-1",
    assessment_year: str = "2026-27",
) -> Dict[str, Any]:
    """
    Constructs the complete official ITR field inventory strictly from the verified
    official CBDT Draft-04 JSON schema (ITR-1..ITR-4), resolving every $ref and repeating array
    and explicitly preserving schema order, requirements, constraints, and PDF layout status.
    """
    form_code = normalize_itr_form_code(itr_form)
    itr_key = form_code.replace("-", "")
    norm_ay = normalize_assessment_year(assessment_year)
    meta, schema_doc = OfficialSchemaRegistry.load_schema_document(form_code, norm_ay)
    if not meta.supported_for_validation or not schema_doc:
        raise ValueError(f"Official verified CBDT schema for {form_code} AY {norm_ay} is not available.")

    itr_root = _resolve_schema_node(schema_doc, (schema_doc.get("properties") or {}).get("ITR") or {})
    itr_node = _resolve_schema_node(schema_doc, (itr_root.get("properties") or {}).get(itr_key) or {})
    top_req = set(itr_node.get("required") or [])
    top_props = itr_node.get("properties") or {}

    items: List[OfficialFieldInventoryItem] = []
    sections_meta: List[Dict[str, Any]] = []
    field_seq = 0

    def _walk(node: Dict[str, Any], sec_id: str, sec_ord: int, path: str, cond_rule: str, is_arr: bool) -> None:
        nonlocal field_seq
        node = _resolve_schema_node(schema_doc, node)
        props = node.get("properties")
        arr_items = node.get("items")
        if props:
            req_set = set(node.get("required") or [])
            for prop_key, raw_prop in props.items():
                vr = _resolve_schema_node(schema_doc, raw_prop)
                f_path = f"{path}.{prop_key}"
                has_children = bool(vr.get("properties") or vr.get("items"))
                vt = vr.get("type")
                if not vt:
                    vt = "object" if vr.get("properties") else ("array" if vr.get("items") else ("enum" if vr.get("enum") else "string"))
                elif isinstance(vt, list):
                    vt = "/".join(str(x) for x in vt)

                desc = str(vr.get("description") or "").strip()
                label = f"{prop_key} — {desc[:120]}" if desc else prop_key
                field_seq += 1
                items.append(
                    OfficialFieldInventoryItem(
                        field_order=field_seq,
                        section_order=sec_ord,
                        section_id=sec_id,
                        field_id=prop_key,
                        official_label=label,
                        json_schema_path=f_path,
                        data_type=str(vt),
                        required=(prop_key in req_set),
                        is_container=has_children,
                        is_array_item=is_arr,
                        allowed_enum=vr.get("enum"),
                        pattern=vr.get("pattern"),
                        minimum=vr.get("minimum"),
                        maximum=vr.get("maximum"),
                        official_schema_version=meta.official_schema_version,
                        validation_rule_refs=[f"Schema:{meta.official_schema_version}", "CBDT_Validation_Rules_V1.0"]
                        if (prop_key in req_set or vr.get("enum") or vr.get("pattern"))
                        else [f"Schema:{meta.official_schema_version}"],
                        applicability_rule=cond_rule if (prop_key not in req_set) else "MANDATORY_IN_SECTION",
                    )
                )
                if has_children:
                    _walk(vr, sec_id, sec_ord, f_path, cond_rule, is_arr)
        elif arr_items:
            ir = _resolve_schema_node(schema_doc, arr_items)
            _walk(ir, sec_id, sec_ord, f"{path}[]", f"{cond_rule} (repeating array item)", True)

    for sec_idx, (sec_key, sec_raw) in enumerate(top_props.items(), start=1):
        sec_node = _resolve_schema_node(schema_doc, sec_raw)
        is_req_sec = sec_key in top_req
        cond = "MANDATORY_SECTION" if is_req_sec else f"CONDITIONAL_OR_OPTIONAL ({sec_key})"
        start_cnt = len(items)
        field_seq += 1
        items.append(
            OfficialFieldInventoryItem(
                field_order=field_seq,
                section_order=sec_idx,
                section_id=sec_key,
                field_id=sec_key,
                official_label=f"{sec_key} (Official Top-Level Section)",
                json_schema_path=f"$.ITR.{itr_key}.{sec_key}",
                data_type=str(sec_node.get("type") or "object"),
                required=is_req_sec,
                is_container=True,
                is_array_item=False,
                official_schema_version=meta.official_schema_version,
                validation_rule_refs=[f"Schema:{meta.official_schema_version}"],
                applicability_rule=cond,
            )
        )
        _walk(sec_node, sec_key, sec_idx, f"$.ITR.{itr_key}.{sec_key}", cond, False)
        sections_meta.append(
            {
                "section_order": sec_idx,
                "section_id": sec_key,
                "required_section": is_req_sec,
                "total_nodes": len(items) - start_cnt,
            }
        )

    return {
        "itr_form": form_code,
        "assessment_year": norm_ay,
        "official_schema_version": meta.official_schema_version,
        "official_schema_sha256": meta.actual_sha256,
        "validation_rules_sha256": meta.validation_rules_sha256,
        "schema_change_doc_sha256": meta.schema_change_doc_sha256,
        "notified_form_pdf_status": meta.notified_form_pdf_status,
        "notified_form_pdf_blocker": meta.notified_form_pdf_blocker,
        "total_sections": len(sections_meta),
        "total_inventory_entries": len(items),
        "leaf_fields_count": sum(1 for it in items if not it.is_container),
        "sections": sections_meta,
        "fields": [it.model_dump() for it in items],
    }


def build_complete_itr1_field_inventory(assessment_year: str = "2026-27") -> Dict[str, Any]:
    return build_complete_itr_field_inventory("ITR-1", assessment_year)
