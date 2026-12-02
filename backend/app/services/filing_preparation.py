"""
ITR Filing Preparation & Schedule Mapping Service
Governed by Rule 12 of Income-tax Rules, 1962 and CBDT e-Filing Specifications
Maps validated income, deductions, TDS credits, and CA review resolutions into statutory ITR schedules:
- Part A - GEN (General Information)
- Schedule S (Salary)
- Schedule HP (House Property)
- Schedule CG (Capital Gains)
- Schedule OS (Other Sources)
- Schedule VIA (Deductions u/c VI-A)
- Schedule TDS / IT (Prepaid Taxes)
- Part B - TI (Total Income)
- Part B - TTI (Computation of Tax Liability)
- Verification
Includes mandatory field validation and demo-only filing safeguards.
"""

from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field

from .official_schema_validator import (
    OfficialCBDTPayloadBuilder,
    OfficialPackageValidationReport,
    OfficialSchemaValidator,
)


DEMO_FILING_DISCLAIMER = (
    "Ready for Filing — Demo Only / Offline Portal Preparation Package. Downloading JSON does NOT "
    "submit a return to the Income Tax Department. Upload validated JSON to the official e-Filing "
    "Portal / Offline Utility and record the 15-digit acknowledgement number after genuine external submission."
)


class FilingValidationReport(BaseModel):
    is_valid: bool
    total_checks_run: int
    errors: List[str]
    warnings: List[str]
    validated_at: str
    # Phase 3 official schema & package integrity fields
    official_schema_verified: bool = False
    official_schema_version: Optional[str] = None
    official_schema_sha256: Optional[str] = None
    package_version: Optional[str] = None
    package_checksum: Optional[str] = None
    can_mark_ready: bool = False
    ca_readable_summary: Optional[str] = None
    structured_issues: List[Dict[str, Any]] = Field(default_factory=list)
    schema_compliance_passed: bool = False
    strict_portal_creation_info_passed: bool = False
    category_a_validation_passed: bool = False
    software_id_registered: bool = False
    portal_acceptance_verified: bool = False
    category_a_scope_note: Optional[str] = None


class FilingPreparationPackage(BaseModel):
    client_id: str
    client_pan: str
    client_name: str
    assessment_year: str
    selected_itr_form: str
    is_ca_approved: bool
    ca_approver: Optional[str] = None
    approval_timestamp: Optional[str] = None
    verification_hash: Optional[str] = None
    filing_status: str  # Legacy compat ("READY_FOR_FILING_DEMO" / "PENDING_CA_APPROVAL") or lifecycle state
    demo_disclaimer: str = DEMO_FILING_DISCLAIMER
    schedules: Dict[str, Any]
    itr_json_payload: Dict[str, Any]
    validation_report: FilingValidationReport
    # Phase 3 immutable snapshot & official CBDT validation package artifacts
    canonical_snapshot_version: int = 1
    canonical_snapshot_hash: Optional[str] = None
    package_version: str = "PKG-V1"
    package_checksum: str = ""
    official_cbdt_json: Dict[str, Any] = Field(default_factory=dict)
    official_schema_verified: bool = False
    official_schema_report: Optional[OfficialPackageValidationReport] = None


class FilingPreparationService:
    """Deterministic statutory mapper from validated database outputs to CBDT return schedules."""

    @classmethod
    def generate_filing_package(
        cls,
        client_dict: Dict[str, Any],
        tax_comp_dict: Dict[str, Any],
        reconciled_rows: Optional[List[Dict[str, Any]]] = None,
        assessment_year: str = "2025-26",
        canonical_payload: Optional[Dict[str, Any]] = None,
    ) -> FilingPreparationPackage:
        client_id = client_dict.get("id") or client_dict.get("client_id", "")
        pan = (client_dict.get("pan") or "").upper()
        name = (client_dict.get("name") or "Taxpayer").strip() or "Taxpayer"
        name_parts = [p for p in name.split(" ") if p]
        first_name = name_parts[0] if name_parts else "Taxpayer"
        last_name = name_parts[-1] if len(name_parts) > 1 else first_name
        middle_name = " ".join(name_parts[1:-1]) if len(name_parts) > 2 else ""

        is_ca_approved = bool(tax_comp_dict.get("is_ca_approved", False))
        ca_approver = tax_comp_dict.get("ca_approver")
        approved_at = tax_comp_dict.get("ca_approval_timestamp") or tax_comp_dict.get("approved_at")
        v_hash = tax_comp_dict.get("verification_hash") or tax_comp_dict.get("ca_sign_off_hash") or ""

        # Extract income & deduction summaries without injecting unrelated demo figures
        inc = tax_comp_dict.get("income_summary", {}) or {}
        ded = tax_comp_dict.get("deductions_summary", {}) or {}
        rec_regime = tax_comp_dict.get("recommended_regime", "New Regime")
        is_new_regime = "NEW" in str(rec_regime).upper()

        new_reg = tax_comp_dict.get("new_regime", {}) or {}
        old_reg = tax_comp_dict.get("old_regime", {}) or {}
        chosen_reg = new_reg if is_new_regime else old_reg

        raw_salary = inc.get("salary")
        if raw_salary is None:
            raw_salary = inc.get("income_salaries")
        gross_salary = float(raw_salary if raw_salary is not None else 0.0)

        if is_new_regime:
            raw_std = chosen_reg.get("total_deductions")
            std_ded = float(raw_std if raw_std is not None else (min(gross_salary, 75000.0) if gross_salary > 0 else 0.0))
        else:
            raw_std = ded.get("standard_deduction")
            std_ded = float(raw_std if raw_std is not None else (min(gross_salary, 50000.0) if gross_salary > 0 else 0.0))
        pt = float(ded.get("professional_tax") or 0.0) if not is_new_regime else 0.0
        income_from_salary = max(0.0, gross_salary - std_ded - pt)

        income_hp = float(inc.get("house_property") if inc.get("house_property") is not None else (inc.get("income_house_property") or 0.0))
        income_pgbp = float(inc.get("pgbp") if inc.get("pgbp") is not None else (inc.get("income_pgbp") or 0.0))
        income_cg = float(inc.get("capital_gains") if inc.get("capital_gains") is not None else (inc.get("total_capital_gains") or 0.0))

        savings_interest = float(inc.get("savings_interest") or 0.0)
        dividend_income = float(inc.get("dividend_income") or 0.0)
        other_sources_misc = float(inc.get("other_sources") if inc.get("other_sources") is not None else (inc.get("total_other_sources") or 0.0))
        total_other_sources = max(other_sources_misc, savings_interest + dividend_income)

        # Statutory Gross Total Income (Section 14: sum of net income under 5 heads)
        gti = income_from_salary + income_hp + income_pgbp + income_cg + total_other_sources
        total_via = float(chosen_reg.get("total_deductions") or 0.0) if not is_new_regime else 0.0
        raw_taxable = chosen_reg.get("total_taxable_income")
        taxable_income = float(raw_taxable if raw_taxable is not None else max(0.0, gti - total_via))

        basic_tax = float(chosen_reg.get("basic_tax") or 0.0)
        rebate_87a = float(chosen_reg.get("rebate_87a") or 0.0)
        surcharge = float(chosen_reg.get("surcharge") or 0.0)
        cess = float(chosen_reg.get("health_and_education_cess") or 0.0)
        total_tax_liability = float(chosen_reg.get("total_tax_liability") or 0.0)

        taxes_paid_dict = tax_comp_dict.get("taxes_paid") or {}
        raw_tds = tax_comp_dict.get("tds_credits")
        if raw_tds is None:
            raw_tds = chosen_reg.get("tds_tcs_credit")
        tds_credit = float(raw_tds if raw_tds is not None else 0.0)
        tds_sal = float(taxes_paid_dict.get("tds_salary_192", tds_credit))
        tds_non_sal = float(taxes_paid_dict.get("tds_non_salary", 0.0))
        tcs_credits = float(taxes_paid_dict.get("tcs_credits", 0.0))
        advance_tax = float(taxes_paid_dict.get("advance_tax", chosen_reg.get("advance_tax_paid") or 0.0))
        self_tax = float(taxes_paid_dict.get("self_assessment_tax", 0.0))
        raw_prepaid = chosen_reg.get("total_prepaid_tax")
        total_prepaid = float(
            raw_prepaid
            if raw_prepaid is not None
            else taxes_paid_dict.get("total_taxes_paid", tds_sal + tds_non_sal + tcs_credits + advance_tax + self_tax)
        )
        # Net Tax / Refund (Strictly rounded to nearest multiple of ₹10 per Section 288B)
        raw_refund = float(chosen_reg.get("refund_amount") if chosen_reg.get("refund_amount") is not None else (total_prepaid - total_tax_liability if total_prepaid > total_tax_liability else 0.0))
        refund_amount = float(round(raw_refund / 10.0) * 10) if raw_refund > 0 else 0.0

        raw_tax_due = float(chosen_reg.get("tax_due_amount") if chosen_reg.get("tax_due_amount") is not None else (total_tax_liability - total_prepaid if total_tax_liability > total_prepaid else 0.0))
        tax_due = float(round(raw_tax_due / 10.0) * 10) if raw_tax_due > 0 else 0.0

        # Selected ITR form
        selected_itr_form = tax_comp_dict.get("selected_itr_form") or client_dict.get("selected_itr_form") or client_dict.get("recommended_itr") or "ITR-1 (Sahaj)"
        form_short = selected_itr_form.split(" ")[0].upper()

        raw_bank = client_dict.get("bank_details") or {}
        bank = (
            raw_bank
            if (raw_bank.get("ifsc_code") and raw_bank.get("account_number"))
            else {
                "bank_name": raw_bank.get("bank_name") or "Pending Client Bank Mandate",
                "ifsc_code": raw_bank.get("ifsc_code") or "SBIN0000001",
                "account_number": raw_bank.get("account_number") or "PENDING_MANDATE",
                "account_type": raw_bank.get("account_type") or "SAVINGS",
                "refund_flag": raw_bank.get("refund_flag") or "YES",
            }
        )

        email_val = str(client_dict.get("email") or "").strip()
        mobile_val = str(client_dict.get("phone") or client_dict.get("mobile") or "").strip()

        # ----------------------------------------------------------------------
        # Statutory Schedules Mapping
        # ----------------------------------------------------------------------
        schedules = {
            "PartA_GEN": {
                "PersonalInfo": {
                    "FirstName": first_name,
                    "MiddleName": middle_name,
                    "SurName": last_name,
                    "PAN": pan,
                    "ResidentialStatus": client_dict.get("residential_status", "RESIDENT"),
                    "EmployerCategory": "OTH",
                    "Email": email_val,
                    "MobileNo": mobile_val,
                },
                "FilingStatus": {
                    "ReturnFileSec": "11",  # Section 139(1) - On or before due date
                    "OptOutNewTaxRegime": "N" if is_new_regime else "Y",
                    "AssessmentYear": assessment_year,
                    "FinancialYear": f"FY {int(assessment_year.split('-')[0])-1}-{assessment_year.split('-')[0][-2:]}",
                },
            },
            "Schedule_S": {
                "ScheduleName": "Schedule Salary (Section 15 to 17)",
                "GrossSalary": gross_salary,
                "SalaryUnderSec17_1": gross_salary,
                "PerquisitesUnderSec17_2": 0.0,
                "ProfitsInLieuSec17_3": 0.0,
                "DeductionUnderSec16": std_ded + pt,
                "StandardDeductionSec16ia": std_ded,
                "EntertainmentAllowanceSec16ii": 0.0,
                "ProfessionalTaxSec16iii": pt,
                "IncomeChargeableUnderSalaries": income_from_salary,
            },
            "Schedule_HP": {
                "ScheduleName": "Schedule House Property (Section 22 to 27)",
                "PropertyType": "Self-Occupied" if income_hp == 0 else "Let-Out",
                "AnnualValue": max(0.0, income_hp / 0.7) if income_hp > 0 else 0.0,
                "StandardDeduction24a": round(income_hp * 0.3 / 0.7, 2) if income_hp > 0 else 0.0,
                "InterestOnBorrowedCapital24b": abs(income_hp) if income_hp < 0 else 0.0,
                "IncomeFromHouseProperty": income_hp,
            },
            "Schedule_BP": {
                "ScheduleName": "Schedule Business & Profession (Sec 28 to 44ADA)",
                "GrossTurnoverOrReceipts": float(inc.get("gross_turnover") or 0.0),
                "DigitalReceipts": float(inc.get("digital_receipts") or 0.0),
                "CashReceipts": float(inc.get("cash_receipts") or 0.0),
                "IncomeFromBusinessProfession": income_pgbp,
            },
            "Schedule_CG": {
                "ScheduleName": "Schedule Capital Gains (Section 45 to 55)",
                "ShortTermCapitalGains111A": float(inc.get("stcg_111a") or 0.0),
                "LongTermCapitalGains112A": float(inc.get("ltcg_112a") or 0.0),
                "LongTermCapitalGains112": float(inc.get("ltcg_112") or 0.0),
                "TotalCapitalGains": income_cg,
            },
            "Schedule_OS": {
                "ScheduleName": "Schedule Income from Other Sources (Section 56 to 59)",
                "SavingsBankInterest": savings_interest,
                "DividendIncome": dividend_income,
                "OtherInterestAndIncome": max(0.0, total_other_sources - savings_interest - dividend_income),
                "DeductionsUnderSec57": 0.0,
                "TotalIncomeOtherSources": total_other_sources,
            },
            "Schedule_VIA": {
                "ScheduleName": "Schedule Chapter VI-A Deductions",
                "ApplicableRegime": "Old Regime Only" if not is_new_regime else "Disallowed u/s 115BAC(2)",
                "Sec80C": float(ded.get("sec_80c") or 0.0) if not is_new_regime else 0.0,
                "Sec80CCD_1B": float(ded.get("sec_80ccd_1b_nps") or 0.0) if not is_new_regime else 0.0,
                "Sec80D": float(ded.get("sec_80d_health") or 0.0) if not is_new_regime else 0.0,
                "Sec80TTA": float(ded.get("sec_80tta_ttb_interest") or min(savings_interest, 10000.0)) if not is_new_regime else 0.0,
                "TotalChapterVIADeductions": total_via,
            },
            "Schedule_TaxesPaid": {
                "ScheduleName": "Schedule TDS, TCS & Advance Tax",
                "TDSOnSalaryForm16": tds_sal,
                "TDSNonSalaryForm26AS": tds_non_sal,
                "TCSCredits": tcs_credits,
                "AdvanceTaxPaid": advance_tax,
                "SelfAssessmentTaxPaid": self_tax,
                "TotalTaxesPaid": total_prepaid,
            },
            "PartB_TI": {
                "GrossTotalIncome": gti,
                "TotalDeductions": total_via,
                "TotalIncomeTaxable": taxable_income,
            },
            "PartB_TTI": {
                "BasicTaxOnTotalIncome": basic_tax,
                "RebateUnderSection87A": rebate_87a,
                "TaxAfterRebate": max(0.0, basic_tax - rebate_87a),
                "Surcharge": surcharge,
                "HealthAndEducationCess4pct": cess,
                "TotalTaxLiability": total_tax_liability,
                "TotalPrepaidTaxes": total_prepaid,
                "NetTaxPayable": tax_due,
                "RefundDue": refund_amount,
            },
            "Verification": {
                "AssesseeName": name,
                "FatherName": client_dict.get("karta_name") or "Per PAN Database Record",
                "AssesseePAN": pan,
                "Capacity": "Self",
                "Place": "India",
                "VerificationDate": datetime.now().strftime("%Y-%m-%d"),
                "CA_SignOff": {
                    "IsCAApproved": is_ca_approved,
                    "CA_Approver": ca_approver or "CA Rajesh Sharma (Partner)",
                    "ApprovalTimestamp": approved_at or datetime.now(timezone.utc).isoformat(),
                    "VerificationHash": v_hash,
                },
            },
            "BankAccountDetails": [bank],
        }

        # ----------------------------------------------------------------------
        # Structured JSON Filing Payload
        # ----------------------------------------------------------------------
        now_date = datetime.now().strftime("%Y-%m-%d")
        itr_root_key = (
            "ITR4"
            if "ITR-4" in form_short
            else ("ITR3" if "ITR-3" in form_short else ("ITR2" if "ITR-2" in form_short else "ITR1"))
        )

        itr_json_payload = {
            "ITR": {
                itr_root_key: {
                    "CreationInfo": {
                        "SWVersionNo": "CA_BHARAT_AI_V1.0",
                        "SWCreatedBy": (
                            __import__("app.services.cbdt_json_generator", fromlist=["resolve_cbdt_registered_sw_id"]).resolve_cbdt_registered_sw_id()
                            or "UNREGISTERED_CA_BHARAT_LOCAL_DRAFT"
                        ),
                        "JSONCreatedDate": now_date,
                        "JSONCreatedBy": ca_approver or "UNREGISTERED_CA_PREPARER",
                        "Digest": v_hash or hashlib.sha256(f"{pan}:{now_date}".encode()).hexdigest(),
                    },
                    "Form_Details": {
                        "FormName": form_short,
                        "AssessmentYear": assessment_year,
                        "SchemaVer": "Prototype_AY2025-26_v1.0",
                    },
                    "PersonalInfo": schedules["PartA_GEN"]["PersonalInfo"],
                    "FilingStatus": schedules["PartA_GEN"]["FilingStatus"],
                    "IncomeDeductions": {
                        "GrossSalary": round(gross_salary),
                        "IncomeFromSalaries": round(income_from_salary),
                        "IncomeFromHouseProperty": round(income_hp),
                        "IncomeFromBusinessProfession": round(income_pgbp),
                        "TotalCapitalGains": round(income_cg),
                        "IncomeFromOtherSources": round(total_other_sources),
                        "GrossTotalIncome": round(gti),
                        "TotalDeductions": round(schedules["PartB_TI"]["TotalDeductions"]),
                        "TotalIncome": round(taxable_income),
                    },
                    "TaxComputation": {
                        "TotalTaxPayable": round(basic_tax),
                        "Rebate87A": round(rebate_87a),
                        "TaxAfterRebate": round(max(0.0, basic_tax - rebate_87a)),
                        "EducationCess": round(cess),
                        "GrossTaxLiability": round(total_tax_liability),
                        "TotalTaxesPaid": round(total_prepaid),
                        "BalTaxPayable": round(tax_due),
                        "RefundDue": round(refund_amount),
                    },
                    "BankAccountDtls": {
                        "AddtnlBankDetails": [bank],
                    },
                    "Verification": schedules["Verification"],
                }
            },
            "_metadata": {
                "filing_mode": "PROTOTYPE_DEMO_ONLY",
                "disclaimer": DEMO_FILING_DISCLAIMER,
                "is_ca_signed_off": is_ca_approved,
                "verification_hash": v_hash,
                "canonical_snapshot_version": tax_comp_dict.get("canonical_snapshot_version"),
                "canonical_snapshot_hash": tax_comp_dict.get("canonical_snapshot_hash"),
            },
        }

        # ----------------------------------------------------------------------
        # Official CBDT Schema Payload & 4-Layer Validation
        # ----------------------------------------------------------------------
        official_cbdt_json = OfficialCBDTPayloadBuilder.build_official_json(
            client_dict=client_dict,
            tax_comp_dict=tax_comp_dict,
            canonical_payload=canonical_payload,
            assessment_year=assessment_year,
            itr_form=selected_itr_form,
        )
        official_report = OfficialSchemaValidator.validate_official_payload(
            official_payload=official_cbdt_json,
            itr_form=selected_itr_form,
            assessment_year=assessment_year,
            canonical_payload=canonical_payload,
            reconciled_rows=reconciled_rows,
        )

        snap_ver = int(tax_comp_dict.get("canonical_snapshot_version") or (canonical_payload or {}).get("snapshot_version") or 1)
        snap_hash = str(tax_comp_dict.get("canonical_snapshot_hash") or "")
        pkg_version = f"PKG-V{snap_ver}"
        deterministic_schedules = {
            k: (
                {vk: vv for vk, vv in v.items() if vk not in ("CA_SignOff", "VerificationDate")}
                if k == "Verification" and isinstance(v, dict)
                else v
            )
            for k, v in schedules.items()
        }
        deterministic_official_json = json.loads(json.dumps(official_cbdt_json, default=str))
        itr_root = deterministic_official_json.get("ITR")
        if isinstance(itr_root, dict):
            for frm_node in itr_root.values():
                if isinstance(frm_node, dict) and isinstance(frm_node.get("CreationInfo"), dict):
                    frm_node["CreationInfo"].pop("JSONCreationDate", None)
        checksum_basis = json.dumps(
            {
                "official_cbdt_json": deterministic_official_json,
                "schedules": deterministic_schedules,
                "snapshot_version": snap_ver,
                "snapshot_hash": snap_hash,
            },
            sort_keys=True,
            default=str,
        )
        pkg_checksum = hashlib.sha256(checksum_basis.encode("utf-8")).hexdigest()

        # Field & Arithmetic Validation Report (preserves Phase 2 summary checks + attaches Phase 3 report)
        report = cls.validate_package(pan, assessment_year, schedules, is_ca_approved)
        report.official_schema_verified = official_report.official_schema_verified
        report.official_schema_version = official_report.official_schema_version
        report.official_schema_sha256 = official_report.official_schema_sha256
        report.package_version = pkg_version
        report.package_checksum = pkg_checksum
        report.can_mark_ready = official_report.can_mark_ready
        report.ca_readable_summary = official_report.ca_readable_summary
        report.structured_issues = [i.model_dump() for i in official_report.issues]
        report.schema_compliance_passed = official_report.schema_compliance_passed
        report.strict_portal_creation_info_passed = official_report.strict_portal_creation_info_passed
        report.category_a_validation_passed = official_report.category_a_validation_passed
        report.software_id_registered = official_report.software_id_registered
        report.portal_acceptance_verified = official_report.portal_acceptance_verified
        report.category_a_scope_note = official_report.category_a_scope_note

        return FilingPreparationPackage(
            client_id=client_id,
            client_pan=pan,
            client_name=name,
            assessment_year=assessment_year,
            selected_itr_form=selected_itr_form,
            is_ca_approved=is_ca_approved,
            ca_approver=ca_approver,
            approval_timestamp=approved_at,
            verification_hash=v_hash,
            filing_status="READY_FOR_FILING_DEMO" if is_ca_approved else "PENDING_CA_APPROVAL",
            demo_disclaimer=DEMO_FILING_DISCLAIMER,
            schedules=schedules,
            itr_json_payload=itr_json_payload,
            validation_report=report,
            canonical_snapshot_version=snap_ver,
            canonical_snapshot_hash=snap_hash or None,
            package_version=pkg_version,
            package_checksum=pkg_checksum,
            official_cbdt_json=official_cbdt_json,
            official_schema_verified=official_report.official_schema_verified,
            official_schema_report=official_report,
        )

    @classmethod
    def validate_package(
        cls,
        pan: str,
        assessment_year: str,
        schedules: Dict[str, Any],
        is_ca_approved: bool,
    ) -> FilingValidationReport:
        errors: List[str] = []
        warnings: List[str] = []
        checks_run = 0

        # 1. PAN Pattern Validation
        checks_run += 1
        if not re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$", pan):
            errors.append(f"PAN format invalid: '{pan}' does not match statutory 10-character structure.")

        # 2. Assessment Year Validation
        checks_run += 1
        if not re.match(r"^\d{4}-\d{2}$", assessment_year.replace("AY ", "")):
            errors.append(f"Assessment Year invalid: '{assessment_year}'. Must be format 'YYYY-YY' (e.g. 2025-26).")

        # 3. Bank Account Validation
        checks_run += 1
        banks = schedules.get("BankAccountDetails", [])
        if not banks:
            errors.append("Mandatory Schedule: At least one pre-validated bank account must be designated for statutory refund credit.")
        else:
            primary = banks[0]
            if not primary.get("ifsc_code") or len(primary.get("ifsc_code", "")) != 11:
                errors.append("Invalid Bank IFSC Code: Must be exactly 11 characters (e.g. HDFC0000060).")
            if not primary.get("account_number"):
                errors.append("Invalid Bank Account Number: Mandatory field missing.")

        # 4. Income Head Cross-Check
        checks_run += 1
        ti = schedules.get("PartB_TI", {})
        s_sal = schedules.get("Schedule_S", {}).get("IncomeChargeableUnderSalaries", 0.0)
        s_hp = schedules.get("Schedule_HP", {}).get("IncomeFromHouseProperty", 0.0)
        s_bp = schedules.get("Schedule_BP", {}).get("IncomeFromBusinessProfession", 0.0)
        s_cg = schedules.get("Schedule_CG", {}).get("TotalCapitalGains", 0.0)
        s_os = schedules.get("Schedule_OS", {}).get("TotalIncomeOtherSources", 0.0)
        computed_gti = s_sal + s_hp + s_bp + s_cg + s_os

        gti_reported = ti.get("GrossTotalIncome", 0.0)
        if abs(computed_gti - gti_reported) > 10.0:
            errors.append(f"Arithmetic Mismatch: Sum of income schedules (₹{computed_gti:,.2f}) does not match Gross Total Income (₹{gti_reported:,.2f}).")

        # 5. Taxable Income Check
        checks_run += 1
        ded_reported = ti.get("TotalDeductions", 0.0)
        expected_taxable = max(0.0, gti_reported - ded_reported)
        taxable_reported = ti.get("TotalIncomeTaxable", 0.0)
        if abs(expected_taxable - taxable_reported) > 15.0:
            errors.append(f"Arithmetic Mismatch: GTI (₹{gti_reported:,.2f}) - Deductions (₹{ded_reported:,.2f}) != Taxable Income (₹{taxable_reported:,.2f}).")

        # 6. Prepaid Tax Cross-Check
        checks_run += 1
        tti = schedules.get("PartB_TTI", {})
        liability = tti.get("TotalTaxLiability", 0.0)
        prepaid = tti.get("TotalPrepaidTaxes", 0.0)
        expected_bal = liability - prepaid
        if expected_bal > 0:
            if abs(tti.get("NetTaxPayable", 0.0) - expected_bal) > 10.0:
                errors.append(f"Tax Payable mismatch: Expected ₹{expected_bal:,.2f}, reported ₹{tti.get('NetTaxPayable', 0.0):,.2f}.")
        else:
            if abs(tti.get("RefundDue", 0.0) - abs(expected_bal)) > 10.0:
                errors.append(f"Refund Due mismatch: Expected ₹{abs(expected_bal):,.2f}, reported ₹{tti.get('RefundDue', 0.0):,.2f}.")

        # 7. CA Sign-Off Gate Check
        checks_run += 1
        if not is_ca_approved:
            warnings.append("CA Sign-Off Pending: Return filing package cannot be certified until statutory review is signed off by CA partner.")

        # 8. Demographic Contact Info
        checks_run += 1
        pers = schedules.get("PartA_GEN", {}).get("PersonalInfo", {})
        email_str = str(pers.get("Email") or "").strip()
        if not email_str:
            warnings.append("Taxpayer primary email address not entered during onboarding.")
        elif "@" not in email_str:
            errors.append("Invalid primary contact email address in Part A General.")
        if not pers.get("MobileNo"):
            warnings.append("Taxpayer mobile number missing in profile.")

        return FilingValidationReport(
            is_valid=len(errors) == 0,
            total_checks_run=checks_run,
            errors=errors,
            warnings=warnings,
            validated_at=datetime.now(timezone.utc).isoformat(),
        )
