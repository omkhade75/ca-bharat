"""
Phase 04 — Financial Validation, Reconciliation, Tax Computation & Persistent Stage Artifacts Acceptance Suite
Zero-LLM, zero qa_expected usage, strict Decimal & Sec 288B verification,
including mutation testing under identical filenames and automatic approval invalidation.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
import pytest

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))
from auth_helper import authenticate_test_client

from app.main import app
from app.db.session import SessionLocal
from app.db.models import DBGeneratedArtifact, DBTaxComputation, DBUploadedDocument
from app.engine.tax_calculator import TaxCalculator
from app.models.tax_models import IncomeHeadDetails, DeductionsDetail
from app.services.financial_validator import (
    FinancialValidationEngine,
    VALIDATION_STATUS_DUPLICATE,
    VALIDATION_STATUS_MISMATCH,
    VALIDATION_STATUS_MISSING,
    VALIDATION_STATUS_PASSED,
    VALIDATION_STATUS_CLASSIFY,
)


client_http = TestClient(app)

GOV_EMP_DIR = Path(__file__).resolve().parents[1] / "sample_data" / "government_employee_20l"


def _build_pdf_from_lines(lines: list[str]) -> bytes:
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 44
    for line in lines:
        page.insert_text((40, y), line, fontsize=10)
        y += 16
        if y > 790:
            page = doc.new_page(width=595, height=842)
            y = 44
    raw = doc.tobytes()
    doc.close()
    return raw


def _upload_file(headers: dict, client_id: str, case_id: str, category: str, path: Path, ay: str = "AY 2026-27") -> dict:
    with open(path, "rb") as f:
        res = client_http.post(
            "/api/documents/upload",
            data={"client_id": client_id, "case_id": case_id, "category": category, "assessment_year": ay},
            files={"file": (path.name, f, "application/pdf")},
            headers=headers,
        )
    assert res.status_code == 200, f"Upload failed for {path.name}: {res.text}"
    return res.json()


def test_phase4_gov_emp_initial_discrepancy_followup_and_ay2627_tax_flow():
    """
    Full Phase 04 Acceptance Flow on synthetic Government Employee 20L pack (zero qa_expected usage):
    1. Upload ONLY initial documents (10 core docs + 12 payslips)
    2. Extract & reconcile -> Verify 2,000 salary TDS discrepancy blocks sign-off & keeps portal-safe 190,400
    3. Upload follow_up/04_Form_26AS_Corrected.pdf -> Preserve Initial & Corrected history separately
    4. Verify documents & resolve row-tds-192 -> Total TDS becomes 198,400
    5. Compute AY 2026-27 New Regime Tax:
       - Taxable income: 1,989,000
       - Tax before cess: 197,800; Cess: 7,912; Exact: 205,712; Sec 288B rounded: 205,710
       - Corrected TDS: 198,400; Remaining base tax payable: 7,310
       - Sec 234A/234B/234C/234F interest & fees explicitly unresolved (not final portal balance)
    6. Persist 04_validation, 05_reconciliation, 06_tax_computation, 02_extracted_json, 03_extracted_excel
    7. CA sign-off followed by subsequent row change / field edit MUST invalidate prior approval & lock
    """
    if not (GOV_EMP_DIR / "upload_first").exists():
        pytest.skip("Synthetic Government Employee 20L fixture directory not found")

    headers = authenticate_test_client(client_http)
    client_id = "cli-phase4-gov-emp"
    case_id = "case-phase4-gov-ay2627"
    pan = "ZZZPK0000Z"

    c_res = client_http.post(
        "/api/clients",
        json={
            "id": client_id,
            "pan": pan,
            "name": "Vikram Kulkarni",
            "assessment_year": "2026-27",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "category": "Individual - Salaried",
            "recommended_itr": "ITR-1 (Sahaj)",
            "email": "vikram.kulkarni@example.invalid",
            "mobile": "+91 90000 00000",
            "is_synthetic_demo": True,
        },
        headers=headers,
    )
    assert c_res.status_code == 200, c_res.text

    upload_dir = GOV_EMP_DIR / "upload_first"
    core_uploads = [
        ("FORM_16", upload_dir / "01_Form_16_Part_A.pdf"),
        ("FORM_16", upload_dir / "02_Form_16_Part_B.pdf"),
        ("OTHER_PROOF", upload_dir / "03_Form_16A_Bank_Interest_Q4.pdf"),
        ("FORM_26AS", upload_dir / "04_Form_26AS_Initial.pdf"),
        ("AIS", upload_dir / "05_AIS.pdf"),
        ("TIS", upload_dir / "06_TIS.pdf"),
        ("BANK_STATEMENT", upload_dir / "07_Bank_Statement_Full_Year.pdf"),
        ("INVESTMENT_PROOF", upload_dir / "08_Bank_Interest_Certificate.pdf"),
        ("INVESTMENT_PROOF", upload_dir / "09_Fixed_Deposit_Advice.pdf"),
        ("OTHER_PROOF", upload_dir / "10_GPF_Contribution_Statement.pdf"),
    ]
    uploaded_initial_ids = []
    for cat, p in core_uploads:
        rec = _upload_file(headers, client_id, case_id, cat, p)
        uploaded_initial_ids.append(rec["id"])

    slip_files = sorted((upload_dir / "salary_slips").glob("*.pdf"))
    assert len(slip_files) == 12
    for sf in slip_files:
        rec = _upload_file(headers, client_id, case_id, "SALARY_SLIP", sf)
        uploaded_initial_ids.append(rec["id"])

    ext_res = client_http.post(
        "/api/documents/extract-all",
        json={"client_id": client_id, "case_id": case_id},
        headers=headers,
    )
    assert ext_res.status_code == 200, ext_res.text

    # Run Initial Reconciliation & Computation
    rec_res = client_http.post(
        f"/api/reconcile/client/{client_id}/run",
        json={"case_id": case_id, "assessment_year": "2026-27"},
        headers=headers,
    )
    assert rec_res.status_code == 200, rec_res.text
    m_init = rec_res.json()
    rows_init = {r["id"]: r for r in m_init["rows"]}

    assert m_init["all_reconciled"] is False
    assert rows_init["row-salary-gross"]["match_status"] == "MATCHED"
    assert rows_init["row-salary-gross"]["resolved_value"] == 2000000.0
    assert rows_init["row-salary-net-bank"]["match_status"] == "MATCHED"
    assert rows_init["row-salary-net-bank"]["resolved_value"] == 1661100.0
    assert rows_init["row-fd-interest"]["match_status"] == "MATCHED"
    assert rows_init["row-fd-interest"]["resolved_value"] == 60000.0
    assert rows_init["row-ais-savings-interest"]["match_status"] == "MATCHED"
    assert rows_init["row-ais-savings-interest"]["resolved_value"] == 4000.0
    assert rows_init["row-tds-194a"]["match_status"] == "MATCHED"
    assert rows_init["row-tds-194a"]["resolved_value"] == 6000.0
    assert rows_init["row-nonincome-fd-principal"]["match_status"] == "MATCHED"
    assert rows_init["row-nonincome-fd-principal"]["resolved_value"] == 0.0
    assert rows_init["row-ais-vs-tis"]["match_status"] == "MATCHED"
    assert rows_init["row-ais-vs-tis"]["resolved_value"] == 2064000.0

    # CRITICAL ACCEPTANCE: Detect 2,000 Salary TDS discrepancy BEFORE accepting final credit!
    tds192_init = rows_init["row-tds-192"]
    assert tds192_init["match_status"] == "MISMATCH_VARIANCE"
    assert tds192_init["form_16_value"] == 192400.0
    assert tds192_init["form_26as_value"] == 190400.0
    assert tds192_init["variance"] == 2000.0
    assert tds192_init["is_resolved"] is False
    assert tds192_init["resolved_value"] == 190400.0

    calc_init = client_http.post(
        f"/api/calculate/client/{client_id}/tax",
        json={"case_id": case_id, "assessment_year": "2026-27"},
        headers=headers,
    )
    assert calc_init.status_code == 200, calc_init.text
    c_init_json = calc_init.json()
    assert c_init_json["validation_status"] != "READY"
    assert c_init_json["taxes_paid"]["tds_tcs_credit"] == 196400.0  # Safe 190,400 + 6,000 ONLY!
    fv_init = {f["id"]: f for f in c_init_json["financial_validation"]["findings"]}
    assert fv_init["VAL-26AS-TDS-DISCREPANCY"]["status"] == VALIDATION_STATUS_MISMATCH
    assert fv_init["VAL-F16B-ARITH"]["status"] == VALIDATION_STATUS_PASSED
    assert fv_init["VAL-F16A-QUARTERLY"]["status"] == VALIDATION_STATUS_PASSED
    assert fv_init["VAL-SLIPS-VS-FORM16"]["status"] == VALIDATION_STATUS_PASSED
    assert fv_init["VAL-GPF-PARITY"]["status"] == VALIDATION_STATUS_PASSED
    assert fv_init["VAL-BANK-ARITHMETIC"]["status"] == VALIDATION_STATUS_PASSED
    assert fv_init["VAL-DUP-TXNS"]["status"] == VALIDATION_STATUS_PASSED
    assert fv_init["VAL-BANK-FD-PRINCIPAL"]["status"] == VALIDATION_STATUS_PASSED
    assert fv_init["VAL-BANK-PERSONAL-EXP"]["status"] == VALIDATION_STATUS_PASSED

    # CA Sign-off MUST be rejected while discrepancy exists
    blocked_sign = client_http.post(
        f"/api/calculate/client/{client_id}/sign-off",
        json={"case_id": case_id, "chosen_regime": "NEW_REGIME_115BAC", "verification_notes": "Attempt early sign-off"},
        headers=headers,
    )
    assert blocked_sign.status_code == 400

    # Upload Follow-up Corrected Form 26AS & extract it
    corr_rec = _upload_file(headers, client_id, case_id, "FORM_26AS", GOV_EMP_DIR / "follow_up" / "04_Form_26AS_Corrected.pdf")
    corr_doc_id = corr_rec["id"]
    ext_corr = client_http.post(f"/api/documents/{corr_doc_id}/extract", headers=headers)
    assert ext_corr.status_code == 200

    # Before CA verifies Corrected Form 26AS, initial discrepancy history MUST remain visible and unresolved!
    rec_pre_ver = client_http.post(
        f"/api/reconcile/client/{client_id}/run",
        json={"case_id": case_id, "assessment_year": "2026-27"},
        headers=headers,
    )
    assert rec_pre_ver.status_code == 200
    pre_ver_tds = next(r for r in rec_pre_ver.json()["rows"] if r["id"] == "row-tds-192")
    assert pre_ver_tds["is_resolved"] is False
    assert pre_ver_tds["followup_evidence_value"] == 192400.0
    assert pre_ver_tds["original_extracted_values"]["form_26as_original"] == 190400.0
    assert pre_ver_tds["original_extracted_values"]["corrected_26as_followup"] == 192400.0

    # CA reviews & verifies all uploaded docs (including Corrected Form 26AS) & accepts corrected source
    for did in uploaded_initial_ids + [corr_doc_id]:
        st_res = client_http.patch(
            f"/api/documents/{did}/status",
            json={"ca_review_status": "VERIFIED", "review_notes": "Verified original document & statutory figures."},
            headers=headers,
        )
        assert st_res.status_code == 200, st_res.text

    # Re-run reconciliation & verify both Initial (in DB) and Corrected 26AS remain preserved separately
    rec_final = client_http.post(
        f"/api/reconcile/client/{client_id}/run",
        json={"case_id": case_id, "assessment_year": "2026-27"},
        headers=headers,
    )
    assert rec_final.status_code == 200
    m_final = rec_final.json()
    rows_final = {r["id"]: r for r in m_final["rows"]}
    assert rows_final["row-tds-192"]["match_status"] == "MATCHED"
    assert rows_final["row-tds-192"]["resolved_value"] == 192400.0
    assert rows_final["row-tds-192"]["is_resolved"] is True
    assert m_final["all_reconciled"] is True

    # Confirm both Initial and Corrected 26AS documents exist separately in SQLite (never overwritten or summed)
    with SessionLocal() as db:
        docs_26as = (
            db.query(DBUploadedDocument)
            .filter(DBUploadedDocument.client_id == client_id, DBUploadedDocument.category == "FORM_26AS")
            .all()
        )
        assert len(docs_26as) == 2

    # Compute Final AY 2026-27 Tax Liability & Verify Statutory Accuracy
    calc_final = client_http.post(
        f"/api/calculate/client/{client_id}/tax",
        json={"case_id": case_id, "assessment_year": "2026-27"},
        headers=headers,
    )
    assert calc_final.status_code == 200, calc_final.text
    c_fin = calc_final.json()
    assert c_fin["validation_status"] == "READY"
    assert c_fin["income_summary"]["gross_total_income"] == 2064000.0
    assert c_fin["income_summary"]["income_salaries"] == 2000000.0
    assert c_fin["income_summary"]["fd_interest"] == 60000.0
    assert c_fin["income_summary"]["savings_interest"] == 4000.0
    assert c_fin["classified_non_revenue_items"]["fd_principal_transfer_non_income"] == 800000.0

    nr = c_fin["new_regime"]
    assert nr["total_deductions"] == 75000.0
    assert nr["total_taxable_income"] == 1989000.0
    assert nr["basic_tax"] == 197800.0
    assert nr["health_and_education_cess"] == 7912.0
    assert nr["tax_before_rounding"] == 205712.0
    assert nr["rounded_base_tax_liability"] == 205710.0
    assert nr["total_prepaid_tax"] == 198400.0
    assert nr["tax_due_amount"] == 7310.0
    assert nr["base_tax_payable_before_interest_fees"] == 7310.0
    assert nr["statutory_version_id"] == "1961_AY2026_27"
    assert nr["interest_fee_status"] == "UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS"
    assert "234A" in nr["unresolved_adjustments_note"]
    assert "234B" in nr["unresolved_adjustments_note"]
    assert "234C" in nr["unresolved_adjustments_note"]
    assert "234F" in nr["unresolved_adjustments_note"]

    # Check Phase 04 Stage Artifacts persisted in SQLite & on disk across 04_validation, 05_reconciliation, 06_tax_computation
    with SessionLocal() as db:
        artifacts = (
            db.query(DBGeneratedArtifact)
            .filter(
                DBGeneratedArtifact.client_id == client_id,
                DBGeneratedArtifact.case_id == case_id,
                DBGeneratedArtifact.is_latest == True,  # noqa: E712
            )
            .all()
        )
        by_type = {a.artifact_type: a for a in artifacts}
        for req_type, stage_dir in (
            ("VALIDATION_REPORT_JSON", "04_validation"),
            ("RECONCILIATION_MATRIX_JSON", "05_reconciliation"),
            ("TAX_COMPUTATION_JSON", "06_tax_computation"),
            ("CONSOLIDATED_CUSTOMER_JSON", "02_extracted_json"),
            ("CONSOLIDATED_WORKPAPER_EXCEL", "03_extracted_excel"),
        ):
            assert req_type in by_type, f"Missing persisted stage artifact {req_type}"
            art = by_type[req_type]
            assert art.stage_folder == stage_dir
            assert os.path.exists(art.storage_path)

        tax_disk = json.loads(Path(by_type["TAX_COMPUTATION_JSON"].storage_path).read_text(encoding="utf-8"))
        assert tax_disk["tax_computation"]["new_regime"]["rounded_base_tax_liability"] == 205710.0
        assert tax_disk["tax_computation"]["new_regime"]["tax_due_amount"] == 7310.0

    # CA Sign-off succeeds once verified & reconciled; then subsequent change MUST invalidate approval!
    sign_ok = client_http.post(
        f"/api/calculate/client/{client_id}/sign-off",
        json={"case_id": case_id, "chosen_regime": "NEW_REGIME_115BAC", "verification_notes": "Verified corrected 26AS & base liability 7,310."},
        headers=headers,
    )
    assert sign_ok.status_code == 200, sign_ok.text
    assert sign_ok.json()["status"] == "APPROVED"
    calc_approved = client_http.get(f"/api/calculate/client/{client_id}?case_id={case_id}", headers=headers)
    assert calc_approved.status_code == 200
    assert calc_approved.json()["ca_sign_off_status"] == "CA_APPROVED"

    # Now CA rejects an item or applies correction -> MUST invalidate prior CA approval automatically!
    rej_res = client_http.patch(
        f"/api/reconcile/client/{client_id}/rows/row-fd-interest",
        json={
            "action": "REJECT_UNSUPPORTED",
            "ca_notes": "Testing approval invalidation and unsupported exclusion.",
            "case_id": case_id,
        },
        headers=headers,
    )
    assert rej_res.status_code == 200, rej_res.text
    after_edit = client_http.get(f"/api/calculate/client/{client_id}?case_id={case_id}", headers=headers)
    assert after_edit.status_code == 200
    assert after_edit.json()["ca_sign_off_status"] != "CA_APPROVED"


def test_phase4_mutated_amounts_identical_filenames_and_bank_integrity():
    """
    Tests identical filenames with mutated financial amounts + deliberate bank running balance break & duplicate txn,
    proving deterministic parsing & validation (zero hardcoded or filename-cached answers).
    """
    headers = authenticate_test_client(client_http)
    client_id = "cli-phase4-mutated"
    case_id = "case-phase4-mutated"
    pan = "MUTPK1234M"

    client_http.post(
        "/api/clients",
        json={
            "id": client_id,
            "pan": pan,
            "name": "Meera Nair",
            "assessment_year": "2026-27",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "category": "Individual - Salaried",
            "recommended_itr": "ITR-1 (Sahaj)",
            "email": "meera@example.invalid",
            "mobile": "+91 91111 22222",
            "is_synthetic_demo": True,
        },
        headers=headers,
    )

    # Identical filenames "01_Form_16_Part_A.pdf", "04_Form_26AS_Initial.pdf" with completely different mutated amounts
    f16_bytes = _build_pdf_from_lines([
        "FORM NO. 16 - PART A & PART B",
        "Name of Employer: Deccan Municipal Authority",
        "TAN of Deductor: MUMS01234B",
        f"PAN of Employee: {pan}",
        "Assessment Year: 2026-27",
        "Total tax deducted at source: Rs. 1,15,000.00",
        "Total tax deposited: Rs. 1,15,000.00",
        "Salary as per provisions contained in sec 17(1): Rs. 16,50,000.00",
        "Standard deduction under sec 16(ia): Rs. 75,000.00",
    ])
    f26_bytes = _build_pdf_from_lines([
        "TRACES FORM 26AS",
        f"Assessee PAN: {pan}",
        "Name of Assessee: Meera Nair",
        "Financial Year: 2025-26",
        "Assessment Year: 2026-27",
        "Deductor : Deccan Municipal Authority | TAN : MUMS01234B",
        "Total Amount Credited : Rs. 16,50,000.00 | Total Tax Deducted : Rs. 1,10,000.00 | Total Tax Deposited : Rs. 1,10,000.00",
    ])

    for fname, cat, raw_b in (
        ("01_Form_16_Part_A.pdf", "FORM_16", f16_bytes),
        ("04_Form_26AS_Initial.pdf", "FORM_26AS", f26_bytes),
    ):
        r_up = client_http.post(
            "/api/documents/upload",
            data={"client_id": client_id, "case_id": case_id, "category": cat, "assessment_year": "AY 2026-27"},
            files={"file": (fname, raw_b, "application/pdf")},
            headers=headers,
        )
        assert r_up.status_code == 200

    client_http.post("/api/documents/extract-all", json={"client_id": client_id, "case_id": case_id}, headers=headers)
    r_rec = client_http.post(
        f"/api/reconcile/client/{client_id}/run",
        json={"case_id": case_id, "assessment_year": "2026-27"},
        headers=headers,
    )
    assert r_rec.status_code == 200
    rows = {r["id"]: r for r in r_rec.json()["rows"]}
    assert rows["row-salary-gross"]["resolved_value"] == 1650000.0
    assert rows["row-tds-192"]["variance"] == 5000.0  # Mutated 115,000 vs 110,000, NOT 2,000!
    assert rows["row-tds-192"]["resolved_value"] == 110000.0

    # Unit check on FinancialValidationEngine: duplicate bank transaction + running balance break + partial slips
    synthetic_bundle = {
        "source_documents": [{"id": "d1", "filename": "bank.pdf", "identity_metadata": {"assessment_year": "2026-27"}}],
        "duplicate_ledger_pairs": [],
        "duplicate_sha_docs": [],
        "parsed_by_subtype": {
            "SALARY_SLIP": [
                {
                    "id": "s1",
                    "filename": "slip1.pdf",
                    "effective": {
                        "pay_month": "Apr 2025",
                        "earnings": {"basic_pay": 100000.0, "dearness_allowance": 0.0, "hra": 0.0, "other_taxable_allowance": 0.0, "gross_earnings": 100000.0},
                        "deductions": {"gpf_subscription": 10000.0, "income_tax_tds": 5000.0, "professional_tax": 200.0, "other_deductions": 0.0, "total_deductions": 15200.0},
                        "gross_salary": 100000.0,
                        "tds_deducted": 5000.0,
                        "gpf_subscription": 10000.0,
                        "professional_tax": 200.0,
                        "net_pay_credited": 84800.0,
                    },
                }
            ],
            "BANK_STATEMENT": [
                {
                    "id": "b1",
                    "filename": "bank.pdf",
                    "effective": {
                        "opening_balance": 10000.0,
                        "closing_balance": 14000.0,
                        "total_credits": 4000.0,
                        "total_debits": 1000.0,
                        "non_income_fd_principal_transfers": 0.0,
                        "transactions": [
                            {"row_number": 1, "date": "2025-05-01", "narration": "ATM Cash Deposit", "reference": "REF1", "credit": 2000.0, "debit": None, "balance": 12000.0},
                            {"row_number": 2, "date": "2025-05-01", "narration": "ATM Cash Deposit", "reference": "REF1", "credit": 2000.0, "debit": None, "balance": 13500.0},  # Dup + bad balance!
                            {"row_number": 3, "date": "2025-05-02", "narration": "Grocery Card", "reference": "REF2", "credit": None, "debit": 1000.0, "balance": 12500.0},
                        ],
                    },
                }
            ],
        },
        "f16_data": {},
        "f16a_data": [],
        "f26as_data": {},
    }
    fv = FinancialValidationEngine.validate_case(
        client_profile={"name": "Meera Nair", "pan": pan, "legal_type": "INDIVIDUAL", "is_synthetic_demo": True},
        assessment_year="2026-27",
        bundle=synthetic_bundle,
    )
    f_map = {f["id"]: f for f in fv["findings"]}
    assert f_map["VAL-SLIPS-COMPLETENESS"]["status"] == VALIDATION_STATUS_MISSING
    assert f_map["VAL-BANK-ARITHMETIC"]["status"] == VALIDATION_STATUS_MISMATCH
    assert f_map["VAL-DUP-TXNS"]["status"] == VALIDATION_STATUS_DUPLICATE
    assert f_map["VAL-BANK-UNCLASSIFIED-CR"]["status"] == VALIDATION_STATUS_CLASSIFY


def test_phase4_tax_calculator_sec288b_exact_breakdown():
    """Direct statutory verification for AY 2026-27 New Regime 20L Gov Emp taxable 1,989,000."""
    inc = IncomeHeadDetails(
        income_salaries=2000000.0,
        fd_interest=60000.0,
        savings_interest=4000.0,
        total_other_sources=64000.0,
        gross_total_income=2064000.0,
    )
    res = TaxCalculator.compute_new_regime(
        income=inc,
        prepaid_tax=198400.0,
        advance_tax=0.0,
        assessment_year="2026-27",
    )
    assert res.total_taxable_income == 1989000.0
    assert res.basic_tax == 197800.0
    assert res.health_and_education_cess == 7912.0
    assert res.tax_before_rounding == 205712.0
    assert res.rounded_base_tax_liability == 205710.0
    assert res.total_prepaid_tax == 198400.0
    assert res.tax_due_amount == 7310.0
    assert res.base_tax_payable_before_interest_fees == 7310.0
    assert len(res.slab_trace) == 5
