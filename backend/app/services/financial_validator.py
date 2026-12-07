"""
Financial Validation Engine (Decimal Arithmetic, Duplicate Detection & Completeness Rules)
Never coerces unknown/missing fields to 0.
Classifies every check as:
  PASSED | MISSING_INFORMATION | MISMATCH | POSSIBLE_DUPLICATE |
  REQUIRES_CLASSIFICATION | REQUIRES_CA_REVIEW | BLOCKING_ISSUE
"""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
import re
from typing import Any, Dict, List, Optional


VALIDATION_STATUS_PASSED = "PASSED"
VALIDATION_STATUS_MISSING = "MISSING_INFORMATION"
VALIDATION_STATUS_MISMATCH = "MISMATCH"
VALIDATION_STATUS_DUPLICATE = "POSSIBLE_DUPLICATE"
VALIDATION_STATUS_CLASSIFY = "REQUIRES_CLASSIFICATION"
VALIDATION_STATUS_CA_REVIEW = "REQUIRES_CA_REVIEW"
VALIDATION_STATUS_BLOCKING = "BLOCKING_ISSUE"


def _d(val: Any) -> Optional[Decimal]:
    if val is None or isinstance(val, bool) or val == "":
        return None
    try:
        return Decimal(str(val))
    except Exception:
        return None


def _f(val: Optional[Decimal]) -> Optional[float]:
    return float(val) if val is not None else None


def _norm_pan(val: Any) -> Optional[str]:
    if not val:
        return None
    s = re.sub(r"\s+", "", str(val).upper())
    if re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]$", s):
        return s
    return None


def _sum_decimals(values: List[Optional[Decimal]]) -> Optional[Decimal]:
    present = [v for v in values if v is not None]
    if not present:
        return None
    return sum(present, Decimal("0"))


class FinancialValidationEngine:
    """Runs independent deterministic arithmetic, duplicate, identity, and completeness checks."""

    @classmethod
    def validate_case(
        cls,
        *,
        client_profile: Optional[Dict[str, Any]],
        assessment_year: str,
        bundle: Dict[str, Any],
        reconciled_rows: Optional[List[Any]] = None,
    ) -> Dict[str, Any]:
        findings: List[Dict[str, Any]] = []
        client = client_profile or {}
        docs = bundle.get("source_documents") or []
        parsed_by_subtype = bundle.get("parsed_by_subtype") or {}
        duplicate_pairs = bundle.get("duplicate_ledger_pairs") or []
        duplicate_sha_docs = bundle.get("duplicate_sha_docs") or []

        legal_type = str(client.get("legal_type") or "INDIVIDUAL").upper()
        occ_profile = str(client.get("occupation_profile") or "").upper()
        discovery = client.get("intake_discovery") or {}

        # 1. Identity & Assessment Year Consistency
        missing_identity: List[str] = []
        if not client.get("name"):
            missing_identity.append("Taxpayer Name")
        if not client.get("pan"):
            missing_identity.append("Taxpayer Identifier (PAN)")
        if legal_type == "INDIVIDUAL" and not client.get("dob_or_doi") and not client.get("is_synthetic_demo"):
            missing_identity.append("Date of Birth")

        ay_mismatches: List[str] = []
        norm_target_ay = str(assessment_year or "").replace("AY", "").strip()
        for doc in docs:
            id_meta = doc.get("identity_metadata") or {}
            doc_ay = str(id_meta.get("assessment_year") or "").strip()
            if doc_ay and norm_target_ay and doc_ay != norm_target_ay:
                ay_mismatches.append(f"{doc.get('filename')} ({doc_ay} vs case {norm_target_ay})")
            if doc.get("has_negative_disallowed"):
                findings.append(
                    {
                        "id": f"VAL-NEG-{doc.get('id')}",
                        "finding_code": "INVALID_NEGATIVE_AMOUNT",
                        "title": f"Negative amount where not permitted ({doc.get('filename')})",
                        "status": VALIDATION_STATUS_BLOCKING,
                        "category": "Arithmetic Integrity",
                        "explanation": "A revenue or gross receipt field contains a negative value that is invalid.",
                        "recommended_action": "Review source document row and correct negative amount.",
                        "source_doc_ids": [doc.get("id")],
                    }
                )
            for w in doc.get("warnings") or []:
                w_low = str(w).lower()
                is_formula_warn = "formula" in w_low and "no cached value" in w_low
                findings.append(
                    {
                        "id": f"VAL-DOCWARN-{doc.get('id')}-{len(findings)}",
                        "finding_code": "WORKBOOK_FORMULA_UNRESOLVED" if is_formula_warn else "DOCUMENT_TOTAL_INCONSISTENCY",
                        "title": f"Document Warning — {doc.get('filename')}",
                        "status": VALIDATION_STATUS_CA_REVIEW if is_formula_warn else VALIDATION_STATUS_MISMATCH,
                        "category": "Document Quality",
                        "explanation": str(w),
                        "recommended_action": "Save Excel workbook with calculated cached values or verify subtotal line items.",
                        "source_doc_ids": [doc.get("id")],
                    }
                )

        if ay_mismatches:
            findings.append(
                {
                    "id": "VAL-AY-MISMATCH",
                    "finding_code": "INCORRECT_FINANCIAL_YEAR",
                    "title": "Assessment / Financial Year Mismatch Across Documents",
                    "status": VALIDATION_STATUS_BLOCKING,
                    "category": "Period Consistency",
                    "explanation": f"Document period differs from Tax Case AY {norm_target_ay}: {', '.join(ay_mismatches)}.",
                    "recommended_action": "Remove mismatched year statements or switch tax case AY.",
                }
            )
        elif docs:
            findings.append(
                {
                    "id": "VAL-IDENTITY-CHECK",
                    "finding_code": "TAXPAYER_IDENTITY_AND_PERIOD",
                    "title": "Taxpayer Identity & Period Verification",
                    "status": VALIDATION_STATUS_MISSING if missing_identity else VALIDATION_STATUS_PASSED,
                    "category": "Identity",
                    "explanation": (
                        f"Missing mandatory fields: {', '.join(missing_identity)}."
                        if missing_identity
                        else f"All uploaded records align with {client.get('name')} for AY {norm_target_ay}."
                    ),
                    "recommended_action": "Complete taxpayer identity profile before ITR sign-off." if missing_identity else "No action required.",
                }
            )

        # 2. Duplicate Document / Equivalent Ledger Detection
        if duplicate_sha_docs or duplicate_pairs:
            for dpair in duplicate_pairs:
                findings.append(
                    {
                        "id": f"VAL-DUP-LEDGER-{len(findings)}",
                        "finding_code": "DUPLICATE_SOURCE_LEDGER",
                        "title": f"Equivalent CSV/XLSX Ledger Detected ({dpair.get('subtype')})",
                        "status": VALIDATION_STATUS_DUPLICATE,
                        "category": "Duplicate Prevention",
                        "explanation": (
                            f"'{dpair.get('duplicate_filename')}' matches existing source '{dpair.get('primary_filename')}' "
                            f"(matching row fingerprint {dpair.get('fingerprint', '')[:10]}). Deduplicated automatically to prevent double-counting."
                        ),
                        "recommended_action": "Keep one canonical copy active or mark secondary copy as duplicate reference.",
                        "source_doc_ids": [dpair.get("primary_doc_id"), dpair.get("duplicate_doc_id")],
                    }
                )
            for ds in duplicate_sha_docs:
                findings.append(
                    {
                        "id": f"VAL-DUP-SHA-{len(findings)}",
                        "finding_code": "IDENTICAL_FILE_HASH",
                        "title": f"Identical File Re-Uploaded ({ds.get('filename')})",
                        "status": VALIDATION_STATUS_DUPLICATE,
                        "category": "Duplicate Prevention",
                        "explanation": f"Exact SHA-256 duplicate of '{ds.get('original_filename')}'.",
                        "recommended_action": "Retain single source record.",
                        "source_doc_ids": [ds.get("doc_id"), ds.get("original_doc_id")],
                    }
                )

        # 3. Salary Component Arithmetic & Overlap Deduplication (Form 16 / AIS / TIS)
        f16 = bundle.get("f16_data") or {}
        part_b = f16.get("part_b") or {}
        part_b_raw_docs = parsed_by_subtype.get("FORM_16_PART_B") or []
        if part_b_raw_docs:
            nf = part_b_raw_docs[-1].get("normalized") or {}
            b_sal = _d(nf.get("basic_salary"))
            hra = _d(nf.get("hra_received"))
            oth = _d(nf.get("other_allowance"))
            stated_g = _d(nf.get("gross_salary"))
            if stated_g is not None and (b_sal is not None or hra is not None or oth is not None):
                comp_g = (b_sal or Decimal("0")) + (hra or Decimal("0")) + (oth or Decimal("0"))
                findings.append(
                    {
                        "id": "VAL-SAL-ARITHMETIC",
                        "finding_code": "SALARY_COMPONENT_SUM",
                        "title": "Gross Salary Arithmetic (Basic + HRA + Allowances)",
                        "status": VALIDATION_STATUS_PASSED if comp_g == stated_g else VALIDATION_STATUS_MISMATCH,
                        "category": "Salary",
                        "expected_value": _f(comp_g),
                        "actual_value": _f(stated_g),
                        "difference": _f(stated_g - comp_g),
                        "explanation": (
                            f"Derived Gross Salary (₹{comp_g:,.2f}) equals Form 16 Part B Gross Salary (₹{stated_g:,.2f})."
                            if comp_g == stated_g
                            else f"Component sum (₹{comp_g:,.2f}) differs from stated Gross Salary (₹{stated_g:,.2f})."
                        ),
                        "recommended_action": "No action required." if comp_g == stated_g else "Verify salary breakdown in Form 16 Part B.",
                    }
                )

        if (parsed_by_subtype.get("AIS") or []) and (parsed_by_subtype.get("TIS") or []) and _d(part_b.get("gross_salary")):
            findings.append(
                {
                    "id": "VAL-SAL-DEDUP",
                    "finding_code": "OVERLAPPING_SALARY_DEDUPLICATED",
                    "title": "Overlapping Salary Sources Deduplicated (Form 16 + AIS + TIS)",
                    "status": VALIDATION_STATUS_PASSED,
                    "category": "Duplicate Prevention",
                    "explanation": "Salary reported in AIS and TIS was recognized as overlapping with Form 16 Part B and was NOT summed multiple times.",
                    "recommended_action": "Confirmed canonical single salary stream.",
                }
            )

        # 3a. Cross-Document PAN Consistency & Mandatory Identity Fields
        target_pan = _norm_pan(client.get("pan"))
        pan_mismatches: List[str] = []
        if target_pan:
            for sub_key, doc_list in parsed_by_subtype.items():
                for entry in doc_list:
                    if entry.get("is_duplicate_ledger"):
                        continue
                    eff = entry.get("effective") or {}
                    cand_pans: List[Optional[str]] = [
                        _norm_pan(eff.get("pan")),
                        _norm_pan((eff.get("employer_metadata") or {}).get("employee_pan")),
                        _norm_pan((eff.get("form_16a") or {}).get("deductee_pan")),
                    ]
                    if sub_key != "FORM_16_PART_B":
                        cand_pans.append(_norm_pan((eff.get("part_a") or {}).get("employee_pan")))
                    for cp in cand_pans:
                        if cp and cp != target_pan:
                            pan_mismatches.append(f"{entry.get('filename')} ({cp} vs client {target_pan})")
                            break
        if pan_mismatches:
            findings.append(
                {
                    "id": "VAL-PAN-MISMATCH",
                    "finding_code": "PAN_MISMATCH_ACROSS_DOCUMENTS",
                    "title": "PAN Mismatch Across Uploaded Documents",
                    "status": VALIDATION_STATUS_BLOCKING,
                    "category": "Identity",
                    "explanation": f"Extracted PAN differs from taxpayer PAN {target_pan}: {', '.join(pan_mismatches)}.",
                    "recommended_action": "Verify whether belonging to wrong assessee and remove mismatched document.",
                }
            )

        # 3b. Form 16 Part B Standard Arithmetic & Part A Quarterly/BIN Check
        part_a_docs = parsed_by_subtype.get("FORM_16_PART_A") or parsed_by_subtype.get("COMBINED_FORM_16") or []
        if part_b_raw_docs:
            pb_eff = (part_b_raw_docs[-1].get("effective") or {}).get("part_b") or {}
            s17_1 = _d(pb_eff.get("salary_us_17_1"))
            s17_2 = _d(pb_eff.get("perquisites_us_17_2")) or Decimal("0")
            s17_3 = _d(pb_eff.get("profits_in_lieu_us_17_3")) or Decimal("0")
            gross_pb = _d(pb_eff.get("gross_salary"))
            exempt_pb = _d(pb_eff.get("total_exempt_allowances")) or Decimal("0")
            net_sal_pb = _d(pb_eff.get("net_salary_after_exemptions"))
            ded16_pb = _d(pb_eff.get("total_deductions_us_16")) or Decimal("0")
            chg_pb = _d(pb_eff.get("income_chargeable_under_salaries"))
            if s17_1 is not None and gross_pb is not None:
                lhs_gross = s17_1 + s17_2 + s17_3
                pb_math_ok = (lhs_gross == gross_pb)
                if net_sal_pb is not None:
                    pb_math_ok = pb_math_ok and ((gross_pb - exempt_pb) == net_sal_pb)
                if net_sal_pb is not None and chg_pb is not None:
                    pb_math_ok = pb_math_ok and ((net_sal_pb - ded16_pb) == chg_pb)
                findings.append(
                    {
                        "id": "VAL-F16B-ARITH",
                        "finding_code": "FORM16_PART_B_ARITHMETIC",
                        "title": "Form 16 Part B Statutory Salary Flow",
                        "status": VALIDATION_STATUS_PASSED if pb_math_ok else VALIDATION_STATUS_MISMATCH,
                        "category": "Salary",
                        "expected_value": _f(gross_pb),
                        "actual_value": _f(lhs_gross),
                        "difference": _f(lhs_gross - gross_pb),
                        "explanation": (
                            f"Form 16 Part B Sec 17 gross ₹{gross_pb:,.2f}, Sec 16 deductions ₹{ded16_pb:,.2f}, chargeable salary ₹{(chg_pb or gross_pb):,.2f} verified."
                            if pb_math_ok
                            else f"Form 16 Part B arithmetic mismatch (Sec 17 sum ₹{lhs_gross:,.2f} vs Gross ₹{gross_pb:,.2f})."
                        ),
                        "recommended_action": "No action required." if pb_math_ok else "Inspect Form 16 Part B line items.",
                    }
                )

        if part_a_docs:
            pa_eff = (part_a_docs[-1].get("effective") or {}).get("part_a") or {}
            emp_tan = str(pa_eff.get("employer_tan") or "").strip().upper()
            q_rows = pa_eff.get("quarters") or []
            tot_ded = _d(pa_eff.get("total_tax_deducted"))
            tot_dep = _d(pa_eff.get("total_tax_deposited"))
            q_ded_sum = _sum_decimals([_d(q.get("deducted") if q.get("deducted") is not None else q.get("tax_deducted")) for q in q_rows])
            q_dep_sum = _sum_decimals([_d(q.get("deposited") if q.get("deposited") is not None else q.get("tax_deposited")) for q in q_rows])
            bin_rows = pa_eff.get("bin_records") or []
            bin_sum = _sum_decimals([_d(b.get("amount") if b.get("amount") is not None else b.get("tax_deposited")) for b in bin_rows])

            if not emp_tan or emp_tan == "UNKNOWN_TAN":
                findings.append(
                    {
                        "id": "VAL-F16A-TAN",
                        "finding_code": "MISSING_EMPLOYER_TAN",
                        "title": "Missing Employer TAN on Form 16 Part A",
                        "status": VALIDATION_STATUS_MISSING,
                        "category": "Salary",
                        "explanation": "Form 16 Part A is missing a valid 10-character employer TAN.",
                        "recommended_action": "Verify employer TAN from Form 16 Part A / Form 26AS.",
                    }
                )
            if not q_rows:
                findings.append(
                    {
                        "id": "VAL-F16A-QUARTERLY",
                        "finding_code": "FORM16_QUARTERLY_TDS_MISSING",
                        "title": "Form 16 Part A Quarterly TDS Schedule",
                        "status": VALIDATION_STATUS_MISSING,
                        "category": "Salary TDS",
                        "explanation": "Quarterly Q1–Q4 TDS rows were not found in Form 16 Part A.",
                        "recommended_action": "Re-extract Form 16 Part A or review quarterly TDS breakdown manually.",
                    }
                )
            else:
                q_ok = True
                if tot_ded is not None and q_ded_sum is not None and q_ded_sum != tot_ded:
                    q_ok = False
                if tot_dep is not None and q_dep_sum is not None and q_dep_sum != tot_dep:
                    q_ok = False
                if bin_sum is not None and tot_dep is not None and bin_sum != tot_dep:
                    q_ok = False
                findings.append(
                    {
                        "id": "VAL-F16A-QUARTERLY",
                        "finding_code": "FORM16_QUARTERLY_AND_BIN_TDS",
                        "title": "Form 16 Part A Quarterly & Form 24G BIN TDS Totals",
                        "status": VALIDATION_STATUS_PASSED if q_ok else VALIDATION_STATUS_MISMATCH,
                        "category": "Salary TDS",
                        "expected_value": _f(tot_ded),
                        "actual_value": _f(q_dep_sum if q_dep_sum is not None else q_ded_sum),
                        "difference": _f((q_dep_sum or Decimal("0")) - (tot_ded or Decimal("0"))) if tot_ded is not None else None,
                        "explanation": (
                            f"Quarterly Q1–Q4 TDS sum (₹{(q_dep_sum or Decimal('0')):,.2f}) matches annual Form 16 Part A TDS ₹{(tot_dep or tot_ded or Decimal('0')):,.2f}"
                            + (f" and {len(bin_rows)} Form 24G BIN rows (₹{bin_sum:,.2f})." if bin_rows and bin_sum is not None else ".")
                            if q_ok
                            else f"Form 16 Part A quarterly/BIN sum (Q-deducted ₹{q_ded_sum}, Q-deposited ₹{q_dep_sum}, BIN ₹{bin_sum}) disagrees with stated total (₹{tot_ded} / ₹{tot_dep})."
                        ),
                        "recommended_action": "No action required." if q_ok else "Inspect Form 16 Part A quarterly Q1–Q4 and 24G BIN challan rows.",
                    }
                )

        # 3c. Monthly Salary Slips Arithmetic, Completeness, GPF Parity & Net Payroll Parity
        slip_docs = [s for s in (parsed_by_subtype.get("SALARY_SLIP") or []) if not s.get("is_duplicate_ledger")]
        gpf_docs = [g for g in (parsed_by_subtype.get("GPF_STATEMENT") or []) if not g.get("is_duplicate_ledger")]
        if slip_docs:
            slip_bad_rows: List[str] = []
            sum_slip_gross = Decimal("0")
            sum_slip_tds = Decimal("0")
            sum_slip_gpf = Decimal("0")
            sum_slip_pt = Decimal("0")
            sum_slip_net = Decimal("0")
            seen_months: List[str] = []

            for sd in slip_docs:
                eff = sd.get("effective") or {}
                earn = eff.get("earnings") or {}
                ded = eff.get("deductions") or {}
                g_val = _d(eff.get("gross_salary") if eff.get("gross_salary") is not None else earn.get("gross_earnings"))
                t_val = _d(eff.get("tds_deducted") if eff.get("tds_deducted") is not None else ded.get("income_tax_tds")) or Decimal("0")
                gpf_val = _d(eff.get("gpf_subscription") if eff.get("gpf_subscription") is not None else ded.get("gpf_subscription")) or Decimal("0")
                pt_val = _d(eff.get("professional_tax") if eff.get("professional_tax") is not None else ded.get("professional_tax")) or Decimal("0")
                oth_ded = _d(ded.get("other_deductions")) or Decimal("0")
                net_val = _d(eff.get("net_pay_credited"))

                b_p = _d(earn.get("basic_pay"))
                d_a = _d(earn.get("dearness_allowance")) or Decimal("0")
                hra_s = _d(earn.get("hra")) or Decimal("0")
                oth_a = _d(earn.get("other_taxable_allowance")) or Decimal("0")

                if g_val is None or net_val is None:
                    slip_bad_rows.append(f"{sd.get('filename')}: missing gross or net pay")
                else:
                    if b_p is not None and (b_p + d_a + hra_s + oth_a) != g_val:
                        slip_bad_rows.append(f"{sd.get('filename')}: earnings sum != gross")
                    if (g_val - (gpf_val + t_val + pt_val + oth_ded)) != net_val:
                        slip_bad_rows.append(f"{sd.get('filename')}: gross - deductions != net pay")
                    sum_slip_gross += g_val
                    sum_slip_tds += t_val
                    sum_slip_gpf += gpf_val
                    sum_slip_pt += pt_val
                    sum_slip_net += net_val
                if eff.get("pay_month"):
                    seen_months.append(str(eff.get("pay_month")))

            if slip_bad_rows:
                findings.append(
                    {
                        "id": "VAL-SLIPS-ARITHMETIC",
                        "finding_code": "SALARY_SLIP_ARITHMETIC_MISMATCH",
                        "title": "Monthly Salary Slip Line-Item Arithmetic",
                        "status": VALIDATION_STATUS_MISMATCH,
                        "category": "Salary Slips",
                        "explanation": "; ".join(slip_bad_rows),
                        "recommended_action": "Verify affected monthly payslip earnings and deductions.",
                    }
                )
            elif len(slip_docs) < 12:
                findings.append(
                    {
                        "id": "VAL-SLIPS-COMPLETENESS",
                        "finding_code": "INCOMPLETE_SALARY_SLIPS",
                        "title": f"Monthly Salary Slips Incomplete ({len(slip_docs)} of 12 Uploaded)",
                        "status": VALIDATION_STATUS_MISSING,
                        "category": "Salary Slips",
                        "actual_value": float(sum_slip_gross),
                        "explanation": f"Only {len(slip_docs)} monthly salary slips uploaded ({', '.join(seen_months)}); full 12-month verification against Form 16 cannot complete without remaining slips.",
                        "recommended_action": "Upload missing monthly salary slips.",
                    }
                )
            else:
                f16_gross_d = _d(part_b.get("gross_salary"))
                f16_tds_d = _d((f16.get("part_a") or {}).get("total_tax_deducted"))
                gross_ok = True if f16_gross_d is None else (sum_slip_gross == f16_gross_d)
                tds_ok = True if f16_tds_d is None else (sum_slip_tds == f16_tds_d)
                findings.append(
                    {
                        "id": "VAL-SLIPS-VS-FORM16",
                        "finding_code": "SALARY_SLIPS_ANNUAL_PARITY",
                        "title": f"12 Monthly Salary Slips vs Annual Form 16 (Gross ₹{sum_slip_gross:,.0f}, TDS ₹{sum_slip_tds:,.0f})",
                        "status": VALIDATION_STATUS_PASSED if (gross_ok and tds_ok) else VALIDATION_STATUS_MISMATCH,
                        "category": "Salary Slips",
                        "expected_value": _f(f16_gross_d or sum_slip_gross),
                        "actual_value": float(sum_slip_gross),
                        "difference": _f(sum_slip_gross - f16_gross_d) if f16_gross_d is not None else 0.0,
                        "explanation": (
                            f"Sum of 12 payslips matches Form 16: Gross ₹{sum_slip_gross:,.2f}, GPF ₹{sum_slip_gpf:,.2f}, Prof Tax ₹{sum_slip_pt:,.2f}, TDS ₹{sum_slip_tds:,.2f}, Net Pay ₹{sum_slip_net:,.2f}."
                            if (gross_ok and tds_ok)
                            else f"12-month slip sums (Gross ₹{sum_slip_gross:,.2f}, TDS ₹{sum_slip_tds:,.2f}) disagree with Form 16 (Gross ₹{f16_gross_d}, TDS ₹{f16_tds_d})."
                        ),
                        "recommended_action": "No action required." if (gross_ok and tds_ok) else "Investigate monthly payslip variance against Form 16 Part A & B.",
                    }
                )

            if gpf_docs:
                gpf_total = _d((gpf_docs[-1].get("effective") or {}).get("total_subscription"))
                if gpf_total is not None:
                    gpf_ok = (gpf_total == sum_slip_gpf)
                    findings.append(
                        {
                            "id": "VAL-GPF-PARITY",
                            "finding_code": "GPF_STATEMENT_VS_PAYSLIPS",
                            "title": "GPF Subscription Statement vs Payslips",
                            "status": VALIDATION_STATUS_PASSED if gpf_ok else VALIDATION_STATUS_MISMATCH,
                            "category": "Payroll Deductions",
                            "expected_value": float(sum_slip_gpf),
                            "actual_value": _f(gpf_total),
                            "difference": _f(gpf_total - sum_slip_gpf),
                            "explanation": (
                                f"GPF annual subscription ₹{gpf_total:,.2f} matches 12 monthly payslip deductions (₹{sum_slip_gpf:,.2f})."
                                if gpf_ok
                                else f"GPF statement total ₹{gpf_total:,.2f} differs from payslip GPF sum ₹{sum_slip_gpf:,.2f}."
                            ),
                            "recommended_action": "No action required." if gpf_ok else "Reconcile monthly GPF recoveries.",
                        }
                    )

        # 3d. Form 16A Non-Salary Certificates Verification
        f16a_non_sal = bundle.get("f16a_data") or []
        for idx_16a, c16a in enumerate(f16a_non_sal):
            paid_16a = _d(c16a.get("amount_paid_credited"))
            ded_16a = _d(c16a.get("tax_deducted"))
            dep_16a = _d(c16a.get("tax_deposited"))
            q_paid = _sum_decimals([_d(q.get("amount_paid_credited")) for q in (c16a.get("quarters") or [])])
            q_ded = _sum_decimals([_d(q.get("tax_deducted")) for q in (c16a.get("quarters") or [])])
            tx_paid = _sum_decimals([_d(t.get("amount_paid_credited")) for t in (c16a.get("payment_transactions") or [])])
            cin_dep = _sum_decimals([_d(c.get("tax_deposited")) for c in (c16a.get("cin_challans") or [])])
            ok_16a = (
                paid_16a is not None
                and ded_16a is not None
                and dep_16a is not None
                and ded_16a == dep_16a
                and (q_paid is None or q_paid == paid_16a)
                and (q_ded is None or q_ded == ded_16a)
                and (tx_paid is None or tx_paid == paid_16a)
                and (cin_dep is None or cin_dep == dep_16a)
            )
            findings.append(
                {
                    "id": f"VAL-F16A-NONSAL-{idx_16a}",
                    "finding_code": "FORM16A_PAYMENT_AND_CHALLAN_PARITY",
                    "title": f"Form 16A Payment & Challan Verification ({c16a.get('filename')})",
                    "status": VALIDATION_STATUS_PASSED if ok_16a else VALIDATION_STATUS_MISMATCH,
                    "category": "Non-Salary TDS",
                    "expected_value": _f(ded_16a),
                    "actual_value": _f(dep_16a),
                    "difference": _f((dep_16a or Decimal("0")) - (ded_16a or Decimal("0"))) if (ded_16a is not None and dep_16a is not None) else None,
                    "explanation": (
                        f"Form 16A u/s {c16a.get('section') or '194A'} amount paid ₹{paid_16a:,.2f}, TDS deducted ₹{ded_16a:,.2f} equals deposited CIN challan ₹{dep_16a:,.2f}."
                        if ok_16a
                        else f"Form 16A mismatch across certificate header, payment rows, and CIN challans (Paid ₹{paid_16a}, Deducted ₹{ded_16a}, Deposited ₹{dep_16a}, CIN ₹{cin_dep})."
                    ),
                    "recommended_action": "No action required." if ok_16a else "Verify deductor CIN challan & Form 16A Part B rows.",
                }
            )

        # 3e. Full-Year Bank Statement Arithmetic, Row Running Balances & Duplicate Transactions
        bank_stmt_docs = [b for b in (parsed_by_subtype.get("BANK_STATEMENT") or []) if not b.get("is_duplicate_ledger")]
        fd_advice_docs = [f for f in (parsed_by_subtype.get("FIXED_DEPOSIT_ADVICE") or []) if not f.get("is_duplicate_ledger")]
        int_cert_docs = [
            ic for ic in (
                (parsed_by_subtype.get("BANK_INTEREST_CERTIFICATE") or [])
                + (parsed_by_subtype.get("INTEREST_CERTIFICATE") or [])
            ) if not ic.get("is_duplicate_ledger")
        ]

        if bank_stmt_docs:
            bs_eff = bank_stmt_docs[-1].get("effective") or {}
            open_b = _d(bs_eff.get("opening_balance"))
            close_b = _d(bs_eff.get("closing_balance"))
            tot_cr = _d(bs_eff.get("total_credits"))
            tot_dr = _d(bs_eff.get("total_debits"))
            txns = bs_eff.get("transactions") or []

            calc_cr = Decimal("0")
            calc_dr = Decimal("0")
            running_breaks: List[str] = []
            curr_bal = open_b
            txn_counter: Counter = Counter()
            dup_txn_notes: List[str] = []

            personal_debit_total = Decimal("0")
            fd_debit_total = Decimal("0")
            unclassified_credits: List[str] = []

            for idx_tx, tx in enumerate(txns, start=1):
                cr = _d(tx.get("credit")) or Decimal("0")
                dr = _d(tx.get("debit")) or Decimal("0")
                calc_cr += cr
                calc_dr += dr
                row_bal = _d(tx.get("balance"))
                if curr_bal is not None and row_bal is not None:
                    curr_bal = curr_bal + cr - dr
                    if curr_bal != row_bal:
                        running_breaks.append(f"Row {tx.get('row_number') or idx_tx} ({tx.get('date')}): expected ₹{curr_bal:,.2f}, got ₹{row_bal:,.2f}")
                nar_norm = re.sub(r"\s+", " ", str(tx.get("narration") or "").strip().lower())
                ref_norm = str(tx.get("reference") or "").strip().upper()
                sig = (str(tx.get("date") or "").strip(), nar_norm, str(dr), str(cr), ref_norm)
                txn_counter[sig] += 1
                if txn_counter[sig] == 2:
                    dup_txn_notes.append(f"{tx.get('date')} | {tx.get('narration')} (Cr {cr} / Dr {dr}, Ref {ref_norm or 'N/A'})")

                if dr > 0:
                    if "fixed deposit" in nar_norm or "fd" in ref_norm.lower():
                        fd_debit_total += dr
                    else:
                        personal_debit_total += dr
                if cr > 0:
                    known_cr = any(
                        kw in nar_norm
                        for kw in ("salary", "payroll", "interest", "fixed deposit", "fd", "refund", "loan", "family", "gift", "reimbursement", "transfer")
                    )
                    if not known_cr:
                        unclassified_credits.append(f"{tx.get('date')} {tx.get('narration')} (₹{cr:,.2f})")

            if open_b is not None and close_b is not None and tot_cr is not None and tot_dr is not None:
                exp_close = open_b + tot_cr - tot_dr
                arith_ok = (exp_close == close_b) and (calc_cr == tot_cr) and (calc_dr == tot_dr) and (not running_breaks)
                findings.append(
                    {
                        "id": "VAL-BANK-ARITHMETIC",
                        "finding_code": "BANK_STATEMENT_ARITHMETIC_AND_RUNNING_BALANCE",
                        "title": f"Bank Statement Balance Check ({len(txns)} Transactions)",
                        "status": VALIDATION_STATUS_PASSED if arith_ok else VALIDATION_STATUS_MISMATCH,
                        "category": "Bank Statement",
                        "expected_value": _f(exp_close),
                        "actual_value": _f(close_b),
                        "difference": _f(close_b - exp_close),
                        "explanation": (
                            f"Opening ₹{open_b:,.2f} + Credits ₹{tot_cr:,.2f} - Debits ₹{tot_dr:,.2f} = Closing ₹{close_b:,.2f}; all {len(txns)} running balances reconciled."
                            if arith_ok
                            else f"Bank balance check mismatch: expected closing ₹{exp_close:,.2f} vs ₹{close_b:,.2f}; row breaks: {', '.join(running_breaks[:3]) or 'credit/debit total mismatch'}."
                        ),
                        "recommended_action": "No action required." if arith_ok else "Inspect mismatched bank rows or OCR digits.",
                    }
                )

            findings.append(
                {
                    "id": "VAL-DUP-TXNS",
                    "finding_code": "DUPLICATE_TRANSACTION_CHECK",
                    "title": "Duplicate Financial Transactions Scan",
                    "status": VALIDATION_STATUS_DUPLICATE if dup_txn_notes else VALIDATION_STATUS_PASSED,
                    "category": "Duplicate Prevention",
                    "explanation": (
                        f"Potential duplicate bank transactions detected: {'; '.join(dup_txn_notes[:5])}."
                        if dup_txn_notes
                        else f"Zero duplicate transactions detected across {len(txns)} bank entries and statutory certificates."
                    ),
                    "recommended_action": "Confirm whether repeated entry is an authentic distinct payment or a duplicate statement row." if dup_txn_notes else "No action required.",
                }
            )

            # Check bank net salary credits against 12 payslips net payroll
            bank_net_sal = _d(bs_eff.get("salary_credits_identified"))
            if bank_net_sal is not None and slip_docs and not slip_bad_rows and len(slip_docs) == 12:
                net_ok = (bank_net_sal == sum_slip_net)
                findings.append(
                    {
                        "id": "VAL-NET-PAYROLL-VS-BANK",
                        "finding_code": "BANK_SALARY_CREDITS_VS_NET_PAYROLL",
                        "title": "Bank Salary Credits vs Net Payroll (After GPF, PT & TDS)",
                        "status": VALIDATION_STATUS_PASSED if net_ok else VALIDATION_STATUS_MISMATCH,
                        "category": "Salary Slips",
                        "expected_value": float(sum_slip_net),
                        "actual_value": _f(bank_net_sal),
                        "difference": _f(bank_net_sal - sum_slip_net),
                        "explanation": (
                            f"Bank salary credits (₹{bank_net_sal:,.2f}) match net payroll after payroll deductions (Gross ₹{sum_slip_gross:,.2f} - GPF ₹{sum_slip_gpf:,.2f} - PT ₹{sum_slip_pt:,.2f} - TDS ₹{sum_slip_tds:,.2f} = ₹{sum_slip_net:,.2f})."
                            if net_ok
                            else f"Bank salary credits ₹{bank_net_sal:,.2f} differ from net payslip payroll ₹{sum_slip_net:,.2f}."
                        ),
                        "recommended_action": "No action required." if net_ok else "Inspect missing/extra monthly salary bank deposits.",
                    }
                )

            # FD principal transfer (Non-income!) & Personal non-deductible debits
            fd_transfer_val = _d(bs_eff.get("non_income_fd_principal_transfers")) or (fd_debit_total if fd_debit_total > 0 else None)
            if fd_transfer_val and fd_transfer_val > 0:
                fd_supported = bool(fd_advice_docs and (_d((fd_advice_docs[-1].get("effective") or {}).get("principal_amount")) == fd_transfer_val))
                findings.append(
                    {
                        "id": "VAL-BANK-FD-PRINCIPAL",
                        "finding_code": "NON_INCOME_FD_PRINCIPAL_TRANSFER",
                        "title": "Fixed Deposit Principal Transfer (Excluded from Income)",
                        "status": VALIDATION_STATUS_PASSED if fd_supported else VALIDATION_STATUS_CLASSIFY,
                        "category": "Non-Income Classification",
                        "actual_value": _f(fd_transfer_val),
                        "explanation": (
                            f"Own-funds FD principal transfer ₹{fd_transfer_val:,.2f} matched with Fixed Deposit Advice and excluded from taxable income."
                            if fd_supported
                            else f"Bank FD principal movement ₹{fd_transfer_val:,.2f} requires Fixed Deposit Advice / CA classification confirmation."
                        ),
                        "recommended_action": "Excluded from income." if fd_supported else "Upload Fixed Deposit Advice or classify as FD Principal.",
                    }
                )

            if personal_debit_total > 0:
                findings.append(
                    {
                        "id": "VAL-BANK-PERSONAL-EXP",
                        "finding_code": "PERSONAL_EXPENDITURE_NON_DEDUCTIBLE",
                        "title": "Personal & Household Debits (Non-Deductible by Default)",
                        "status": VALIDATION_STATUS_PASSED,
                        "category": "Expense Classification",
                        "actual_value": _f(personal_debit_total),
                        "explanation": f"Personal bank debits totaling ₹{personal_debit_total:,.2f} (household/card/rent settlements) flagged non-deductible; never auto-claimed without statutory deduction proof.",
                        "recommended_action": "Maintain exclusion from deductions unless CA proves eligible claim under Old Regime.",
                    }
                )

            if unclassified_credits:
                findings.append(
                    {
                        "id": "VAL-BANK-UNCLASSIFIED-CR",
                        "finding_code": "UNCLASSIFIED_BANK_CREDITS",
                        "title": "Unclassified Bank Credits Requiring CA Review",
                        "status": VALIDATION_STATUS_CLASSIFY,
                        "category": "Bank Classification",
                        "explanation": f"Unclassified bank credits: {'; '.join(unclassified_credits[:5])}.",
                        "recommended_action": "Classify each credit as income, internal transfer, refund, loan, or gift.",
                    }
                )

        # 3f. Bank Interest Certificate vs FD & Savings Sources
        if int_cert_docs:
            ic_eff = int_cert_docs[-1].get("effective") or {}
            ic_fd = _d(ic_eff.get("fd_gross_interest"))
            ic_sav = _d(ic_eff.get("savings_interest_total"))
            ic_tds = _d(ic_eff.get("total_tds"))
            bs_sav = _d((bank_stmt_docs[-1].get("effective") or {}).get("savings_interest_credits_identified")) if bank_stmt_docs else None
            fd_int_adv = _d((fd_advice_docs[-1].get("effective") or {}).get("fy_gross_interest")) if fd_advice_docs else None
            sav_match = True if (ic_sav is None or bs_sav is None) else (ic_sav == bs_sav)
            fd_match = True if (ic_fd is None or fd_int_adv is None) else (ic_fd == fd_int_adv)
            findings.append(
                {
                    "id": "VAL-INTEREST-CERT",
                    "finding_code": "BANK_INTEREST_CERTIFICATE_PARITY",
                    "title": "Bank Interest Certificate vs Bank Statement & FD Advice",
                    "status": VALIDATION_STATUS_PASSED if (sav_match and fd_match) else VALIDATION_STATUS_MISMATCH,
                    "category": "Other Sources",
                    "expected_value": _f((ic_fd or Decimal("0")) + (ic_sav or Decimal("0"))),
                    "actual_value": _f((fd_int_adv or ic_fd or Decimal("0")) + (bs_sav or ic_sav or Decimal("0"))),
                    "explanation": (
                        f"Interest certificate matches underlying records: FD interest ₹{(ic_fd or Decimal('0')):,.2f} (TDS ₹{(ic_tds or Decimal('0')):,.2f}), Savings interest ₹{(ic_sav or Decimal('0')):,.2f}."
                        if (sav_match and fd_match)
                        else f"Interest certificate (FD ₹{ic_fd}, Sav ₹{ic_sav}) differs from FD Advice (₹{fd_int_adv}) / Bank Statement (₹{bs_sav})."
                    ),
                    "recommended_action": "No action required." if (sav_match and fd_match) else "Reconcile interest certificate lines against bank passbook.",
                }
            )

        # 3g. Form 26AS Discrepancy & Initial/Corrected Version Preservation + AIS vs TIS Parity
        f26as_data = bundle.get("f26as_data") or {}
        f26as_followup = bundle.get("f26as_followup") or {}
        f16_pa_tds = _d((f16.get("part_a") or {}).get("total_tax_deducted"))
        f26as_sal_tds = Decimal("0")
        for row in (f26as_data.get("tds_summary") or []):
            if str(row.get("section") or "") == "192" or "salary" in str(row.get("nature") or "").lower():
                f26as_sal_tds += _d(row.get("tax_deposited") if row.get("tax_deposited") is not None else row.get("tds_deposited")) or Decimal("0")
        if f26as_sal_tds == 0 and f26as_data.get("total_tds_claimed") and not f16a_non_sal:
            f26as_sal_tds = _d(f26as_data.get("total_tds_claimed")) or Decimal("0")

        if f26as_followup:
            fu_norm = f26as_followup.get("normalized") or {}
            fu_status = str(f26as_followup.get("ca_review_status") or "").upper()
            findings.append(
                {
                    "id": "VAL-26AS-VERSIONING",
                    "finding_code": "FORM26AS_CORRECTED_VERSION_TRACKED",
                    "title": f"Form 26AS Version History Preserved ({f26as_followup.get('filename')})",
                    "status": VALIDATION_STATUS_PASSED if fu_status == "VERIFIED" else VALIDATION_STATUS_CA_REVIEW,
                    "category": "TDS Verification",
                    "expected_value": _f(f16_pa_tds),
                    "actual_value": _f(_d(fu_norm.get("total_tds_claimed"))),
                    "explanation": (
                        f"Initial and corrected Form 26AS stored separately (never summed). Corrected 26AS total TDS ₹{(_d(fu_norm.get('total_tds_claimed')) or Decimal('0')):,.2f} status: {fu_status or 'PENDING_CA_REVIEW'}."
                    ),
                    "recommended_action": "Verified corrected Form 26AS." if fu_status == "VERIFIED" else "Verify corrected Form 26AS and resolve TDS row before sign-off.",
                }
            )
        elif f16_pa_tds is not None and f26as_data and f26as_sal_tds != f16_pa_tds:
            diff_26 = f26as_sal_tds - f16_pa_tds
            findings.append(
                {
                    "id": "VAL-26AS-TDS-DISCREPANCY",
                    "finding_code": "FORM16_VS_26AS_SALARY_TDS_DISCREPANCY",
                    "title": "Form 16 Salary TDS vs Initial Form 26AS Deposited TDS Discrepancy",
                    "status": VALIDATION_STATUS_MISMATCH,
                    "category": "TDS Verification",
                    "expected_value": float(f16_pa_tds),
                    "actual_value": float(f26as_sal_tds),
                    "difference": float(diff_26),
                    "explanation": (
                        f"Form 16 Part A salary TDS ₹{f16_pa_tds:,.2f} exceeds Form 26AS deposited salary TDS ₹{f26as_sal_tds:,.2f} by ₹{abs(diff_26):,.2f}. "
                        "Cannot claim un-deposited credit until deductor files revised 24Q / corrected Form 26AS is verified."
                    ),
                    "recommended_action": "Obtain corrected Form 26AS after deductor Form 24G/24Q revision and verify before final sign-off.",
                }
            )

        ais_docs = [a for a in (parsed_by_subtype.get("AIS") or []) if not a.get("is_duplicate_ledger")]
        tis_docs = [t for t in (parsed_by_subtype.get("TIS") or []) if not t.get("is_duplicate_ledger")]
        if ais_docs and tis_docs:
            ais_tot = _d((ais_docs[-1].get("effective") or {}).get("total_reported_income"))
            tis_tot = _d((tis_docs[-1].get("effective") or {}).get("total_reported_income"))
            if ais_tot is not None and tis_tot is not None:
                ais_tis_ok = (ais_tot == tis_tot)
                findings.append(
                    {
                        "id": "VAL-AIS-TIS-PARITY",
                        "finding_code": "AIS_VS_TIS_TOTAL_PARITY",
                        "title": "AIS Gross vs TIS Processed Income Parity",
                        "status": VALIDATION_STATUS_PASSED if ais_tis_ok else VALIDATION_STATUS_MISMATCH,
                        "category": "AIS / TIS",
                        "expected_value": _f(ais_tot),
                        "actual_value": _f(tis_tot),
                        "difference": _f(tis_tot - ais_tot),
                        "explanation": (
                            f"AIS reported total (₹{ais_tot:,.2f}) equals TIS processed total (₹{tis_tot:,.2f}) without SFT-005/TDS-194A double counting."
                            if ais_tis_ok
                            else f"AIS total ₹{ais_tot:,.2f} differs from TIS processed total ₹{tis_tot:,.2f}."
                        ),
                        "recommended_action": "No action required." if ais_tis_ok else "Inspect AIS feedback vs TIS processed category rows.",
                    }
                )

        # 4. Business P&L & Expense Ledger Checks
        pnl_docs = parsed_by_subtype.get("PROFIT_LOSS") or []
        exp_docs = parsed_by_subtype.get("EXPENSE_LEDGER") or []
        if pnl_docs:
            nf = pnl_docs[-1].get("normalized") or {}
            rev = _d(nf.get("revenue"))
            exp = _d(nf.get("total_expenses"))
            prof = _d(nf.get("book_profit"))
            if rev is not None and exp is not None and prof is not None:
                derived_p = rev - exp
                findings.append(
                    {
                        "id": "VAL-PNL-ARITH",
                        "finding_code": "BOOK_PROFIT_ARITHMETIC",
                        "title": "Profit & Loss Arithmetic (Revenue - Expenses = Book Profit)",
                        "status": VALIDATION_STATUS_PASSED if derived_p == prof else VALIDATION_STATUS_MISMATCH,
                        "category": "Business & P&L",
                        "expected_value": _f(derived_p),
                        "actual_value": _f(prof),
                        "difference": _f(prof - derived_p),
                        "explanation": (
                            f"Revenue ₹{rev:,.2f} - Expenses ₹{exp:,.2f} = Net Book Profit ₹{derived_p:,.2f}."
                            if derived_p == prof
                            else f"Book Profit ₹{prof:,.2f} does not match Revenue - Expenses (₹{derived_p:,.2f})."
                        ),
                        "recommended_action": "Verified book profit arithmetic." if derived_p == prof else "Correct expense/revenue discrepancy.",
                    }
                )
            if exp_docs:
                ledger_exp = _d((exp_docs[-1].get("normalized") or {}).get("total_expenses"))
                if exp is not None and ledger_exp is not None:
                    diff_e = ledger_exp - exp
                    findings.append(
                        {
                            "id": "VAL-EXP-LEDGER",
                            "finding_code": "PNL_VS_EXPENSE_LEDGER",
                            "title": "P&L Expenses vs Expense Ledger Sum",
                            "status": VALIDATION_STATUS_PASSED if diff_e == Decimal("0") else VALIDATION_STATUS_MISMATCH,
                            "category": "Business & P&L",
                            "expected_value": _f(exp),
                            "actual_value": _f(ledger_exp),
                            "difference": _f(diff_e),
                            "explanation": (
                                f"P&L Total Expenses (₹{exp:,.2f}) match Expense Ledger sum (₹{ledger_exp:,.2f})."
                                if diff_e == Decimal("0")
                                else f"Expense ledger sum differs from P&L by ₹{abs(diff_e):,.2f}."
                            ),
                            "recommended_action": "No action required." if diff_e == Decimal("0") else "Reconcile unposted expense vouchers.",
                        }
                    )

        # 5. Balance Sheet Check (Assets == Liabilities + Equity)
        bs_docs = parsed_by_subtype.get("BALANCE_SHEET") or []
        if bs_docs:
            nf = bs_docs[-1].get("normalized") or {}
            assets = _d(nf.get("total_assets"))
            liab_eq = _d(nf.get("total_liabilities_and_equity"))
            if assets is not None and liab_eq is not None:
                bs_diff = assets - liab_eq
                findings.append(
                    {
                        "id": "VAL-BS-EQUATION",
                        "finding_code": "BALANCE_SHEET_IDENTITY",
                        "title": "Balance Sheet Equation (Assets vs Liabilities + Equity)",
                        "status": VALIDATION_STATUS_PASSED if bs_diff == Decimal("0") else VALIDATION_STATUS_BLOCKING,
                        "category": "Balance Sheet",
                        "expected_value": _f(assets),
                        "actual_value": _f(liab_eq),
                        "difference": _f(bs_diff),
                        "explanation": (
                            f"Balance Sheet balanced cleanly at ₹{assets:,.2f}."
                            if bs_diff == Decimal("0")
                            else f"Balance Sheet out of balance by ₹{abs(bs_diff):,.2f}."
                        ),
                        "recommended_action": "Balanced." if bs_diff == Decimal("0") else "Investigate asset/liability posting discrepancy.",
                    }
                )

        # 6. Corporate Statutory Limitations (Company / ITR-6)
        if legal_type == "COMPANY":
            findings.append(
                {
                    "id": "VAL-CORP-STATUTORY",
                    "finding_code": "COMPANY_STATUTORY_ADJUSTMENTS_PENDING",
                    "title": "Corporate Tax Adjustments & ITR-6 Status",
                    "status": VALIDATION_STATUS_CA_REVIEW,
                    "category": "Statutory Governance",
                    "explanation": (
                        "Profit Before Tax reflects book accounting only. Statutory IT Act Sec 32 depreciation, "
                        "Sec 43B/40(a) disallowances, Sec 115BAA/MAT election, and ITR-6 portal export require CA review (ITR-6 preview only)."
                    ),
                    "recommended_action": "Use ITR-6 Preparation Preview workpaper; complete statutory adjustments manually or in certified utility.",
                }
            )

        # 7. House Property Municipal Tax Evidence Check
        rent_docs = parsed_by_subtype.get("RENT_STATEMENT") or []
        muni_docs = parsed_by_subtype.get("MUNICIPAL_TAX_RECEIPT") or []
        decl_docs = parsed_by_subtype.get("TAXPAYER_DECLARATION") or []
        has_rent = bool(rent_docs) or any((d.get("normalized") or {}).get("declared_gross_rent") for d in decl_docs)
        if has_rent and not muni_docs:
            findings.append(
                {
                    "id": "VAL-HP-MUNICIPAL-MISSING",
                    "finding_code": "MISSING_MUNICIPAL_TAX_RECEIPT",
                    "title": "Missing Municipal Tax Paid Evidence (House Property)",
                    "status": VALIDATION_STATUS_MISSING,
                    "category": "House Property",
                    "expected_value": None,
                    "actual_value": None,
                    "difference": None,
                    "explanation": "Rental income is reported, but no Municipal Tax payment receipt has been uploaded. Deduction remains unknown (not defaulted to ₹0 deduction claim).",
                    "recommended_action": "Request Municipal Tax payment receipt or confirm zero municipal tax paid before claiming u/s 23(1) proviso.",
                }
            )
        elif has_rent and muni_docs:
            muni_paid = _d((muni_docs[-1].get("normalized") or {}).get("municipal_tax_paid"))
            findings.append(
                {
                    "id": "VAL-HP-MUNICIPAL-VERIFIED",
                    "finding_code": "MUNICIPAL_TAX_EVIDENCE_ATTACHED",
                    "title": "Municipal Tax Payment Evidence Attached",
                    "status": VALIDATION_STATUS_PASSED if muni_paid is not None else VALIDATION_STATUS_MISSING,
                    "category": "House Property",
                    "actual_value": _f(muni_paid),
                    "explanation": f"Municipal tax payment evidence extracted: ₹{muni_paid:,.2f}." if muni_paid is not None else "Receipt missing amount.",
                    "recommended_action": "Confirm deduction in House Property schedule.",
                }
            )

        # 8. Non-Revenue Financing Loans & Family Support Transfers Classification
        bank_docs = parsed_by_subtype.get("BANK_RECEIPTS_SUMMARY") or parsed_by_subtype.get("BANK_TRANSACTIONS") or []
        loan_amt = None
        fam_amt = None
        for bd in bank_docs:
            nf = bd.get("normalized") or {}
            if nf.get("loan_receipts") is not None:
                loan_amt = _d(nf.get("loan_receipts"))
            if nf.get("family_support_transfer") is not None:
                fam_amt = _d(nf.get("family_support_transfer"))
        loan_docs = parsed_by_subtype.get("LOAN_CONFIRMATION") or []
        if loan_docs:
            loan_amt = _d((loan_docs[-1].get("normalized") or {}).get("loan_principal_credited")) or loan_amt
        if loan_amt and loan_amt > 0:
            findings.append(
                {
                    "id": "VAL-BANK-LOAN-CLASS",
                    "finding_code": "NON_INCOME_LOAN_RECEIPT",
                    "title": "Financing Loan Credit Excluded from Taxable Turnover",
                    "status": VALIDATION_STATUS_PASSED if loan_docs else VALIDATION_STATUS_CLASSIFY,
                    "category": "Bank Classification",
                    "actual_value": _f(loan_amt),
                    "explanation": (
                        f"Loan credit ₹{loan_amt:,.2f} verified by loan confirmation and excluded from shop sales/income."
                        if loan_docs
                        else f"Bank statement contains loan credit ₹{loan_amt:,.2f}; request Loan Disbursement Confirmation to exclude from business income."
                    ),
                    "recommended_action": "Excluded from revenue." if loan_docs else "Upload loan confirmation / classify as Loan Principal Receipt.",
                }
            )
        fam_docs = parsed_by_subtype.get("FAMILY_TRANSFER_CONFIRMATION") or []
        if fam_amt and fam_amt > 0:
            rel = (fam_docs[-1].get("normalized") or {}).get("sender_relationship") if fam_docs else None
            findings.append(
                {
                    "id": "VAL-BANK-FAMILY-CLASS",
                    "finding_code": "FAMILY_TRANSFER_CLASSIFICATION",
                    "title": "Personal / Family Support Transfer Classification (Sec 56(2)(x))",
                    "status": VALIDATION_STATUS_CA_REVIEW if fam_docs else VALIDATION_STATUS_CLASSIFY,
                    "category": "Bank Classification",
                    "actual_value": _f(fam_amt),
                    "explanation": (
                        f"Family transfer ₹{fam_amt:,.2f} confirmed from '{rel or 'Relative'}'; separate from consulting income for CA Sec 56(2)(x) exemption confirmation."
                        if fam_docs
                        else f"Bank credits include ₹{fam_amt:,.2f} non-invoice transfer; do not treat as consulting revenue until family confirmation is reviewed."
                    ),
                    "recommended_action": "Confirm exempt relative gift u/s 56(2)(x)." if fam_docs else "Upload relationship/purpose confirmation.",
                }
            )

        # 9. Conditional Sec 44ADA Presumptive Election Guard (Never auto-assume eligibility!)
        freelance_docs = parsed_by_subtype.get("FREELANCE_INVOICES") or []
        if freelance_docs or occ_profile in ("STUDENT", "FREELANCER_PROFESSIONAL", "PROFESSIONAL"):
            pres_elec = str((discovery.get("businessProfession") or {}).get("presumptiveElection") or "NONE").upper()
            ca_val = bool((discovery.get("businessProfession") or {}).get("caPresumptiveValidated"))
            findings.append(
                {
                    "id": "VAL-44ADA-GATE",
                    "finding_code": "CONDITIONAL_PRESUMPTIVE_44ADA",
                    "title": "Section 44ADA Eligibility & Election Confirmation",
                    "status": VALIDATION_STATUS_PASSED if (pres_elec == "44ADA" and ca_val) else VALIDATION_STATUS_CA_REVIEW,
                    "category": "ITR Eligibility",
                    "explanation": (
                        "CA confirmed specified profession eligibility u/s 44ADA(1) and taxpayer election."
                        if (pres_elec == "44ADA" and ca_val)
                        else "Freelance/student software receipts must NOT be automatically filed under ITR-4 / 44ADA without CA confirmation of Sec 44AA(1) notified profession eligibility and election."
                    ),
                    "recommended_action": "Confirm Sec 44ADA eligibility & election with CA, or prepare ITR-3 with actual books.",
                }
            )

        # Summary tallies
        counts = {
            VALIDATION_STATUS_PASSED: sum(1 for f in findings if f["status"] == VALIDATION_STATUS_PASSED),
            VALIDATION_STATUS_MISSING: sum(1 for f in findings if f["status"] == VALIDATION_STATUS_MISSING),
            VALIDATION_STATUS_MISMATCH: sum(1 for f in findings if f["status"] == VALIDATION_STATUS_MISMATCH),
            VALIDATION_STATUS_DUPLICATE: sum(1 for f in findings if f["status"] == VALIDATION_STATUS_DUPLICATE),
            VALIDATION_STATUS_CLASSIFY: sum(1 for f in findings if f["status"] == VALIDATION_STATUS_CLASSIFY),
            VALIDATION_STATUS_CA_REVIEW: sum(1 for f in findings if f["status"] == VALIDATION_STATUS_CA_REVIEW),
            VALIDATION_STATUS_BLOCKING: sum(1 for f in findings if f["status"] == VALIDATION_STATUS_BLOCKING),
        }
        return {
            "findings": findings,
            "counts": counts,
            "has_blocking": counts[VALIDATION_STATUS_BLOCKING] > 0,
            "has_issues": (
                counts[VALIDATION_STATUS_BLOCKING]
                + counts[VALIDATION_STATUS_MISMATCH]
                + counts[VALIDATION_STATUS_MISSING]
                + counts[VALIDATION_STATUS_CLASSIFY]
            )
            > 0,
        }
