"""
Phase 06 Backend Stage Report & Annual Financial Insights Local Deliverable Tests
Verifies that:
- /api/export/validation-report/{client_id} serves persisted 04_validation/ JSON
- /api/export/reconciliation-report/{client_id} serves persisted 05_reconciliation/ JSON
- /api/export/tax-computation-report/{client_id} serves persisted 06_tax_computation/ JSON
- /api/insights/client/{client_id}/report-json & report-pdf persist and serve
  Annual_Financial_Insights.* from customer 08_financial_insights/ directory
- Synthetic cases stamp DEMO DATA watermark cleanly on Insights PDF
- Cross-firm RBAC returns 403 Forbidden
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path
import fitz
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))
from auth_helper import authenticate_test_client

from app.main import app
from app.db.models import DBGeneratedArtifact
from app.db.session import SessionLocal


client_http = TestClient(app)
GOV_EMP_DIR = Path(__file__).resolve().parents[1] / "sample_data" / "government_employee_20l"


def _upload_pdf(headers: dict, client_id: str, case_id: str, category: str, path: Path) -> dict:
    with open(path, "rb") as fh:
        res = client_http.post(
            "/api/documents/upload",
            data={"client_id": client_id, "case_id": case_id, "category": category, "assessment_year": "AY 2026-27"},
            files={"file": (path.name, fh, "application/pdf")},
            headers=headers,
        )
    assert res.status_code == 200, res.text
    return res.json()


def _register_second_firm(email_prefix: str) -> dict:
    email = f"{email_prefix}-{uuid.uuid4().hex[:6]}@firm-b.test"
    res = client_http.post(
        "/api/auth/register-firm",
        json={
            "firm_name": "Peer Firm B LLP",
            "partner_name": "CA Peer Partner",
            "email": email,
            "password": "StrongPassword#123",
        },
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_phase6_stage_and_insights_local_downloads_and_rbac():
    headers = _register_second_firm("p6-stage-dl")
    cid = f"cli-p6-{uuid.uuid4().hex[:8]}"
    onb = client_http.post(
        "/api/clients",
        json={
            "id": cid,
            "pan": "ZZZPK0000Z",
            "name": "Vikram Kulkarni Phase6",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "residential_status": "RESIDENT",
            "assessment_year": "2026-27",
            "is_synthetic_demo": True,
        },
        headers=headers,
    )
    assert onb.status_code == 200, onb.text
    cid = onb.json()["id"]
    case_id = onb.json()["active_case_id"]

    # Upload core Gov Emp 20L files
    f16_a = _upload_pdf(headers, cid, case_id, "FORM_16", GOV_EMP_DIR / "upload_first" / "01_Form_16_Part_A.pdf")
    _upload_pdf(headers, cid, case_id, "FORM_16", GOV_EMP_DIR / "upload_first" / "02_Form_16_Part_B.pdf")
    _upload_pdf(headers, cid, case_id, "FORM_26AS", GOV_EMP_DIR / "follow_up" / "04_Form_26AS_Corrected.pdf")
    _upload_pdf(headers, cid, case_id, "AIS", GOV_EMP_DIR / "upload_first" / "05_AIS.pdf")

    # Individual extracted JSON & Excel exist and download
    ex_json = client_http.get(f"/api/documents/{f16_a['id']}/extracted-json", headers=headers)
    assert ex_json.status_code == 200, ex_json.text
    assert ex_json.json()["document_id"] == f16_a["id"]

    ex_xl = client_http.get(f"/api/documents/{f16_a['id']}/extracted-excel", headers=headers)
    assert ex_xl.status_code == 200, ex_xl.text
    assert len(ex_xl.content) > 1000

    # Validation, Reconciliation, and Tax Computation stage reports stream actual local files
    val_res = client_http.get(f"/api/export/validation-report/{cid}?case_id={case_id}", headers=headers)
    assert val_res.status_code == 200, val_res.text
    assert "financial_validation" in val_res.json()

    rec_res = client_http.get(f"/api/export/reconciliation-report/{cid}?case_id={case_id}", headers=headers)
    assert rec_res.status_code == 200, rec_res.text
    assert "reconciliation" in rec_res.json()

    tax_res = client_http.get(f"/api/export/tax-computation-report/{cid}?case_id={case_id}", headers=headers)
    assert tax_res.status_code == 200, tax_res.text
    assert "tax_computation" in tax_res.json()
    assert tax_res.json()["tax_computation"]["assessment_year"] == "2026-27"

    # Resolve any open reconciliation rows then test CA Sign-Off persistence across reload GET /calculate/client/{cid}
    rec_matrix = client_http.get(f"/api/reconcile/client/{cid}?case_id={case_id}", headers=headers).json()
    for row in rec_matrix.get("rows", []):
        if not row.get("is_resolved"):
            r_res = client_http.patch(
                f"/api/reconcile/client/{cid}/rows/{row['id']}",
                headers=headers,
                json={
                    "action": "ACCEPT_CLIENT_DOCUMENT",
                    "ca_notes": "Phase 6 regression verification",
                    "resolved_value": row.get("form_16_value") or row.get("ais_value") or row.get("form_26as_value") or 0.0,
                    "case_id": case_id,
                },
            )
            assert r_res.status_code == 200, r_res.text
    signoff_res = client_http.post(
        f"/api/calculate/client/{cid}/sign-off",
        headers=headers,
        json={
            "chosen_regime": "NEW_REGIME_115BAC",
            "verification_notes": "Approved AY 2026-27 regression check",
            "case_id": case_id,
        },
    )
    assert signoff_res.status_code == 200, signoff_res.text
    after_reload_tax = client_http.get(f"/api/calculate/client/{cid}?case_id={case_id}", headers=headers)
    assert after_reload_tax.status_code == 200, after_reload_tax.text
    assert after_reload_tax.json()["ca_sign_off_status"] == "CA_APPROVED"
    assert after_reload_tax.json()["ca_notes"] == "Approved AY 2026-27 regression check"

    # Insights JSON & PDF persist to 08_financial_insights/
    ins_json_res = client_http.get(f"/api/insights/client/{cid}/report-json?case_id={case_id}", headers=headers)
    assert ins_json_res.status_code == 200, ins_json_res.text
    ins_data = ins_json_res.json()
    assert ins_data["client_id"] == cid
    assert ins_data["status"] == "READY"

    ins_pdf_res = client_http.get(f"/api/insights/client/{cid}/report-pdf?case_id={case_id}", headers=headers)
    assert ins_pdf_res.status_code == 200, ins_pdf_res.text
    assert ins_pdf_res.headers.get("content-type") == "application/pdf"
    pdf_doc = fitz.open(stream=ins_pdf_res.content, filetype="pdf")
    full_txt = "\n".join(page.get_text("text") for page in pdf_doc)
    assert "DEMO DATA" in full_txt
    assert "Vikram Kulkarni Phase6" in full_txt

    with SessionLocal() as db:
        rows = (
            db.query(DBGeneratedArtifact)
            .filter(DBGeneratedArtifact.client_id == cid, DBGeneratedArtifact.stage_folder == "08_financial_insights")
            .all()
        )
        types = {r.artifact_type for r in rows}
        assert "ANNUAL_INSIGHTS_JSON" in types
        assert "ANNUAL_INSIGHTS_PDF" in types
        for r in rows:
            assert os.path.exists(r.storage_path)

    # Cross-firm RBAC check
    firm_b_headers = _register_second_firm("p6-isolation")
    assert client_http.get(f"/api/export/validation-report/{cid}", headers=firm_b_headers).status_code in (403, 404)
    assert client_http.get(f"/api/insights/client/{cid}/report-pdf", headers=firm_b_headers).status_code in (403, 404)


def test_firm_synthetic_test_client_persists_in_directory_while_demo_showcase_stays_isolated():
    """Firm-onboarded is_synthetic_demo=True taxpayers remain listed in /api/clients, while bootstrap demo showcase rows stay isolated."""
    firm_headers = _register_second_firm("p6-synth-persist")

    create_res = client_http.post(
        "/api/clients",
        headers=firm_headers,
        json={
            "pan": "ZZZPK1111Z",
            "name": "Vikram Test Client",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "category": "SALARIED",
            "email": "vikram.test@example.invalid",
            "is_synthetic_demo": True,
        },
    )
    assert create_res.status_code == 200, create_res.text

    boot_res = client_http.post("/api/demo/bootstrap?case_key=01_salary", headers=firm_headers)
    assert boot_res.status_code == 200, boot_res.text

    list_res = client_http.get("/api/clients", headers=firm_headers)
    assert list_res.status_code == 200, list_res.text
    pans_live = {c["pan"] for c in list_res.json()}
    assert "ZZZPK1111Z" in pans_live
    assert all(not p.startswith("DEMO-") for p in pans_live)

    queue_res = client_http.get("/api/firm/operations/queue?demo_mode=false", headers=firm_headers)
    assert queue_res.status_code == 200, queue_res.text
    assert queue_res.json()["summary"]["total_customers"] >= 1
    queue_pans = [item["client_pan"] for item in queue_res.json()["items"]]
    assert "ZZZPK1111Z" in queue_pans
    assert "DEMO-01" not in queue_pans

