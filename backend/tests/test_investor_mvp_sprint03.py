"""
Sprint 03 Automated Backend Integration Tests:
- Taxpayer-specific head applicability (NOT_APPLICABLE vs MISSING vs genuine zero)
- Concise Field-by-Field Portal Filing Worksheet PDF & DEMO watermark
- Excel Filing Worksheet Tab 2 placement & clean Enum stringification (no NoticeRiskEnum.*)
- Selective per-case Demo Reset (?case_key=01_salary) isolated from other demo & real clients
- Genuine Main Practice Dashboard KPIs & Recent Activity feed (/api/firm/operations/queue)
"""

import io
import uuid
from pathlib import Path

import fitz
import openpyxl
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)
DEMO_ROOT = Path(__file__).resolve().parents[2] / "demo_data" / "CA_Bharat_AI_Demo_Data"


def _hdr(token: str, ip: str) -> dict:
    return {"Authorization": f"Bearer {token}", "X-Forwarded-For": ip}


def _register_partner(tag: str) -> tuple[str, str]:
    ip = f"10.96.{int(tag[:2], 16) % 200}.{int(tag[2:4], 16) % 200}"
    r = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": ip},
        json={
            "firm_name": f"Sprint03 Firm {tag}",
            "partner_name": "CA Sprint03 Partner",
            "email": f"partner.{tag}@sprint03.in",
            "password": "StrongPartnerPassword!2026",
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"], ip


def _upload_rel(tok: str, ip: str, cobj: dict, rel: str, cat: str):
    fp = DEMO_ROOT / rel
    resp = client.post(
        "/api/documents/upload",
        headers=_hdr(tok, ip),
        data={
            "client_id": cobj["id"],
            "case_id": cobj["active_case_id"],
            "assessment_year": cobj.get("assessment_year") or "2026-27",
            "category": cat,
        },
        files={"file": (fp.name, fp.read_bytes(), "application/octet-stream")},
    )
    assert resp.status_code == 200, f"Upload failed {rel}: {resp.text}"
    return resp.json()


def test_sprint03_taxpayer_applicability_and_missing_vs_zero():
    tok, ip = _register_partner(uuid.uuid4().hex[:6])
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}

    # 1. Salaried case (01_salary): HP municipal tax should be NOT_APPLICABLE (not false MISSING)
    sal = boot["01_salary"]
    _upload_rel(tok, ip, sal, "01_salary/upload_first/form16_part_b.pdf", "FORM_16")
    wb_sal = client.get(f"/api/workbench/client/{sal['id']}", params={"case_id": sal["active_case_id"]}, headers=_hdr(tok, ip)).json()
    sal_fields = {f["field_path"]: f for s in wb_sal["schedules"] for f in s["fields"]}
    assert sal_fields["salary.salary_17_1"]["preparation_state"] == "EXTRACTED"
    assert sal_fields["salary.salary_17_1"]["effective_value"] == 960000.0
    assert sal_fields["house_property.municipal_tax_paid"]["preparation_state"] == "NOT_APPLICABLE"

    # 2. Shopkeeper (02_shopkeeper): salary.* must be NOT_APPLICABLE; HP municipal_tax missing until receipt uploaded
    shop = boot["02_shopkeeper"]
    _upload_rel(tok, ip, shop, "02_shopkeeper/upload_first/profit_loss.pdf", "BUSINESS_RECORD")
    _upload_rel(tok, ip, shop, "02_shopkeeper/upload_first/rent_statement.pdf", "PROPERTY_DOCUMENT")
    wb_shop_pre = client.get(f"/api/workbench/client/{shop['id']}", params={"case_id": shop["active_case_id"]}, headers=_hdr(tok, ip)).json()
    shop_pre = {f["field_path"]: f for s in wb_shop_pre["schedules"] for f in s["fields"]}
    assert shop_pre["salary.salary_17_1"]["preparation_state"] == "NOT_APPLICABLE"
    assert shop_pre["house_property.municipal_tax_paid"]["preparation_state"] == "MISSING"

    # Upload municipal tax receipt + verify/reconcile -> now populated 12000 (not MISSING)
    _upload_rel(tok, ip, shop, "02_shopkeeper/follow_up/municipal_tax_receipt.pdf", "PROPERTY_DOCUMENT")
    client.post(f"/api/reconcile/client/{shop['id']}/run", headers=_hdr(tok, ip), json={"case_id": shop["active_case_id"], "assessment_year": "2026-27"})
    client.patch(
        f"/api/reconcile/client/{shop['id']}/rows/row-shop-municipal-tax",
        headers=_hdr(tok, ip),
        json={"action": "ACCEPT_SOURCE", "ca_notes": "Municipal receipt verified", "resolved_value": 12000.0, "case_id": shop["active_case_id"]},
    )
    wb_shop_post = client.get(f"/api/workbench/client/{shop['id']}", params={"case_id": shop["active_case_id"]}, headers=_hdr(tok, ip)).json()
    shop_post = {f["field_path"]: f for s in wb_shop_post["schedules"] for f in s["fields"]}
    assert shop_post["house_property.municipal_tax_paid"]["preparation_state"] in ("EXTRACTED", "CA_CONFIRMED")
    assert shop_post["house_property.municipal_tax_paid"]["effective_value"] == 12000.0

    # 3. Student / Freelancer (04_student): both salary.* and house_property.* must be NOT_APPLICABLE
    stu = boot["04_student"]
    _upload_rel(tok, ip, stu, "04_student/upload_first/bank_transactions.csv", "BANK_STATEMENT")
    wb_stu = client.get(f"/api/workbench/client/{stu['id']}", params={"case_id": stu["active_case_id"]}, headers=_hdr(tok, ip)).json()
    stu_fields = {f["field_path"]: f for s in wb_stu["schedules"] for f in s["fields"]}
    assert stu_fields["salary.salary_17_1"]["preparation_state"] == "NOT_APPLICABLE"
    assert stu_fields["house_property.municipal_tax_paid"]["preparation_state"] == "NOT_APPLICABLE"


def test_sprint03_concise_filing_worksheet_pdf_and_excel_tab2():
    tok, ip = _register_partner(uuid.uuid4().hex[:6])
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}

    sal = boot["01_salary"]
    _upload_rel(tok, ip, sal, "01_salary/upload_first/form16_part_b.pdf", "FORM_16")
    _upload_rel(tok, ip, sal, "01_salary/upload_first/form16_part_a.pdf", "FORM_16")
    _upload_rel(tok, ip, sal, "01_salary/upload_first/form26as.pdf", "FORM_26AS")
    client.post(f"/api/reconcile/client/{sal['id']}/run", headers=_hdr(tok, ip), json={"case_id": sal["active_case_id"], "assessment_year": "2026-27"})
    client.post(f"/api/calculate/client/{sal['id']}/tax", headers=_hdr(tok, ip), json={"case_id": sal["active_case_id"], "assessment_year": "2026-27"})

    # 1. Verify concise Filing Worksheet PDF
    fw_resp = client.get(f"/api/workbench/cases/{sal['active_case_id']}/filing-worksheet-pdf", headers=_hdr(tok, ip))
    assert fw_resp.status_code == 200, fw_resp.text
    doc = fitz.open(stream=fw_resp.content, filetype="pdf")
    text = " ".join(" ".join(p.get_text("text") for p in doc).split())
    doc.close()
    assert "CONCISE FIELD-BY-FIELD PORTAL FILING WORKSHEET" in text
    assert "DEMO DATA" in text
    assert "(Portal: 960000)" in text
    assert "https://www.incometax.gov.in/iec/foportal/" in text

    # 2. Verify Excel Tab 2 == Filing Worksheet and zero Enum.* leaks
    xl_resp = client.get(f"/api/export/workpaper/{sal['pan']}", params={"case_id": sal["active_case_id"]}, headers=_hdr(tok, ip))
    assert xl_resp.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xl_resp.content), data_only=False)
    assert wb.sheetnames[0] == "Executive Summary"
    assert wb.sheetnames[1] == "Filing Worksheet"
    fw_text = "\n".join(str(c) for r in wb["Filing Worksheet"].iter_rows(values_only=True) for c in r if c is not None)
    assert "960000" in fw_text
    rec_text = "\n".join(str(c) for r in wb["Reconciliation"].iter_rows(values_only=True) for c in r if c is not None)
    assert "Enum." not in rec_text
    assert "Enum." not in fw_text
    for sheet_name in wb.sheetnames:
        sheet_text = "\n".join(str(c) for r in wb[sheet_name].iter_rows(values_only=True) for c in r if c is not None)
        assert "Enum." not in sheet_text, f"Enum leak in sheet {sheet_name}"


def test_sprint03_per_case_demo_reset_and_dashboard_summary():
    tok, ip = _register_partner(uuid.uuid4().hex[:6])

    # Create a real non-demo client to ensure strict isolation
    real_c = client.post(
        "/api/clients",
        headers=_hdr(tok, ip),
        json={
            "id": f"cli-real-{uuid.uuid4().hex[:6]}",
            "pan": "REALP9999K",
            "name": "Real Client Preservation",
            "category": "Individual - Salaried",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
        },
    )
    assert real_c.status_code == 200, real_c.text

    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}
    _upload_rel(tok, ip, boot["01_salary"], "01_salary/upload_first/form16_part_b.pdf", "FORM_16")
    _upload_rel(tok, ip, boot["02_shopkeeper"], "02_shopkeeper/upload_first/profit_loss.pdf", "BUSINESS_RECORD")

    # Verify Dashboard KPIs & Recent Activity reflect partial vs none document completeness accurately
    q_before = client.get("/api/firm/operations/queue", headers=_hdr(tok, ip)).json()
    s_before = q_before["summary"]
    assert s_before["total_customers"] >= 5
    assert s_before["active_tax_cases"] >= 5
    for key in (
        "total_customers",
        "active_tax_cases",
        "docs_awaiting_extraction",
        "cases_with_missing_docs",
        "cases_with_no_docs",
        "cases_with_partial_docs",
        "cases_requiring_doc_review_or_replacement",
        "cases_with_all_required_docs",
        "cases_with_recon_discrepancies",
        "cases_with_prepared_workpapers",
        "awaiting_partner_review",
    ):
        assert key in s_before
    # Both 01_salary (1/3 required) and 02_shopkeeper (1/3 required) are PARTIALLY_RECEIVED -> still counted in cases_with_missing_docs
    assert s_before["cases_with_partial_docs"] == 2
    assert s_before["cases_with_no_docs"] == 3
    assert s_before["cases_with_missing_docs"] == 5
    assert s_before["cases_with_all_required_docs"] == 0
    assert len(q_before.get("recent_activity") or []) >= 1

    # Complete remaining required categories for 01_salary -> transitions PARTIALLY_RECEIVED -> ALL_REQUIRED_RECEIVED
    _upload_rel(tok, ip, boot["01_salary"], "01_salary/upload_first/form26as.pdf", "FORM_26AS")
    _upload_rel(tok, ip, boot["01_salary"], "01_salary/upload_first/ais.pdf", "AIS")
    q_sal_complete = client.get("/api/firm/operations/queue", headers=_hdr(tok, ip)).json()
    sal_row = next(it for it in q_sal_complete["items"] if it["client_id"] == boot["01_salary"]["id"])
    assert sal_row["document_completeness_status"] == "ALL_REQUIRED_RECEIVED"
    assert sal_row["missing_required_docs_count"] == 0
    assert q_sal_complete["summary"]["cases_with_all_required_docs"] == 1
    assert q_sal_complete["summary"]["cases_with_partial_docs"] == 1
    assert q_sal_complete["summary"]["cases_with_missing_docs"] == 4

    # Flag 01_salary Form 26AS as REJECTED -> case transitions to REPLACEMENT_OR_REVIEW_REQUIRED
    sal_docs_before = client.get(f"/api/documents/client/{boot['01_salary']['id']}", headers=_hdr(tok, ip)).json()
    f26_doc = next(d for d in sal_docs_before if "26as" in d["filename"].lower())
    rej_resp = client.patch(
        f"/api/documents/{f26_doc['id']}/status",
        headers=_hdr(tok, ip),
        json={"ca_review_status": "REJECTED", "review_notes": "Low scan legibility, request replacement"},
    )
    assert rej_resp.status_code == 200, rej_resp.text
    q_sal_rej = client.get("/api/firm/operations/queue", headers=_hdr(tok, ip)).json()
    sal_row_rej = next(it for it in q_sal_rej["items"] if it["client_id"] == boot["01_salary"]["id"])
    assert sal_row_rej["document_completeness_status"] == "REPLACEMENT_OR_REVIEW_REQUIRED"
    assert sal_row_rej["docs_requiring_replacement_count"] == 1
    assert q_sal_rej["summary"]["cases_requiring_doc_review_or_replacement"] == 1
    assert q_sal_rej["summary"]["cases_with_missing_docs"] == 5

    # Reset ONLY 01_salary
    reset_resp = client.post("/api/demo/reset", params={"case_key": "01_salary"}, headers=_hdr(tok, ip))
    assert reset_resp.status_code == 200, reset_resp.text

    # Assert 01_salary docs wiped (NONE_RECEIVED), 02_shopkeeper docs preserved (PARTIALLY_RECEIVED), REAL client untouched
    d1 = client.get(f"/api/documents/client/{boot['01_salary']['id']}", headers=_hdr(tok, ip)).json()
    d2 = client.get(f"/api/documents/client/{boot['02_shopkeeper']['id']}", headers=_hdr(tok, ip)).json()
    assert len(d1) == 0
    assert len(d2) == 1
    q_after = client.get("/api/firm/operations/queue", headers=_hdr(tok, ip)).json()
    assert q_after["summary"]["cases_with_no_docs"] == 4
    assert q_after["summary"]["cases_with_partial_docs"] == 1
    assert q_after["summary"]["cases_with_missing_docs"] == 5
    assert q_after["summary"]["cases_with_prepared_workpapers"] == 1

    real_list = client.get("/api/clients", headers=_hdr(tok, ip)).json()
    assert any(c["pan"] == "REALP9999K" for c in real_list)
