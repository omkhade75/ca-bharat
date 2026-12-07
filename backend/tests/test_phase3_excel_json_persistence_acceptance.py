"""
Phase 03 Acceptance, Strict Null, Excel/JSON Verification, Persistence & Mutation Test Suite
Covers Tasks 1-7:
- Task 1: Structured per-document JSON in 02_extracted_json/ (Pydantic + Decimal/paise)
- Task 2: Strict null semantics (unknown/missing/NA/unsupported -> null; confirmed zero -> 0.0)
- Task 3: Individual 6-sheet Excel workbook in 03_extracted_excel/ (numeric, date, blank unknown, formula-safe)
- Task 4: Consolidated per-customer JSON (raw, normalized, income events vs evidence, reviewed, conflicts)
- Task 5: Enhanced Consolidated CA Workpaper Excel covering Salary, BINs, 16A, 26AS, AIS/TIS, Bank, Interest, GPF
- Task 6: SQLite artifact persistence, review-lock non-overwriting versions, restart survival, RBAC downloads
- Task 7: Verification against Gov Employee 20L fixture + isolated mutated uploads with identical filenames
"""

from __future__ import annotations

import csv
from datetime import date, datetime
import io
import json
import os
import pathlib
import uuid

import fitz
import openpyxl
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import DBGeneratedArtifact
from app.db.repository import TaxpayerRepository
from app.db.session import get_database_url
from app.main import app
from app.services.financial_persistence_service import (
    ConsolidatedCustomerJSONSchema,
    StructuredDocumentJSONSchema,
)

client = TestClient(app)

FIXTURE_PACK_DIR = (
    pathlib.Path(__file__).resolve().parent
    / "fixtures"
    / "gov_emp_20l_pack"
    / "Government_Employee_20L"
)


def _hdr(tok: str, ip: str) -> dict:
    return {"Authorization": f"Bearer {tok}", "X-Forwarded-For": ip}


def _register_partner(tag: str):
    ip = f"10.63.{int(tag[:2], 16) % 200 + 10}.{int(tag[2:4], 16) % 200 + 10}"
    res = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": ip},
        json={
            "firm_name": f"Phase3 Audit Firm {tag}",
            "partner_name": f"CA Partner {tag}",
            "email": f"p3.{tag}@firm.test",
            "password": f"P3Strong!{tag}99",
        },
    )
    assert res.status_code == 200, res.text
    d = res.json()
    return d["access_token"], d["firm_id"], ip


def _make_pdf_bytes(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=1100, height=842)
    y = 50
    for ln in lines:
        page.insert_text((40, y), ln, fontsize=10)
        y += 18
    buf = doc.tobytes()
    doc.close()
    return buf


def _upload_file(tok: str, ip: str, client_id: str, case_id: str, rel_path: str, category: str):
    fpath = FIXTURE_PACK_DIR / rel_path
    with open(fpath, "rb") as f:
        res = client.post(
            "/api/documents/upload",
            headers=_hdr(tok, ip),
            data={"client_id": client_id, "case_id": case_id, "category": category},
            files={"file": (fpath.name, f, "application/pdf")},
        )
    assert res.status_code == 200, f"Upload failed for {rel_path}: {res.text}"
    return res.json()


def test_phase3_gov_emp_end_to_end_json_excel_persistence_restart_and_rbac(tmp_path, monkeypatch):
    """Tasks 1-7: Full Government Employee 20L workflow -> Individual JSON/XLSX, Consolidated JSON/XLSX, Review Lock, Restart & RBAC."""
    local_root = tmp_path / "CA_Bharat_Local_Data"
    monkeypatch.setenv("CA_BHARAT_DATA_ROOT", str(local_root))
    monkeypatch.delenv("STORAGE_ROOT", raising=False)
    monkeypatch.delenv("CA_BHARAT_STORAGE_DIR", raising=False)

    expected = json.loads((FIXTURE_PACK_DIR / "qa_expected" / "expected_values.json").read_text(encoding="utf-8"))

    tag_a = uuid.uuid4().hex[:6]
    tag_b = uuid.uuid4().hex[:6]
    tok_a, firm_a, ip_a = _register_partner(tag_a)
    tok_b, firm_b, ip_b = _register_partner(tag_b)

    pan_a = f"PTH{chr(65 + int(tag_a[:2], 16) % 26)}K2026Z"
    cli_res = client.post(
        "/api/clients",
        headers=_hdr(tok_a, ip_a),
        json={
            "name": "Vikram Kulkarni",
            "pan": pan_a,
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "assessment_year": "2026-27",
        },
    )
    assert cli_res.status_code == 200, cli_res.text
    cli = cli_res.json()
    cid = cli["id"]
    case_id = cli["active_case_id"]

    # Upload all primary + follow-up documents + 12 salary slips
    up_f16a = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/01_Form_16_Part_A.pdf", "FORM_16")
    up_f16b = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/02_Form_16_Part_B.pdf", "FORM_16")
    up_16a = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/03_Form_16A_Bank_Interest_Q4.pdf", "OTHER_PROOF")
    up_26i = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/04_Form_26AS_Initial.pdf", "FORM_26AS")
    up_ais = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/05_AIS.pdf", "AIS")
    up_tis = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/06_TIS.pdf", "TIS")
    up_bnk = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/07_Bank_Statement_Full_Year.pdf", "BANK_STATEMENT")
    up_icrt = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/08_Bank_Interest_Certificate.pdf", "OTHER_PROOF")
    up_fda = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/09_Fixed_Deposit_Advice.pdf", "OTHER_PROOF")
    up_gpf = _upload_file(tok_a, ip_a, cid, case_id, "upload_first/10_GPF_Contribution_Statement.pdf", "INVESTMENT_PROOF")
    up_26c = _upload_file(tok_a, ip_a, cid, case_id, "follow_up/04_Form_26AS_Corrected.pdf", "FORM_26AS")
    _upload_file(tok_a, ip_a, cid, case_id, "follow_up/Payroll_TDS_Correction_Note.pdf", "OTHER_PROOF")

    for sp in sorted((FIXTURE_PACK_DIR / "upload_first" / "salary_slips").glob("*.pdf")):
        _upload_file(tok_a, ip_a, cid, case_id, f"upload_first/salary_slips/{sp.name}", "OTHER_PROOF")

    # 1. Task 1 & 2: Inspect individual Document JSONs & strict null semantics + Decimal/paise precision
    for doc_rec in (up_f16a, up_f16b, up_16a, up_26i, up_26c, up_ais, up_tis, up_bnk, up_icrt, up_fda, up_gpf):
        rj = client.get(f"/api/documents/{doc_rec['id']}/extracted-json", headers=_hdr(tok_a, ip_a))
        assert rj.status_code == 200, rj.text
        validated = StructuredDocumentJSONSchema(**rj.json())
        assert validated.customer_id == cid
        assert validated.case_id == case_id
        assert validated.assessment_year == "2026-27"
        assert validated.document_id == doc_rec["id"]
        assert len(validated.source_evidence) >= 1
        assert validated.source_evidence[0]["document_id"] == doc_rec["id"]

        # Verify zero "null" strings or NaN
        raw_txt = rj.text
        assert ": NaN" not in raw_txt and '"null"' not in raw_txt

    j_f16b = client.get(f"/api/documents/{up_f16b['id']}/extracted-json", headers=_hdr(tok_a, ip_a)).json()
    assert j_f16b["monetary_totals_paise"]["part_b.salary_us_17_1"] == 200000000
    assert j_f16b["field_statuses"]["part_b.perquisites_us_17_2"]["value"] == 0.0
    assert j_f16b["field_statuses"]["part_b.perquisites_us_17_2"]["status"] == "CONFIRMED_ZERO"
    assert j_f16b["field_statuses"]["part_b.salary_components_optional.basic_pay"]["value"] is None
    assert j_f16b["field_statuses"]["part_b.salary_components_optional.basic_pay"]["status"] == "UNKNOWN"

    # 2. Task 3: Inspect individual 6-sheet Excel workbooks + blank unknowns + genuine dates + numeric cells + formula injection safety
    rx_b = client.get(f"/api/documents/{up_f16b['id']}/extracted-excel", headers=_hdr(tok_a, ip_a))
    assert rx_b.status_code == 200
    wb_b = openpyxl.load_workbook(io.BytesIO(rx_b.content))
    for sname in ("Document Metadata", "Extracted Fields", "Financial Tables", "Transaction Records", "Source Evidence", "Extraction Issues"):
        assert sname in wb_b.sheetnames
    ws_bf = wb_b["Extracted Fields"]
    fld_map = {ws_bf.cell(r, 1).value: (ws_bf.cell(r, 4).value, ws_bf.cell(r, 5).value) for r in range(5, ws_bf.max_row + 1)}
    assert fld_map["part_b.salary_us_17_1"] == (2000000.0, "EXTRACTED")
    assert fld_map["part_b.perquisites_us_17_2"] == (0.0, "CONFIRMED_ZERO")
    assert fld_map["part_b.salary_components_optional.basic_pay"] == (None, "UNKNOWN")  # Blank cell + explicit status!

    rx_bnk = client.get(f"/api/documents/{up_bnk['id']}/extracted-excel", headers=_hdr(tok_a, ip_a))
    assert rx_bnk.status_code == 200
    wb_bnk = openpyxl.load_workbook(io.BytesIO(rx_bnk.content))
    ws_tx = wb_bnk["Transaction Records"]
    # 4 header rows + 42 transaction rows
    assert ws_tx.max_row == 4 + 42
    assert isinstance(ws_tx.cell(5, 2).value, (date, datetime))
    assert ws_tx.cell(5, 2).number_format == "yyyy-mm-dd"
    assert ws_tx.cell(5, 5).value == 800000.0  # FD principal debit row 1
    assert ws_tx.cell(5, 6).value is None      # Credit cell must remain strictly BLANK!

    # Test Formula Injection prevention inside individual Excel
    csv_buf = io.StringIO()
    cw = csv.writer(csv_buf)
    cw.writerow(["Expense Category", "Amount (INR)"])
    cw.writerow(["=CMD|' /C calc'!A0", "1500.00"])
    cw.writerow(["+MALICIOUS_HEADER", "500.00"])
    up_inj = client.post(
        "/api/documents/upload",
        headers=_hdr(tok_a, ip_a),
        data={"client_id": cid, "case_id": case_id, "category": "BUSINESS_RECORD"},
        files={"file": ("inj_test.csv", io.BytesIO(csv_buf.getvalue().encode("utf-8")), "text/csv")},
    ).json()
    wb_inj = openpyxl.load_workbook(
        io.BytesIO(client.get(f"/api/documents/{up_inj['id']}/extracted-excel", headers=_hdr(tok_a, ip_a)).content)
    )
    inj_cells = [
        str(ws_i.cell(r, c).value or "")
        for ws_i in (wb_inj["Financial Tables"], wb_inj["Transaction Records"])
        for r in range(5, ws_i.max_row + 1)
        for c in range(1, ws_i.max_column + 1)
    ]
    assert not any(v.startswith(("=CMD", "+MALICIOUS")) for v in inj_cells)
    assert any("'=CMD" in v for v in inj_cells)

    # Mark corrected 26AS VERIFIED and run reconciliation so total TDS reaches 198,400 cleanly
    client.patch(f"/api/documents/{up_26c['id']}/status", headers=_hdr(tok_a, ip_a), json={"ca_review_status": "VERIFIED"})
    client.post(f"/api/reconcile/client/{cid}/run", headers=_hdr(tok_a, ip_a), json={"case_id": case_id, "assessment_year": "2026-27"})

    # 3. Task 4: Generate & validate Consolidated Customer JSON
    c_json_resp = client.get(f"/api/export/consolidated-json/{cid}", params={"case_id": case_id}, headers=_hdr(tok_a, ip_a))
    assert c_json_resp.status_code == 200, c_json_resp.text
    cons = ConsolidatedCustomerJSONSchema(**c_json_resp.json())
    inc = cons.normalized_financial_information["income_summary"]
    assert inc["income_salaries"] == float(expected["gross_salary"])
    assert inc["standard_deduction"] == float(expected["standard_deduction"])
    assert inc["net_salary"] == float(expected["income_chargeable_salary"])
    assert inc["fd_interest"] == float(expected["fd_interest_gross"])
    assert inc["savings_interest"] == float(expected["savings_interest"])
    assert inc["total_other_sources"] == float(expected["income_other_sources"])
    assert inc["income_pgbp"] == 0.0
    assert inc["gross_turnover"] == 0.0
    assert inc["gross_total_income"] == float(expected["gross_salary"] + expected["income_other_sources"])
    assert cons.normalized_financial_information["classified_non_revenue_items"]["fd_principal_transfer_non_income"] == float(expected["fd_principal_transfer_non_income"])
    assert cons.normalized_financial_information["taxes_paid"]["total_taxes_paid"] == float(expected["corrected_total_tds_credit"])
    assert cons.monetary_summary_paise["income.income_salaries"] == 200000000
    assert cons.monetary_summary_paise["income.fd_interest"] == 6000000

    # Verify Form 26AS versions are NEVER summed in income_events_vs_supporting_evidence
    v26_list = cons.income_events_vs_supporting_evidence["form_26as_version_isolation"]["versions"]
    assert len(v26_list) == 2
    assert {v["statement_version"] for v in v26_list} == {"INITIAL", "CORRECTED"}

    # 4. Task 5: Generate & inspect Consolidated CA Excel Workpaper
    xl_wp = client.get(f"/api/export/workpaper/{pan_a}", params={"case_id": case_id}, headers=_hdr(tok_a, ip_a))
    assert xl_wp.status_code == 200, xl_wp.text
    wp_book = openpyxl.load_workbook(io.BytesIO(xl_wp.content), data_only=False)
    for req_tab in (
        "Executive Summary",
        "Filing Worksheet",
        "Customer Information",
        "Document Register",
        "Extracted Financial Data",
        "Salary Income",
        "Salary_TDS_BINs",
        "Salary_Slips_Schedule",
        "Non_Salary_TDS_16A",
        "Form_26AS_Tax_Credits",
        "AIS_TIS_Financials",
        "Bank_Transactions",
        "Interest_Income",
        "Deductions_GPF_Schedule",
        "Validation Findings",
        "Reconciliation",
        "CA Corrections",
        "Tax Computation",
        "ITR Field Mapping",
    ):
        assert req_tab in wp_book.sheetnames, f"Missing workpaper sheet: {req_tab}"

    # Verify Bank_Transactions 42 rows & genuine Excel dates + blank credit/debit cells
    ws_bt = wp_book["Bank_Transactions"]
    bt_rows = [r for r in range(11, ws_bt.max_row + 1) if ws_bt.cell(r, 1).value is not None]
    assert len(bt_rows) == 42
    assert isinstance(ws_bt.cell(11, 2).value, (date, datetime))
    assert ws_bt.cell(11, 5).value == 800000.0
    assert ws_bt.cell(11, 6).value is None

    # Verify Salary_Slips_Schedule 12 monthly rows + SUM formula
    ws_ss = wp_book["Salary_Slips_Schedule"]
    assert ws_ss.cell(16, 7).value == "=SUM(G4:G15)"
    # Verify Form_16A Non-Salary TDS sheet
    ws_16a = wp_book["Non_Salary_TDS_16A"]
    assert ws_16a.cell(4, 4).value == "194A"
    assert ws_16a.cell(4, 7).value == 60000.0
    assert ws_16a.cell(4, 9).value == 6000.0
    # Verify GPF sheet SUM formula & Interest_Income sheet
    assert wp_book["Deductions_GPF_Schedule"].cell(16, 3).value == "=SUM(C4:C15)"
    assert wp_book["Interest_Income"].cell(4, 4).value == 60000.0
    assert wp_book["Interest_Income"].cell(9, 4).value == 800000.0
    assert wp_book["Interest_Income"].cell(9, 7).value == "NON_INCOME_PRINCIPAL_EXCLUDED"

    # 5. Task 6: Physical files in local customer folders + Review Lock + SQLite Survival Across Restart + RBAC
    arts_resp = client.get(f"/api/export/artifacts/client/{cid}", params={"case_id": case_id}, headers=_hdr(tok_a, ip_a))
    assert arts_resp.status_code == 200
    arts = arts_resp.json()
    assert len(arts) >= 48  # (24 gov pack + 1 csv) * 2 + consolidated JSON & Excel
    for a in arts:
        assert a["exists_on_disk"] is True
        assert str(local_root.resolve()).lower() in a["storage_path"].lower()
        assert a["stage_folder"] in (
            "02_extracted_json",
            "03_extracted_excel",
            "04_validation",
            "05_reconciliation",
            "06_tax_computation",
        )

    # Apply CA verification/correction -> review lock creates NEW version (v2) preserving v1 intact!
    corr_res = client.patch(
        f"/api/documents/{up_f16b['id']}/fields/part_b.salary_us_17_1",
        headers=_hdr(tok_a, ip_a),
        json={"field_key": "part_b.salary_us_17_1", "corrected_value": 2005000.0, "correction_reason": "Verified Phase 03 non-overwrite versioning test.", "case_id": case_id},
    )
    assert corr_res.status_code == 200
    arts_after = client.get(f"/api/export/artifacts/client/{cid}", params={"case_id": case_id}, headers=_hdr(tok_a, ip_a)).json()
    doc_b_jsons = [a for a in arts_after if a["source_document_id"] == up_f16b["id"] and a["artifact_type"] == "EXTRACTED_JSON"]
    assert len(doc_b_jsons) >= 2
    assert any(a["version_number"] == 1 and os.path.exists(a["storage_path"]) for a in doc_b_jsons)
    latest_b_json = max(doc_b_jsons, key=lambda x: x["version_number"])
    assert latest_b_json["review_locked"] is True

    # Simulate backend restart: fresh SQLAlchemy engine reads persisted DBGeneratedArtifact & files remain downloadable
    engine2 = create_engine(get_database_url(), connect_args={"check_same_thread": False})
    Session2 = sessionmaker(bind=engine2)
    try:
        with Session2() as s2:
            persisted_row = s2.query(DBGeneratedArtifact).filter(DBGeneratedArtifact.id == latest_b_json["id"]).first()
            assert persisted_row is not None
            assert os.path.exists(persisted_row.storage_path)
            # Attempting silent overwrite of a review-locked artifact with allow_new_reviewed_version=False MUST fail closed
            try:
                TaxpayerRepository(s2).register_generated_artifact(
                    firm_id=firm_a,
                    client_id=cid,
                    case_id=case_id,
                    source_document_id=up_f16b["id"],
                    artifact_type="EXTRACTED_JSON",
                    stage_folder="02_extracted_json",
                    filename="silent_overwrite.json",
                    storage_path=persisted_row.storage_path,
                    sha256="0" * 64,
                    size_bytes=123,
                    created_by="Attacker",
                    allow_new_reviewed_version=False,
                )
                raise AssertionError("Expected silent overwrite of review-locked artifact to be blocked")
            except ValueError as ve:
                assert "review-locked" in str(ve)
    finally:
        engine2.dispose()

    # Download endpoint by artifact ID works for Owner Firm A, returns 403 for Firm B!
    dl_ok = client.get(f"/api/export/artifacts/{latest_b_json['id']}/download", headers=_hdr(tok_a, ip_a))
    assert dl_ok.status_code == 200
    assert client.get(f"/api/export/artifacts/{latest_b_json['id']}/download", headers=_hdr(tok_b, ip_b)).status_code == 403
    assert client.get(f"/api/export/consolidated-json/{cid}", headers=_hdr(tok_b, ip_b)).status_code == 403
    assert client.get(f"/api/documents/{up_f16b['id']}/extracted-excel", headers=_hdr(tok_b, ip_b)).status_code == 403


def test_phase3_mutation_proof_for_exported_json_and_excel(tmp_path, monkeypatch):
    """Task 7: Prove exported JSON & Excel originate strictly from uploaded docs by mutating values with identical filenames."""
    local_root = tmp_path / "CA_Bharat_Mutation_Root"
    monkeypatch.setenv("CA_BHARAT_DATA_ROOT", str(local_root))
    monkeypatch.delenv("STORAGE_ROOT", raising=False)
    monkeypatch.delenv("CA_BHARAT_STORAGE_DIR", raising=False)

    tag = uuid.uuid4().hex[:6]
    tok, _, ip = _register_partner(tag)
    pan = f"MUT{chr(65 + int(tag[:2], 16) % 26)}M9999Z"
    cli = client.post(
        "/api/clients",
        headers=_hdr(tok, ip),
        json={"name": "Mutated Export Earner", "pan": pan, "legal_type": "INDIVIDUAL", "occupation_profile": "SALARIED", "assessment_year": "2026-27"},
    ).json()
    cid, case_id = cli["id"], cli["active_case_id"]

    # Mutated Form 16 Part B (Salary = 28,50,000, Explicit Perquisites = 0.0, Basic Pay omitted -> None) with ORIGINAL filename
    mut_f16b = _make_pdf_bytes([
        "FORM NO. 16 - PART B (Annexure-I)",
        "Employee: Mutated Export Earner",
        f"PAN: {pan}",
        "Employer: Mutated State Corp Ltd",
        "Salary as per provisions contained in sec 17(1): Rs. 28,50,000.00",
        "Value of perquisites under section 17(2): Rs. 0.00",
        "Standard deduction under sec 16(ia): Rs. 75,000.00",
        "Income chargeable under Salaries: Rs. 27,75,000.00",
        "Tax on total income: Rs. 4,20,000.00",
        "Net tax payable: Rs. 4,36,800.00",
    ])
    mut_f16a = _make_pdf_bytes([
        "FORM NO. 16 - PART A",
        "[Rule 31(1)(a)] | Salary TDS certificate (section 192)",
        "Certificate No.: MUT-991",
        "Name and address of employer: Mutated State Corp Ltd",
        "TAN of deductor: DELM88888Z",
        f"PAN of employee: {pan}",
        "Assessment Year: 2026-27",
        "Total tax deducted at source: Rs. 3,15,000.00",
    ])

    r_a = client.post(
        "/api/documents/upload",
        headers=_hdr(tok, ip),
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16"},
        files={"file": ("01_Form_16_Part_A.pdf", io.BytesIO(mut_f16a), "application/pdf")},
    ).json()
    r_b = client.post(
        "/api/documents/upload",
        headers=_hdr(tok, ip),
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16"},
        files={"file": ("02_Form_16_Part_B.pdf", io.BytesIO(mut_f16b), "application/pdf")},
    ).json()

    # Check individual JSON & Excel reflect mutated numbers and strict null/0.0 semantics
    jb = client.get(f"/api/documents/{r_b['id']}/extracted-json", headers=_hdr(tok, ip)).json()
    assert jb["monetary_totals_paise"]["part_b.salary_us_17_1"] == 285000000
    assert jb["field_statuses"]["part_b.perquisites_us_17_2"]["value"] == 0.0
    assert jb["field_statuses"]["part_b.salary_components_optional.basic_pay"]["value"] is None

    # Check consolidated JSON & Excel reflect mutated values (never cached gov pack values)
    cons = client.get(f"/api/export/consolidated-json/{cid}", params={"case_id": case_id}, headers=_hdr(tok, ip)).json()
    assert cons["normalized_financial_information"]["income_summary"]["income_salaries"] == 2850000.0
    assert cons["normalized_financial_information"]["taxes_paid"]["tds_salary_192"] == 315000.0

    wp_bytes = client.get(f"/api/export/workpaper/{pan}", params={"case_id": case_id}, headers=_hdr(tok, ip)).content
    wp = openpyxl.load_workbook(io.BytesIO(wp_bytes), data_only=False)
    assert wp["Salary Income"].cell(5, 3).value == 2850000.0
    assert wp["Form_16_Salary_TDS"].cell(4, 3).value == 2850000.0
    assert wp["Tax Credits and Payments"].cell(5, 3).value == 315000.0
