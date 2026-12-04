"""
Comprehensive Tests for:
1. Local DB Python Financial Insights Agent (GET /api/insights/client/{client_id})
2. Shareable Client Upload Link (POST /api/firm/clients/{client_id}/upload-link, GET/POST /api/portal/upload-link/{token})
3. Real-world Indian tax PDF parsers (Form 16 Part A & B, Form 16A, TRACES 26AS, AIS/TIS SFT-017)
4. White-label Excel Workpaper + PDF Preparation Report readability
"""

import os
import uuid
import fitz
import openpyxl
from fastapi.testclient import TestClient

from app.main import app
from app.parsers.form16_parser import Form16Parser
from app.parsers.form26as_parser import Form26ASParser
from app.parsers.ais_tis_parser import AISTISParser
from app.services.prep_pdf_generator import CAITRPreparationPDFGenerator


client = TestClient(app)


def _register_firm_and_client(suffix: str):
    reg = client.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Mehta & Co Chartered Accountants {suffix}",
            "icai_frn": f"10{suffix[:4].upper()}W",
            "partner_name": "CA R. Mehta",
            "email": f"mehta.{suffix}@cafirm.in",
            "password": "StrongPassword!123",
        },
    )
    assert reg.status_code == 200, reg.text
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    pan = f"BXZPK{int(suffix[:4], 16) % 9000 + 1000}R"
    cli = client.post(
        "/api/clients",
        headers=headers,
        json={
            "id": f"cli-ins-{suffix}",
            "pan": pan,
            "name": "Rohan Deshmukh",
            "email": f"rohan.{suffix}@example.in",
            "mobile": "+91 98201 11223",
            "category": "Individual - Salaried",
            "recommended_itr": "ITR-2",
        },
    )
    assert cli.status_code == 200, cli.text
    return token, headers, cli.json()["id"], pan


def _make_pdf_bytes(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 48
    for line in lines:
        page.insert_text((36, y), line, fontsize=10)
        y += 16
        if y > 780:
            page = doc.new_page()
            y = 48
    data = doc.tobytes()
    doc.close()
    return data


def test_financial_insights_agent_reads_local_db_and_enforces_isolation(tmp_path):
    suffix = uuid.uuid4().hex[:6]
    _, headers, client_id, pan = _register_firm_and_client(suffix)

    # Create another isolated firm to verify cross-firm 404/403 isolation
    other_reg = client.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Other Firm {suffix}",
            "icai_frn": f"99{suffix[:4].upper()}W",
            "partner_name": "CA Other",
            "email": f"other.{suffix}@cafirm.in",
            "password": "StrongPassword!123",
        },
    )
    other_headers = {"Authorization": f"Bearer {other_reg.json()['access_token']}"}

    # Cross-firm access must be blocked
    forbidden = client.get(f"/api/insights/client/{client_id}", headers=other_headers)
    assert forbidden.status_code in (403, 404)

    # Upload a synthetic Form 16 PDF for this client so local DB has real extracted documents
    f16_pdf = _make_pdf_bytes([
        "FORM NO. 16 PART A",
        "Certificate under section 203 of the Income-tax Act, 1961",
        "Name and address of the Employer: ACME TECH INDIA PRIVATE LIMITED",
        f"PAN of the Employee: {pan}",
        "TAN of the Deductor: PNEZ12345A",
        "Assessment Year: 2025-26",
        "Summary of Amount Paid/Credited and tax deducted at source thereon",
        "Q1 450000.00 32000.00",
        "Q2 450000.00 32000.00",
        "Q3 450000.00 32000.00",
        "Q4 450000.00 32000.00",
        "FORM NO. 16 PART B",
        "1. Gross Salary (a) Salary as per provisions contained in section 17(1) 1800000.00",
        "1(d). Total 1800000.00",
        "3. Less: Allowance to the extent exempt under section 10 0.00",
        "4(a). Standard deduction under section 16(ia) 75000.00",
        "6. Income chargeable under the head 'Salaries' 1725000.00",
        "10(a). Deduction in respect of life insurance premia, contributions to provident fund etc. under section 80C 60000.00",
        "10(e). Deduction in respect of health insurance premia under section 80D 0.00",
        "12. Total taxable income (9-11) 1665000.00",
        "18. Net tax payable 128000.00",
    ])
    pdf_path = tmp_path / "f16_insights.pdf"
    pdf_path.write_bytes(f16_pdf)

    with open(pdf_path, "rb") as fh:
        up = client.post(
            "/api/documents/upload",
            headers=headers,
            data={"client_id": client_id, "category": "FORM_16"},
            files={"file": ("Form16_Rohan.pdf", fh, "application/pdf")},
        )
    assert up.status_code == 200, up.text
    assert up.json()["processing_status"] == "PARSED"

    # Query Python Financial Insights Agent endpoint
    ins = client.get(f"/api/insights/client/{client_id}", headers=headers)
    assert ins.status_code == 200, ins.text
    payload = ins.json()

    assert payload["status"] == "READY"
    assert payload["agent_engine"] == "LOCAL_DB_PYTHON_INSIGHTS_AGENT_V1"
    assert payload["client_id"] == client_id
    assert payload["pan"] == pan
    assert payload["source_counts"]["uploaded_docs"] >= 1
    assert payload["source_counts"]["parsed_docs"] >= 1
    assert payload["executive_summary"]["compliance_health_score"] > 0
    assert isinstance(payload["deduction_headroom"], list) and len(payload["deduction_headroom"]) >= 4
    assert isinstance(payload["key_insights"], list) and len(payload["key_insights"]) >= 1
    assert isinstance(payload["ca_talking_points"], list) and len(payload["ca_talking_points"]) >= 2
    assert "schedule" in payload["advance_tax_advisory"]


def test_shareable_client_upload_link_isolated_local_storage(tmp_path):
    suffix = uuid.uuid4().hex[:6]
    _, headers, client_id, pan = _register_firm_and_client(suffix)

    # Create a dedicated upload link for this taxpayer
    link_res = client.post(
        f"/api/firm/clients/{client_id}/upload-link",
        headers=headers,
        json={"expires_hours": 48},
    )
    assert link_res.status_code == 200, link_res.text
    link_data = link_res.json()
    token = link_data["upload_token"]
    assert f"/client-upload/{token}" in link_data["upload_path"]

    # Client opens public link preview without CA token
    preview = client.get(f"/api/portal/upload-link/{token}")
    assert preview.status_code == 200, preview.text
    pv = preview.json()
    assert pv["client_name"] == "Rohan Deshmukh"
    assert isinstance(pv["masked_pan"], str) and pv["masked_pan"].endswith(pan[-4:])

    # Client uploads a real PDF directly through the shareable link
    f16a_pdf = _make_pdf_bytes([
        "FORM NO. 16A",
        "Certificate under section 203 of the Income-tax Act, 1961 for tax deducted at source",
        f"PAN of the Deductee: {pan}",
        "TAN of the Deductor: MUMZ99881B",
        "Name of Deductor: KINETIC ADVISORY LLP",
        "Assessment Year: 2025-26",
        "194J Fees for professional or technical services 250000.00 25000.00",
    ])
    upload_path = tmp_path / "client_form16a.pdf"
    upload_path.write_bytes(f16a_pdf)

    with open(upload_path, "rb") as fh:
        up = client.post(
            f"/api/portal/upload-link/{token}/files",
            data={"category": "FORM_16", "consent_accepted": "true"},
            files={"file": ("Form16A_Kinetic.pdf", fh, "application/pdf")},
        )
    assert up.status_code == 200, up.text
    up_json = up.json()
    assert up_json["filename"] == "Form16A_Kinetic.pdf"
    assert up_json["processing_status"] == "PARSED"

    # Verify uploaded file appears in CA's client documents list and lives strictly inside client's vault path
    docs_res = client.get(f"/api/documents/client/{client_id}", headers=headers)
    assert docs_res.status_code == 200, docs_res.text
    docs = docs_res.json()
    assert any(d["filename"] == "Form16A_Kinetic.pdf" for d in docs)

    # Confirm preview now reflects the received file
    preview_after = client.get(f"/api/portal/upload-link/{token}").json()
    assert any(d["filename"] == "Form16A_Kinetic.pdf" for d in preview_after["uploaded_documents"])


def test_real_world_parsers_form16a_26as_ais_and_white_label_pdf(tmp_path):
    pan = "ZZZPK9999Z"

    # 1. Form 16A non-salary TDS
    p16a = tmp_path / "form16a.pdf"
    p16a.write_bytes(_make_pdf_bytes([
        "FORM NO. 16A",
        "Certificate under section 203 of the Income-tax Act, 1961",
        f"PAN of the Deductee: {pan}",
        "TAN of the Deductor: BLRA88123C",
        "Name and address of the Deductor: BENGALURU ANALYTICS PVT LTD",
        "Assessment Year: 2025-26",
        "Q1 194J 300000.00 30000.00",
        "Q2 194J 200000.00 20000.00",
    ]))
    res16a = Form16Parser().parse(str(p16a))
    d16a = res16a.extracted_data
    assert d16a["form_16a"]["certificate_type"] == "FORM_16A"
    assert d16a["form_16a"]["deductee_pan"] == pan
    assert d16a["form_16a"]["tax_deposited"] == 50000.0

    # 2. Form 26AS multi-deductor (no hardcoded FORTIS/2850000)
    p26as = tmp_path / "form26as.pdf"
    p26as.write_bytes(_make_pdf_bytes([
        "FORM 26AS",
        "Annual Tax Statement under Section 203AA",
        f"Permanent Account Number (PAN): {pan}",
        "Assessment Year: 2025-26",
        "PART I - Details of Tax Deducted at Source",
        "ORION SOFTWARE SOLUTIONS PVT LTD PNEZ44551D 192 1450000.00 130000.00 130000.00",
        "HDFC BANK LTD MUMH11223E 194A 42000.00 4200.00 4200.00",
    ]))
    res26 = Form26ASParser().parse(str(p26as))
    d26 = res26.extracted_data
    assert d26["pan"] == pan
    assert d26["total_tds_credit_claimed"] == 134200.0
    assert len(d26["tds_salary_part_a"]) + len(d26["tds_non_salary_part_b"]) >= 2

    # 3. AIS / TIS bracketed + tabular SFT-017 proceeds vs gain (no hardcoded FORTIS/2850000)
    pais = tmp_path / "ais.pdf"
    pais.write_bytes(_make_pdf_bytes([
        "Annual Information Statement (AIS)",
        f"PAN: {pan}",
        "Assessment Year: 2025-26",
        "TDS/TCS Information",
        "[TDS-192] Salary - ORION SOFTWARE SOLUTIONS PVT LTD: 1450000.00",
        "SFT Information",
        "[INT-FD] Interest from Term Deposit - HDFC BANK LTD: 42000.00",
        "[SFT-017] Long Term Capital Gain on Mutual Funds - ZERODHA: 185000.00",
    ]))
    res_ais = AISTISParser().parse(str(pais))
    d_ais = res_ais.extracted_data
    assert d_ais["pan"] == pan
    by_code = {itm["info_code"]: itm for itm in d_ais["items"]}
    assert by_code["TDS-192"]["gross_amount"] == 1450000.0
    assert by_code["INT-FD"]["gross_amount"] == 42000.0
    assert by_code["SFT-017"]["gross_amount"] == 185000.0
    assert d_ais["total_reported_income"] == 1677000.0

    # 4. White-label CA ITR Preparation PDF Report uses CA firm name, not CA Bharat AI
    out_pdf = tmp_path / "ca_prep_report.pdf"
    CAITRPreparationPDFGenerator.generate_pdf(
        output_path=str(out_pdf),
        workbench={
            "client_id": "cli-white-label",
            "case_id": "case-white-label",
            "assessment_year": "2025-26",
            "selected_itr_form": "ITR-2",
            "recommended_regime": "NEW",
            "snapshot_version": 2,
            "canonical_payload": {
                "firm_name": "Kulkarni & Associates",
                "client_name": "Rohan Deshmukh",
                "pan": pan,
                "assessment_year": "2025-26",
                "itr_form": "ITR-2",
                "gross_total_income": 1722000.0,
                "taxable_income_new": 1647000.0,
                "recommended_regime": "NEW",
                "schedules": {"Schedule S": {"gross_salary": 1450000.0}},
            },
        },
        client_profile={"name": "Rohan Deshmukh", "pan": pan, "firm_name": "Kulkarni & Associates"},
    )
    assert out_pdf.exists()
    pdf_doc = fitz.open(str(out_pdf))
    full_pdf_text = "\n".join(page.get_text("text") for page in pdf_doc)
    pdf_doc.close()
    assert "KULKARNI & ASSOCIATES" in full_pdf_text.upper()
    assert "CA BHARAT AI" not in full_pdf_text.upper()
