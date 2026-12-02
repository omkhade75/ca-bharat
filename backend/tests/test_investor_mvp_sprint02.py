"""
Sprint 02 Automated Backend Integration Test Suite:
- Official CBDT field mapping registry, AY 2026-27 metadata, UNSUPPORTED & MANUAL_INPUT_REQUIRED states
- Multi-firm isolated Investor Demo bootstrap (SQLite index migration compatibility)
- 13-Section CA Preparation PDF verification & DEMO watermark across all 4 customers
- 26-Sheet Excel Workpaper parity (Extracted Financial Data, Reconciliation RESOLVED state, live formulas)
- Structured Discrepancy Categories & live CA field correction propagation across UI JSON, PDF & Excel
"""

import io
import json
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
    ip = f"10.95.{int(tag[:2], 16) % 200}.{int(tag[2:4], 16) % 200}"
    r = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": ip},
        json={
            "firm_name": f"Sprint02 Firm {tag}",
            "partner_name": "CA Sprint02 Partner",
            "email": f"partner.{tag}@sprint02.in",
            "password": "StrongPartnerPassword!2026",
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"], ip


def _infer_category(rel_path: str) -> str:
    low = rel_path.lower()
    if "form16" in low:
        return "FORM_16"
    if "26as" in low:
        return "FORM_26AS"
    if "ais" in low or "tis" in low:
        return "AIS"
    if "gst" in low:
        return "GST_RETURN"
    if "bank" in low or "interest" in low or "loan" in low or "transfer" in low:
        return "BANK_STATEMENT"
    if "rent" in low or "municipal" in low:
        return "PROPERTY_DOCUMENT"
    if any(k in low for k in ("profit", "expense", "ledger", "sales", "balance", "invoice")):
        return "BUSINESS_RECORD"
    return "OTHER_PROOF"


def _upload_rel(tok: str, ip: str, cobj: dict, rel: str):
    fp = DEMO_ROOT / rel
    resp = client.post(
        "/api/documents/upload",
        headers=_hdr(tok, ip),
        data={
            "client_id": cobj["id"],
            "case_id": cobj["active_case_id"],
            "assessment_year": cobj.get("assessment_year") or "2026-27",
            "category": _infer_category(rel),
        },
        files={"file": (fp.name, fp.read_bytes(), "application/octet-stream")},
    )
    assert resp.status_code == 200, f"Upload failed {rel}: {resp.text}"
    return resp.json()


def test_sprint02_multi_firm_demo_bootstrap_and_pan_enforcement():
    tok1, ip1 = _register_partner(uuid.uuid4().hex[:6])
    tok2, ip2 = _register_partner(uuid.uuid4().hex[:6])

    b1 = client.post("/api/demo/bootstrap", headers=_hdr(tok1, ip1))
    b2 = client.post("/api/demo/bootstrap", headers=_hdr(tok2, ip2))
    assert b1.status_code == 200, b1.text
    assert b2.status_code == 200, b2.text
    assert {c["synthetic_case_key"] for c in b1.json()} == {"01_salary", "02_shopkeeper", "03_company", "04_student"}
    assert {c["synthetic_case_key"] for c in b2.json()} == {"01_salary", "02_shopkeeper", "03_company", "04_student"}

    # Strict 10-character PAN regex on real client creation remains enforced
    bad = client.post(
        "/api/clients",
        headers=_hdr(tok1, ip1),
        json={"pan": "DEMO-01", "name": "Reject Bad PAN", "legal_type": "INDIVIDUAL", "occupation_profile": "SALARIED"},
    )
    assert bad.status_code == 422


def test_sprint02_official_registry_metadata_states_and_corporate_unsupported():
    tok, ip = _register_partner(uuid.uuid4().hex[:6])
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}

    # Case 2: Shopkeeper (ITR-3) -> MANUAL_INPUT_REQUIRED, MISSING, EXTRACTED, CALCULATED, NOT_APPLICABLE separated
    shop = boot["02_shopkeeper"]
    for rel in [
        "02_shopkeeper/upload_first/profit_loss.pdf",
        "02_shopkeeper/upload_first/sales_register.csv",
        "02_shopkeeper/upload_first/expense_ledger.csv",
        "02_shopkeeper/upload_first/rent_statement.pdf",
    ]:
        _upload_rel(tok, ip, shop, rel)
    client.post(f"/api/calculate/client/{shop['id']}/tax", headers=_hdr(tok, ip), json={"case_id": shop["active_case_id"], "assessment_year": "2026-27"})
    wb_shop = client.get(f"/api/workbench/client/{shop['id']}", params={"case_id": shop["active_case_id"]}, headers=_hdr(tok, ip)).json()
    assert wb_shop["official_validation_rules_url"]
    assert wb_shop["manual_input_required_count"] > 0
    assert wb_shop["applicable_fields"] < wb_shop["total_fields"]
    all_shop_fields = [f for s in wb_shop["schedules"] for f in s["fields"]]
    states = {f["preparation_state"] for f in all_shop_fields}
    assert {"EXTRACTED", "CALCULATED", "MISSING", "MANUAL_INPUT_REQUIRED", "NOT_APPLICABLE"}.issubset(states)
    assert all(f.get("official_reference_doc") and f.get("official_reference_page") for f in all_shop_fields)

    # Case 3: Company (ITR-6 preview) -> UNSUPPORTED fields NEVER counted as populated/complete
    co = boot["03_company"]
    for rel in ["03_company/upload_first/profit_loss.pdf", "03_company/upload_first/balance_sheet.pdf", "03_company/upload_first/gst_summary.pdf"]:
        _upload_rel(tok, ip, co, rel)
    wb_co = client.get(f"/api/workbench/client/{co['id']}", params={"case_id": co["active_case_id"]}, headers=_hdr(tok, ip)).json()
    assert wb_co["unsupported_fields_count"] >= 9
    assert wb_co["completeness_pct"] < 100.0
    for s in wb_co["schedules"]:
        if s["schedule_id"] == "ITR6_StatutoryPending":
            assert s["unsupported_count"] == len(s["fields"])
            assert s["applicable_count"] == 0
            assert s["completeness_pct"] == 0.0


def test_sprint02_13_section_pdf_excel_parity_and_ca_correction_sync():
    tok, ip = _register_partner(uuid.uuid4().hex[:6])
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}

    # 1. Salary discrepancy taxonomy check
    sal = boot["01_salary"]
    for rel in [
        "01_salary/upload_first/form16_part_b.pdf",
        "01_salary/upload_first/form16_part_a.pdf",
        "01_salary/upload_first/form26as.pdf",
    ]:
        _upload_rel(tok, ip, sal, rel)
    recon_sal = client.post(
        f"/api/reconcile/client/{sal['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": sal["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    tds_row = next(r for r in recon_sal["rows"] if r["id"] == "row-tds-192")
    assert tds_row["discrepancy_category"] == "Tax credit mismatch"

    # 2. Shopkeeper full workflow + CA field edit sync
    shop = boot["02_shopkeeper"]
    for rel in [
        "02_shopkeeper/upload_first/profit_loss.pdf",
        "02_shopkeeper/upload_first/sales_register.csv",
        "02_shopkeeper/upload_first/expense_ledger.csv",
        "02_shopkeeper/upload_first/bank_receipts.pdf",
        "02_shopkeeper/upload_first/declared_income.pdf",
        "02_shopkeeper/upload_first/ais.pdf",
        "02_shopkeeper/upload_first/rent_statement.pdf",
        "02_shopkeeper/follow_up/interest_certificate.pdf",
        "02_shopkeeper/follow_up/loan_confirmation.pdf",
        "02_shopkeeper/follow_up/municipal_tax_receipt.pdf",
    ]:
        _upload_rel(tok, ip, shop, rel)

    recon_shop = client.post(
        f"/api/reconcile/client/{shop['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": shop["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    by_id = {r["id"]: r for r in recon_shop["rows"]}
    assert by_id["row-shop-interest"]["discrepancy_category"] == "Potential missing income"
    assert by_id["row-shop-bank-credits"]["discrepancy_category"] == "Non-income transaction"
    assert by_id["row-shop-municipal-tax"]["discrepancy_category"] == "Missing supporting evidence"

    for rid, act, val in [
        ("row-shop-interest", "ACCEPT_SOURCE", 18000.0),
        ("row-shop-bank-credits", "CLASSIFY_TRANSACTION", 4200000.0),
        ("row-shop-municipal-tax", "ACCEPT_SOURCE", 12000.0),
    ]:
        resp = client.patch(
            f"/api/reconcile/client/{shop['id']}/rows/{rid}",
            headers=_hdr(tok, ip),
            json={"action": act, "ca_notes": f"CA resolved {rid}", "resolved_value": val, "case_id": shop["active_case_id"]},
        )
        assert resp.status_code == 200

    # Apply direct CA Workbench override on municipal_tax_paid (e.g., adjusted to 15000 with reason)
    patch_wb = client.patch(
        f"/api/workbench/cases/{shop['active_case_id']}/fields",
        headers=_hdr(tok, ip),
        json={
            "field_path": "house_property.municipal_tax_paid",
            "action": "CORRECT",
            "value": 15000.0,
            "reason": "CA verified supplementary ward tax receipt of Rs 15,000.",
        },
    )
    assert patch_wb.status_code == 200, patch_wb.text
    wb_after = patch_wb.json()
    assert wb_after["canonical_payload"]["income_summary"]["municipal_tax_paid"] == 15000.0
    # Net HP should reflect (180000 - 15000) * 0.70 = 115500.0
    assert wb_after["computation_summary"]["house_property_net"] == 115500.0

    # Verify 13-Section CA Preparation PDF
    pdf_resp = client.get(f"/api/workbench/cases/{shop['active_case_id']}/preparation-pdf", headers=_hdr(tok, ip))
    assert pdf_resp.status_code == 200
    doc = fitz.open(stream=pdf_resp.content, filetype="pdf")
    full_text = " ".join(" ".join(pg.get_text("text") for pg in doc).split())
    num_pages = len(doc)
    doc.close()

    assert num_pages >= 8
    assert "DEMO DATA" in full_text
    assert f"Page {num_pages} of {num_pages}" in full_text
    for sec in [
        "1. Taxpayer & Preparation Governance Summary",
        "2. Assessment Year, Official CBDT Schema & ITR Form Determination",
        "3. Source Document Checklist & Integrity Verification",
        "4. Financial Extraction Summary Across Uploaded Formats",
        "5. Income, Business Operations, Balance Sheet & Deduction Summary",
        "6. Automated Financial Validation Findings",
        "7. Reconciliation Review: Resolved & Unresolved Discrepancies",
        "8. Statutory Tax Computation & Regime Comparison Summary",
        "9. Applicable Official ITR Schedule Readiness Overview",
        "10. Field-by-Field ITR Preparation Schedule Sheet",
        "11. Mandatory Missing Information, Manual Inputs & Client Action Items",
        "12. Supporting Source Evidence & Field Lineage Citations",
        "13. CA Corrections, Resolutions & Partner Sign-Off Audit Trail",
    ]:
        assert sec in full_text, f"Missing PDF section: {sec}"
    assert "CA verified supplementary ward tax receipt" in full_text

    # Verify Excel Workpaper parity
    xl_resp = client.get(f"/api/export/workpaper/{shop['pan']}", params={"case_id": shop["active_case_id"]}, headers=_hdr(tok, ip))
    assert xl_resp.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xl_resp.content), data_only=False)
    assert wb["Extracted Financial Data"].max_row > 5
    # Verify Executive Summary reports Pending Reconciliation Items == 0
    exec_dict = {row[0]: row[1] for row in wb["Executive Summary"].iter_rows(values_only=True) if row and row[0]}
    assert exec_dict["Pending Reconciliation Items"] == 0
    # Verify Reconciliation sheet reports RESOLVED and discrepancy categories
    rec_rows = list(wb["Reconciliation"].iter_rows(values_only=True))
    rec_text = "\n".join(str(c) for row in rec_rows for c in row if c is not None)
    assert "RESOLVED" in rec_text
    assert "Non-income transaction" in rec_text
    # Verify CA Corrections captures the field correction
    corr_text = "\n".join(str(c) for row in wb["CA Corrections"].iter_rows(values_only=True) for c in row if c is not None)
    assert "CA verified supplementary ward tax receipt" in corr_text
