"""
Phase 05 — Official ITR-1 Preparation, Dual-Representation Mapping & Filled Form Output Tests
Verifies:
1. Official AY 2026-27 CBDT JSON schema, Validation Rules PDF & Schema Change Doc checksums + Gazette PDF HTTP 403 blocker
2. Statutory Rule 12 ITR-1 eligibility logic (vs ITR-2/ITR-3/ITR-4)
3. Complete 542-node resolved Official ITR-1 field inventory across all 28 sections/schedules
4. Dual-representation strict null handling (`ITR_1_Preparation.json` vs `official_filing_json`), Sec 115BAC 80C gating, TDS1+TDS2 mapping (`192,400 + 6,000 = 198,400`), OthersInc (`IFD 60,000 + SAV 4,000`)
5. Filled `ITR_1_Prepared.pdf` page-by-page watermark (`DEMO DATA — NOT FOR FILING`), blank unknown cells, review summary, and `ITR_1_Filing_Worksheet.xlsx` parity
6. Full Draft-04 compliance pass on a complete non-synthetic eligible AY 2026-27 ITR-1 taxpayer + synthetic export block.
"""

from __future__ import annotations

import io
import json
import os
import sys
import uuid
from pathlib import Path
import fitz
import openpyxl
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))
from auth_helper import authenticate_test_client

from app.main import app
from app.db.session import SessionLocal
from app.db.models import DBGeneratedArtifact
from app.engine.itr_selector import ITRSelectionEngine
from app.services.official_schema_validator import OfficialCBDTPayloadBuilder, OfficialSchemaValidator


client_http = TestClient(app)
GOV_EMP_DIR = Path(__file__).resolve().parents[1] / "sample_data" / "government_employee_20l"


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


def test_phase5_official_resources_inventory_and_eligibility():
    """Tasks 1, 2, 3: Official resource SHA-256 verification, Rule 12 eligibility, & complete 28-section ITR-1 inventory."""
    headers = authenticate_test_client(client_http)

    # Task 1: Official schemas endpoint + local Validation Rules PDF & Schema Change Doc checksums + Gazette blocker
    sch_res = client_http.get("/api/filing/schemas?assessment_year=2026-27", headers=headers)
    assert sch_res.status_code == 200, sch_res.text
    sch_body = sch_res.json()
    itr1_meta = next(s for s in sch_body["schemas"] if s["itr_form"] == "ITR-1")
    assert itr1_meta["supported_for_validation"] is True
    assert itr1_meta["checksum_verified"] is True
    assert itr1_meta["validation_rules_checksum_verified"] is True
    assert itr1_meta["schema_change_doc_checksum_verified"] is True
    assert itr1_meta["notified_form_pdf_status"] == "BLOCKED_HTTP_403_ACCESS_DENIED"
    assert "45/2026" in (itr1_meta["notified_form_pdf_blocker"] or "")
    # Unsupported forms remain explicitly unsupported
    unsupported_forms = {u["itr_form"] for u in sch_body["published_unsupported_forms"]}
    assert {"ITR-5", "ITR-6", "ITR-7"}.issubset(unsupported_forms)

    # Task 2: Statutory Rule 12 eligibility rules (never occupation alone)
    elig_ok = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="RESIDENT",
        incomes={"salary": 2000000.0, "other_sources": 64000.0, "house_property_count": 0},
        disclosures={},
        assessment_year="2026-27",
    )
    assert elig_ok.form_code == "ITR-1"
    elig_rnor = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="RESIDENT_NOT_ORDINARILY_RESIDENT",
        incomes={"salary": 2000000.0, "other_sources": 64000.0},
        disclosures={},
        assessment_year="2026-27",
    )
    assert elig_rnor.form_code == "ITR-2"
    elig_over50 = ITRSelectionEngine.evaluate(
        entity_type="INDIVIDUAL",
        residential_status="RESIDENT",
        incomes={"salary": 5200000.0},
        disclosures={},
        assessment_year="2026-27",
    )
    assert elig_over50.form_code == "ITR-2"

    # Task 3: Complete official ITR-1 field inventory (all 28 top sections, >500 schema paths)
    inv_res = client_http.get("/api/filing/itr1-inventory?assessment_year=2026-27", headers=headers)
    assert inv_res.status_code == 200, inv_res.text
    inv = inv_res.json()
    assert inv["total_sections"] == 28
    assert inv["total_inventory_entries"] >= 500
    assert inv["official_schema_version"] == "ITR-1_2026_Main_V1.1"
    paths = {f["json_schema_path"] for f in inv["fields"]}
    for required_path in (
        "$.ITR.ITR1.PersonalInfo.PAN",
        "$.ITR.ITR1.PersonalInfo.EmployerCategory",
        "$.ITR.ITR1.ITR1_IncomeDeductions.GrossSalary",
        "$.ITR.ITR1.ITR1_IncomeDeductions.OthersInc.OthersIncDtlsOthSrc[].OthSrcNatureDesc",
        "$.ITR.ITR1.ITR1_TaxComputation.TotTaxPlusIntrstPay",
        "$.ITR.ITR1.TDSonSalaries.TDSonSalary[].TotalTDSSal",
        "$.ITR.ITR1.TDSonOthThanSals.TDSonOthThanSal[].TDSSection",
        "$.ITR.ITR1.Schedule80C.Schedule80CDtls[].Amount",
    ):
        assert required_path in paths, f"Missing inventory path {required_path}"


def test_phase5_gov_emp_complete_itr1_preparation_pdf_json_excel_and_blocks():
    """
    Tasks 4, 5, 6, 7, 8 on Government Employee 20L Pack:
    - Conflict state before Corrected 26AS -> TDS paths null + CONFLICT_AWAITING_REVIEW
    - Verified Corrected 26AS -> Exact ITR-1 mapped values, strict nulls, filled watermarked PDF,
      multi-sheet filing worksheet, validation report, CA report, & synthetic portal block.
    """
    if not (GOV_EMP_DIR / "upload_first").exists():
        pytest.skip("Synthetic Government Employee 20L fixture directory not found")

    tag = uuid.uuid4().hex[:6]
    reg_ip = f"10.75.{int(tag[:2], 16) % 200 + 10}.{int(tag[2:4], 16) % 200 + 10}"
    reg_res = client_http.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": reg_ip},
        json={
            "firm_name": f"Phase5 Audit Firm {tag}",
            "partner_name": f"CA Phase5 {tag}",
            "email": f"p5.{tag}@firm.test",
            "password": f"P5Strong!{tag}99",
        },
    )
    assert reg_res.status_code == 200, reg_res.text
    headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}", "X-Forwarded-For": reg_ip}
    client_id = "cli-phase5-gov-emp"
    case_id = "case-phase5-gov-ay2627"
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
    initial_ids = []
    for cat, fn in (
        ("FORM_16", "01_Form_16_Part_A.pdf"),
        ("FORM_16", "02_Form_16_Part_B.pdf"),
        ("OTHER_PROOF", "03_Form_16A_Bank_Interest_Q4.pdf"),
        ("FORM_26AS", "04_Form_26AS_Initial.pdf"),
        ("AIS", "05_AIS.pdf"),
        ("TIS", "06_TIS.pdf"),
        ("BANK_STATEMENT", "07_Bank_Statement_Full_Year.pdf"),
        ("INVESTMENT_PROOF", "08_Bank_Interest_Certificate.pdf"),
        ("INVESTMENT_PROOF", "09_Fixed_Deposit_Advice.pdf"),
        ("OTHER_PROOF", "10_GPF_Contribution_Statement.pdf"),
    ):
        initial_ids.append(_upload_file(headers, client_id, case_id, cat, upload_dir / fn)["id"])
    for sf in sorted((upload_dir / "salary_slips").glob("*.pdf")):
        initial_ids.append(_upload_file(headers, client_id, case_id, "SALARY_SLIP", sf)["id"])

    assert client_http.post("/api/documents/extract-all", json={"client_id": client_id, "case_id": case_id}, headers=headers).status_code == 200
    assert client_http.post(f"/api/reconcile/client/{client_id}/run", json={"case_id": case_id, "assessment_year": "2026-27"}, headers=headers).status_code == 200

    # 1. Conflict State Preparation: TDS paths MUST be null + CONFLICT_AWAITING_REVIEW
    prep_conflict = client_http.post(
        f"/api/filing/client/{client_id}/prepare-itr1",
        json={"case_id": case_id, "assessment_year": "2026-27"},
        headers=headers,
    )
    assert prep_conflict.status_code == 200, prep_conflict.text
    pc_body = prep_conflict.json()
    assert pc_body["official_export_allowed"] is False
    pc_fields = {f["json_schema_path"]: f for f in pc_body["preparation_json"]["fields"]}
    assert pc_fields["$.ITR.ITR1.TaxPaid.TaxesPaid.TDS"]["value"] is None
    assert pc_fields["$.ITR.ITR1.TaxPaid.TaxesPaid.TDS"]["preparation_status"] == "CONFLICT_AWAITING_REVIEW"

    # 2. Upload Corrected 26AS & Verify Documents + Re-reconcile
    corr_id = _upload_file(headers, client_id, case_id, "FORM_26AS", GOV_EMP_DIR / "follow_up" / "04_Form_26AS_Corrected.pdf")["id"]
    assert client_http.post(f"/api/documents/{corr_id}/extract", headers=headers).status_code == 200
    for did in initial_ids + [corr_id]:
        assert client_http.patch(
            f"/api/documents/{did}/status",
            json={"ca_review_status": "VERIFIED", "review_notes": "Phase 05 verified."},
            headers=headers,
        ).status_code == 200
    assert client_http.post(f"/api/reconcile/client/{client_id}/run", json={"case_id": case_id, "assessment_year": "2026-27"}, headers=headers).status_code == 200

    # 3. Finalized ITR-1 Preparation Package
    prep_res = client_http.post(
        f"/api/filing/client/{client_id}/prepare-itr1",
        json={"case_id": case_id, "assessment_year": "2026-27"},
        headers=headers,
    )
    assert prep_res.status_code == 200, prep_res.text
    p_data = prep_res.json()
    prep_json = p_data["preparation_json"]
    val_rep = p_data["validation_report"]
    fmap = {f["json_schema_path"]: f for f in prep_json["fields"]}

    # Verify strict dual-representation mappings & zero fabrication
    assert p_data["eligibility"]["form_code"] == "ITR-1"
    assert fmap["$.ITR.ITR1.PersonalInfo.EmployerCategory"]["value"] == "SGOV"
    assert fmap["$.ITR.ITR1.PersonalInfo.DOB"]["value"] == "1977-08-18"
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.GrossSalary"]["value"] == 2000000
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.DeductionUs16ia"]["value"] == 75000
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.IncomeFromSal"]["value"] == 1925000
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.IncomeOthSrc"]["value"] == 64000
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.TotalIncome"]["value"] == 1989000
    assert fmap["$.ITR.ITR1.ITR1_TaxComputation.TotalTaxPayable"]["value"] == 197800
    assert fmap["$.ITR.ITR1.ITR1_TaxComputation.EducationCess"]["value"] == 7912
    assert fmap["$.ITR.ITR1.TDSonSalaries.TotalTDSonSalaries"]["value"] == 192400
    assert fmap["$.ITR.ITR1.TDSonOthThanSals.TotalTDSonOthThanSals"]["value"] == 6000
    assert fmap["$.ITR.ITR1.TaxPaid.TaxesPaid.TDS"]["value"] == 198400
    assert fmap["$.ITR.ITR1.TaxPaid.BalTaxPayable"]["value"] == 7310

    # Strict Null Taxonomy checks
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.PerquisitesValue"]["value"] == 0
    assert fmap["$.ITR.ITR1.ITR1_IncomeDeductions.PerquisitesValue"]["preparation_status"] == "CONFIRMED_ZERO"
    assert fmap["$.ITR.ITR1.Schedule80C"]["value"] is None
    assert fmap["$.ITR.ITR1.Schedule80C"]["preparation_status"] == "NOT_APPLICABLE"
    assert fmap["$.ITR.ITR1.Schedule80U"]["value"] is None
    assert fmap["$.ITR.ITR1.Schedule80U"]["preparation_status"] == "NOT_APPLICABLE"
    assert fmap["$.ITR.ITR1.ITR1_TaxComputation.IntrstPay.IntrstPayUs234A"]["value"] is None
    assert fmap["$.ITR.ITR1.ITR1_TaxComputation.IntrstPay.IntrstPayUs234A"]["preparation_status"] == "MANUAL_INPUT_REQUIRED"
    assert fmap["$.ITR.ITR1.PersonalInfo.Address.PinCode"]["value"] is None
    assert fmap["$.ITR.ITR1.PersonalInfo.Address.PinCode"]["preparation_status"] == "MISSING_REQUIRED"

    # Official CBDT Filing JSON checks (TDS1 + TDS2 + OthersInc itemized)
    off_itr1 = prep_json["official_filing_json"]["ITR"]["ITR1"]
    os_items = {it["OthSrcNatureDesc"]: it["OthSrcOthAmount"] for it in off_itr1["ITR1_IncomeDeductions"]["OthersInc"]["OthersIncDtlsOthSrc"]}
    assert os_items == {"IFD": 60000, "SAV": 4000}
    assert off_itr1["TDSonSalaries"]["TDSonSalary"][0]["EmployerOrDeductorOrCollectDetl"]["TAN"] == "PNET00000Z"
    assert off_itr1["TDSonSalaries"]["TotalTDSonSalaries"] == 192400
    assert off_itr1["TDSonOthThanSals"]["TDSonOthThanSal"][0]["EmployerOrDeductorOrCollectDetl"]["TAN"] == "PNET00001Z"
    assert off_itr1["TDSonOthThanSals"]["TDSonOthThanSal"][0]["TDSSection"] == "94A"
    assert off_itr1["TDSonOthThanSals"]["TotalTDSonOthThanSals"] == 6000
    assert "Schedule80C" not in off_itr1  # New Regime Rule P13 compliance

    # Synthetic & Missing Mandatory Export Gate MUST block unrestricted portal filing export
    assert p_data["official_export_allowed"] is False
    assert any("SYNTHETIC_DEMO_CASE" in r for r in p_data["official_export_block_reasons"])
    assert "does NOT guarantee live acceptance" in val_rep["portal_acceptance_disclaimer"]
    assert client_http.get(f"/api/filing/client/{client_id}/download-json?case_id={case_id}", headers=headers).status_code == 403

    # Verify all 5 files physically stored in 07_itr_preparation/ & downloadable via API
    arts = p_data["artifacts"]
    for k, expected_fn in (
        ("ITR1_PREPARED_PDF", "ITR_1_Prepared.pdf"),
        ("ITR1_PREPARATION_JSON", "ITR_1_Preparation.json"),
        ("ITR1_FILING_WORKSHEET_EXCEL", "ITR_1_Filing_Worksheet.xlsx"),
        ("ITR1_VALIDATION_REPORT_JSON", "ITR_1_Validation_Report.json"),
        ("ITR1_CA_PREPARATION_REPORT", "ITR_1_CA_Preparation_Report.md"),
    ):
        assert k in arts
        assert "07_itr_preparation" in arts[k]["storage_path"]
        assert os.path.exists(arts[k]["storage_path"])
        assert arts[k]["filename"].endswith(expected_fn)

    # Check Downloaded Filled PDF & Watermarks
    pdf_resp = client_http.get(f"/api/filing/client/{client_id}/itr1-prepared-pdf?case_id={case_id}", headers=headers)
    assert pdf_resp.status_code == 200
    pdf_doc = fitz.open(stream=pdf_resp.content, filetype="pdf")
    assert len(pdf_doc) >= 2
    full_pdf_txt = ""
    for pg in pdf_doc:
        ptxt = pg.get_text("text")
        assert "DEMO DATA" in ptxt
        full_pdf_txt += ptxt
    pdf_doc.close()
    for must_tok in ("2,000,000", "1,925,000", "1,989,000", "197,800", "7,912", "205,710", "192,400", "6,000", "198,400", "7,310", "SGOV", "REVIEW SUMMARY"):
        assert must_tok in full_pdf_txt, f"Missing token '{must_tok}' in ITR_1_Prepared.pdf"

    # Check Downloaded Excel Worksheet
    xl_resp = client_http.get(f"/api/filing/client/{client_id}/itr1-worksheet?case_id={case_id}", headers=headers)
    assert xl_resp.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xl_resp.content), data_only=False)
    assert "Overview & Resources" in wb.sheetnames
    assert "Complete Field Inventory" in wb.sheetnames
    ws_inv = wb["Complete Field Inventory"]
    assert ws_inv.max_row >= 500
    # PinCode is missing required -> blank numeric/value cell in Excel!
    pin_row = next(r for r in range(2, ws_inv.max_row + 1) if ws_inv.cell(r, 9).value == "$.ITR.ITR1.PersonalInfo.Address.PinCode")
    assert ws_inv.cell(pin_row, 5).value is None
    assert ws_inv.cell(pin_row, 6).value == "MISSING_REQUIRED"


def test_phase5_real_complete_itr1_payload_passes_official_draft04_schema():
    """Verifies a complete, non-synthetic AY 2026-27 ITR-1 profile passes official Draft-04 & Category A validation cleanly."""
    client_complete = {
        "id": "cli-real-ay2627",
        "pan": "ABCPK1234D",
        "name": "Rameshwar Joshi",
        "legal_type": "INDIVIDUAL",
        "dob_or_doi": "1980-05-14",
        "father_name": "Prabhakar Joshi",
        "email": "rameshwar.joshi@example.org",
        "mobile": "+91 98230 12345",
        "residence_no": "Flat 402",
        "locality": "Shivajinagar",
        "city": "Pune",
        "state_code": "27",
        "pin_code": "411005",
        "bank_details": {
            "bank_name": "State Bank of India",
            "ifsc_code": "SBIN0000454",
            "account_number": "30192837465",
            "account_type": "SB",
        },
    }
    tax_comp_dict = {
        "recommended_regime": "NEW_REGIME_115BAC",
        "selected_itr_form": "ITR-1 (Sahaj)",
        "is_ca_approved": True,
        "income_summary": {
            "income_salaries": 2000000.0,
            "fd_interest": 60000.0,
            "savings_interest": 4000.0,
            "total_other_sources": 64000.0,
        },
        "deductions_summary": {"standard_deduction": 75000.0},
        "taxes_paid": {
            "tds_salary_192": 192400.0,
            "tds_non_salary": 6000.0,
            "tds_entries": [
                {"tds_type": "SALARY", "section": "192", "tan": "PNET00000Z", "employer_name": "State Public Works Department", "gross_salary": 2000000.0, "tds_deducted": 192400.0},
                {"tds_type": "NON_SALARY", "section": "194A", "tan": "PNET00001Z", "employer_name": "State Cooperative Bank", "amount_paid": 60000.0, "tds_deducted": 6000.0, "tds_claimed": 6000.0},
            ],
        },
        "new_regime": {
            "total_deductions": 75000.0,
            "total_taxable_income": 1989000.0,
            "basic_tax": 197800.0,
            "rebate_87a": 0.0,
            "surcharge": 0.0,
            "health_and_education_cess": 7912.0,
            "total_tax_liability": 205712.0,
        },
    }
    official_json = OfficialCBDTPayloadBuilder.build_official_json(
        client_dict=client_complete,
        tax_comp_dict=tax_comp_dict,
        canonical_payload={},
        assessment_year="2026-27",
        itr_form="ITR-1",
    )
    rep = OfficialSchemaValidator.validate_official_payload(
        official_payload=official_json,
        itr_form="ITR-1",
        assessment_year="2026-27",
    )
    assert rep.schema_checksum_verified is True
    assert rep.schema_compliance_passed is True, [i.model_dump() for i in rep.issues]
    assert rep.category_a_validation_passed is True, [i.model_dump() for i in rep.issues]
    assert rep.passed is True
