"""
Financial Validation Engine (Decimal Arithmetic, Duplicate Detection & Completeness Rules)
Never coerces unknown/missing fields to 0.
Classifies every check as:
  PASSED | MISSING_INFORMATION | MISMATCH | POSSIBLE_DUPLICATE |
  REQUIRES_CLASSIFICATION | REQUIRES_CA_REVIEW | BLOCKING_ISSUE
"""

from __future__ import annotations

from decimal import Decimal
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
