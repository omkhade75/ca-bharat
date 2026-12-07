"""
Phase 07 Task 2 — V3 Additional Customer Scenarios End-to-End Acceptance Tests
Tests 4 complete V3 customer packs (zero qa_expected runtime loading):
  - Customer 2: Shopkeeper / Proprietor (02_shopkeeper — Amit Patil -> ITR-3)
  - Customer 3: Freelancer / Student (04_student — Rohan Deshmukh -> ITR-3)
  - Customer 4: Private Limited Company (03_company — Apex Technologies Demo Pvt Ltd -> ITR-6 preview, individual slabs BLOCKED)
  - Customer 5: Farmer (05_farmer — Suresh Jadhav -> Sec 10(1) separated, ITR-2 conditional)

After extraction & pipeline completion, runs an offline comparison against qa_expected/*.json
and writes synthetic-only comparison artifacts to investor_demo_evidence/core_backend_final/.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))
from app.main import app


client_http = TestClient(app)
V3_DIR = Path(__file__).resolve().parent / "fixtures" / "v3_document_database" / "CA_Bharat_AI_Document_Database_V3"
EVIDENCE_DIR = Path(__file__).resolve().parents[2] / "investor_demo_evidence" / "core_backend_final" / "v3_customers_acceptance"
COMP_PATH = EVIDENCE_DIR.parent / "v3_extraction_comparison.json"


def _register_firm(tag: str) -> dict:
    from app.api.routes_auth import _ENDPOINT_BUCKETS
    _ENDPOINT_BUCKETS.clear()
    res = client_http.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Phase7 V3 Audit {tag}",
            "partner_name": "CA V3 Partner",
            "email": f"p7-{tag}-{uuid.uuid4().hex[:6]}@v3audit.test",
            "password": "StrongPassword#123",
        },
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _upload_and_extract(headers: dict, cid: str, case_id: str, category: str, path: Path) -> dict:
    with open(path, "rb") as fh:
        up = client_http.post(
            "/api/documents/upload",
            data={"client_id": cid, "case_id": case_id, "category": category, "assessment_year": "AY 2026-27"},
            files={"file": (path.name, fh, "application/pdf")},
            headers=headers,
        )
    assert up.status_code == 200, f"Upload failed {path.name}: {up.text}"
    doc = up.json()
    ex = client_http.post(f"/api/documents/{doc['id']}/extract", headers=headers)
    assert ex.status_code == 200, f"Extract failed {path.name}: {ex.text}"
    return ex.json()


def _infer_upload_category(path: Path) -> str:
    low = path.name.lower()
    if "ais" == path.stem.lower():
        return "AIS"
    if "tis" == path.stem.lower():
        return "TIS"
    if "form_26as" in low:
        return "FORM_26AS"
    if "form16a" in low:
        return "FORM_16A"
    if "bank_statement" in low:
        return "BANK_STATEMENT"
    if "profit_loss" in low or "balance_sheet" in low or "gstr" in low:
        return "BUSINESS_RECORD"
    return "OTHER_PROOF"


def _save_customer_artifacts(sub_name: str, headers: dict, cid: str, case_id: str, sample_doc_id: str):
    out_dir = EVIDENCE_DIR / sub_name
    out_dir.mkdir(parents=True, exist_ok=True)
    for fn, url in (
        ("validation_report.json", f"/api/export/validation-report/{cid}?case_id={case_id}"),
        ("reconciliation_report.json", f"/api/export/reconciliation-report/{cid}?case_id={case_id}"),
        ("tax_computation_report.json", f"/api/export/tax-computation-report/{cid}?case_id={case_id}"),
        ("itr_evaluation.json", f"/api/itr/client/{cid}?case_id={case_id}"),
        ("sample_extracted.json", f"/api/documents/{sample_doc_id}/extracted-json"),
    ):
        resp = client_http.get(url, headers=headers)
        if resp.status_code == 200:
            (out_dir / fn).write_text(json.dumps(resp.json(), indent=2), encoding="utf-8")
    xl = client_http.get(f"/api/documents/{sample_doc_id}/extracted-excel", headers=headers)
    if xl.status_code == 200:
        (out_dir / "sample_extracted.xlsx").write_bytes(xl.content)


def _record_comparison(key: str, data: dict):
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    existing = {}
    if COMP_PATH.exists():
        try:
            existing = json.loads(COMP_PATH.read_text(encoding="utf-8"))
        except Exception:
            existing = {}
    existing[key] = data
    COMP_PATH.write_text(json.dumps(existing, indent=2), encoding="utf-8")


def test_phase7_v3_shopkeeper_itr3():
    hdr_shop = _register_firm("shopkeeper")
    onb_shop = client_http.post(
        "/api/clients",
        json={
            "id": f"cli-v3-shop-{uuid.uuid4().hex[:6]}",
            "pan": "TESTP0002A",
            "name": "Amit Patil",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SHOPKEEPER_RETAIL",
            "residential_status": "RESIDENT",
            "assessment_year": "2026-27",
            "is_synthetic_demo": True,
        },
        headers=hdr_shop,
    )
    assert onb_shop.status_code == 200, onb_shop.text
    cid_shop = onb_shop.json()["id"]
    case_shop = onb_shop.json()["active_case_id"]

    shop_dir = V3_DIR / "02_shopkeeper"
    shop_doc_ids = []
    pnl_doc_id = None
    for f in sorted((shop_dir / "upload_first").glob("*.pdf")):
        res = _upload_and_extract(hdr_shop, cid_shop, case_shop, _infer_upload_category(f), f)
        shop_doc_ids.append(res["id"])
        if f.name == "profit_loss.pdf":
            pnl_doc_id = res["id"]
    for f in sorted((shop_dir / "follow_up").glob("*.pdf")):
        res = _upload_and_extract(hdr_shop, cid_shop, case_shop, _infer_upload_category(f), f)
        shop_doc_ids.append(res["id"])

    for did in shop_doc_ids:
        assert client_http.patch(
            f"/api/documents/{did}/status",
            json={"ca_review_status": "VERIFIED", "review_notes": "V3 Shopkeeper verified"},
            headers=hdr_shop,
        ).status_code == 200

    assert client_http.post(f"/api/reconcile/client/{cid_shop}/run", json={"case_id": case_shop, "assessment_year": "2026-27"}, headers=hdr_shop).status_code == 200
    tax_shop = client_http.get(f"/api/calculate/client/{cid_shop}?case_id={case_shop}", headers=hdr_shop)
    assert tax_shop.status_code == 200, tax_shop.text
    tc = tax_shop.json()
    itr_shop = client_http.post(f"/api/itr/client/{cid_shop}/evaluate", json={"case_id": case_shop}, headers=hdr_shop)
    assert itr_shop.status_code == 200, itr_shop.text
    assert itr_shop.json()["form_code"] == "ITR-3"

    xl_shop = client_http.get(f"/api/documents/{pnl_doc_id}/extracted-excel", headers=hdr_shop)
    assert xl_shop.status_code == 200 and len(xl_shop.content) > 1000
    _save_customer_artifacts("02_shopkeeper", hdr_shop, cid_shop, case_shop, pnl_doc_id)

    qa_shop = json.loads((V3_DIR / "qa_expected" / "02_shopkeeper.json").read_text(encoding="utf-8"))
    val_shop = client_http.get(f"/api/export/validation-report/{cid_shop}?case_id={case_shop}", headers=hdr_shop).json()["financial_validation"]
    _record_comparison("02_shopkeeper", {
        "itr_form": itr_shop.json()["form_code"],
        "qa_itr": qa_shop["itr_candidate"],
        "tax_gti": tc["new_regime"]["gross_total_income"],
        "business_financials": tc.get("business_financials"),
        "house_property_details": tc.get("house_property_details"),
        "docs_verified": len(shop_doc_ids),
        "validation_status": val_shop.get("overall_status"),
    })


def test_phase7_v3_freelancer_itr3():
    hdr_stu = _register_firm("freelancer")
    onb_stu = client_http.post(
        "/api/clients",
        json={
            "id": f"cli-v3-stu-{uuid.uuid4().hex[:6]}",
            "pan": "TESTP0004D",
            "name": "Rohan Deshmukh",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "FREELANCER_PROFESSIONAL",
            "residential_status": "RESIDENT",
            "assessment_year": "2026-27",
            "is_synthetic_demo": True,
        },
        headers=hdr_stu,
    )
    assert onb_stu.status_code == 200, onb_stu.text
    cid_stu = onb_stu.json()["id"]
    case_stu = onb_stu.json()["active_case_id"]

    stu_dir = V3_DIR / "04_student"
    stu_doc_ids = []
    sample_stu_id = None
    for f in sorted((stu_dir / "upload_first").glob("*.pdf")):
        res = _upload_and_extract(hdr_stu, cid_stu, case_stu, _infer_upload_category(f), f)
        stu_doc_ids.append(res["id"])
        if f.name == "form16a_Q1.pdf":
            sample_stu_id = res["id"]
    for f in sorted((stu_dir / "follow_up").glob("*.pdf")):
        res = _upload_and_extract(hdr_stu, cid_stu, case_stu, _infer_upload_category(f), f)
        stu_doc_ids.append(res["id"])

    for did in stu_doc_ids:
        assert client_http.patch(
            f"/api/documents/{did}/status",
            json={"ca_review_status": "VERIFIED", "review_notes": "V3 Freelancer verified"},
            headers=hdr_stu,
        ).status_code == 200

    rec_stu = client_http.post(f"/api/reconcile/client/{cid_stu}/run", json={"case_id": case_stu, "assessment_year": "2026-27"}, headers=hdr_stu)
    assert rec_stu.status_code == 200, rec_stu.text
    stu_rows = {r["id"]: r for r in rec_stu.json().get("rows", [])}
    assert "row-tds-194j" in stu_rows
    assert stu_rows["row-tds-194j"]["form_16_value"] == 32000.0
    assert stu_rows["row-tds-194j"]["form_26as_value"] == 32000.0

    tax_stu = client_http.get(f"/api/calculate/client/{cid_stu}?case_id={case_stu}", headers=hdr_stu)
    assert tax_stu.status_code == 200, tax_stu.text
    nr_stu = tax_stu.json()["new_regime"]
    assert nr_stu["tds_tcs_credit"] == 32000.0
    assert abs(nr_stu["gross_total_income"] - 280000.0) < 1.0

    itr_stu = client_http.post(f"/api/itr/client/{cid_stu}/evaluate", json={"case_id": case_stu}, headers=hdr_stu)
    assert itr_stu.status_code == 200, itr_stu.text
    assert itr_stu.json()["form_code"] == "ITR-3"
    _save_customer_artifacts("04_student", hdr_stu, cid_stu, case_stu, sample_stu_id)

    qa_stu = json.loads((V3_DIR / "qa_expected" / "04_student.json").read_text(encoding="utf-8"))
    _record_comparison("04_student", {
        "itr_form": itr_stu.json()["form_code"],
        "qa_itr": qa_stu["itr_candidate"],
        "extracted_gti": nr_stu["gross_total_income"],
        "expected_pgbp_plus_interest": qa_stu["book_profit"] + qa_stu["interest"],
        "tds_credit": nr_stu["tds_tcs_credit"],
        "qa_tds": qa_stu["tds"],
        "docs_verified": len(stu_doc_ids),
    })


def test_phase7_v3_company_itr6_preview():
    hdr_comp = _register_firm("company")
    onb_comp = client_http.post(
        "/api/clients",
        json={
            "id": f"cli-v3-comp-{uuid.uuid4().hex[:6]}",
            "pan": "AAACA0003C",
            "name": "Apex Technologies Demo Pvt Ltd",
            "legal_type": "COMPANY",
            "occupation_profile": "BUSINESS_OWNER",
            "residential_status": "RESIDENT",
            "assessment_year": "2026-27",
            "is_synthetic_demo": True,
        },
        headers=hdr_comp,
    )
    assert onb_comp.status_code == 200, onb_comp.text
    cid_comp = onb_comp.json()["id"]
    case_comp = onb_comp.json()["active_case_id"]

    comp_dir = V3_DIR / "03_company"
    comp_doc_ids = []
    bs_corr_id = None
    for f in sorted((comp_dir / "upload_first").glob("*.pdf")):
        res = _upload_and_extract(hdr_comp, cid_comp, case_comp, _infer_upload_category(f), f)
        comp_doc_ids.append(res["id"])
    for f in sorted((comp_dir / "follow_up").glob("*.pdf")):
        res = _upload_and_extract(hdr_comp, cid_comp, case_comp, _infer_upload_category(f), f)
        comp_doc_ids.append(res["id"])
        if f.name == "balance_sheet_corrected.pdf":
            bs_corr_id = res["id"]

    for did in comp_doc_ids:
        assert client_http.patch(
            f"/api/documents/{did}/status",
            json={"ca_review_status": "VERIFIED", "review_notes": "V3 Company verified"},
            headers=hdr_comp,
        ).status_code == 200

    assert client_http.post(f"/api/reconcile/client/{cid_comp}/run", json={"case_id": case_comp, "assessment_year": "2026-27"}, headers=hdr_comp).status_code == 200
    tax_comp = client_http.get(f"/api/calculate/client/{cid_comp}?case_id={case_comp}", headers=hdr_comp)
    assert tax_comp.status_code == 200, tax_comp.text
    tc_comp = tax_comp.json()
    assert tc_comp["is_corporate_preview"] is True
    assert tc_comp["new_regime"] is None, "Individual slab computation MUST remain blocked for Domestic Company!"
    assert tc_comp["old_regime"] is None
    assert float((tc_comp.get("taxes_paid") or {}).get("total_taxes_paid") or 0.0) == 865000.0

    itr_comp = client_http.post(f"/api/itr/client/{cid_comp}/evaluate", json={"case_id": case_comp}, headers=hdr_comp)
    assert itr_comp.status_code == 200, itr_comp.text
    assert itr_comp.json()["form_code"] == "ITR-6"

    bs_json = client_http.get(f"/api/documents/{bs_corr_id}/extracted-json", headers=hdr_comp).json()
    _save_customer_artifacts("03_company", hdr_comp, cid_comp, case_comp, bs_corr_id)

    qa_comp = json.loads((V3_DIR / "qa_expected" / "03_company.json").read_text(encoding="utf-8"))
    _record_comparison("03_company", {
        "itr_form": itr_comp.json()["form_code"],
        "qa_itr": qa_comp["itr_candidate"],
        "is_corporate_preview": tc_comp["is_corporate_preview"],
        "individual_slabs_blocked": tc_comp["new_regime"] is None and tc_comp["old_regime"] is None,
        "qa_corporate_tax": qa_comp["corporate_tax"],
        "tds_credit": (tc_comp.get("taxes_paid") or {}).get("total_taxes_paid"),
        "qa_customer_tds": qa_comp["customer_tds_credit"],
        "business_financials": tc_comp.get("business_financials"),
        "balance_sheet_financials": tc_comp.get("balance_sheet_financials"),
        "bs_extracted": (bs_json.get("extracted_fields") or {}),
        "qa_total_assets": qa_comp["corrected_total_assets"],
        "docs_verified": len(comp_doc_ids),
    })


def test_phase7_v3_farmer_itr2_agri():
    hdr_farm = _register_firm("farmer")
    onb_farm = client_http.post(
        "/api/clients",
        json={
            "id": f"cli-v3-farm-{uuid.uuid4().hex[:6]}",
            "pan": "TESTP0005E",
            "name": "Suresh Jadhav",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "FARMER",
            "residential_status": "RESIDENT",
            "assessment_year": "2026-27",
            "is_synthetic_demo": True,
        },
        headers=hdr_farm,
    )
    assert onb_farm.status_code == 200, onb_farm.text
    cid_farm = onb_farm.json()["id"]
    case_farm = onb_farm.json()["active_case_id"]

    farm_dir = V3_DIR / "05_farmer"
    farm_doc_ids = []
    land_doc_id = None
    for f in sorted((farm_dir / "upload_first").glob("*.pdf")):
        res = _upload_and_extract(hdr_farm, cid_farm, case_farm, _infer_upload_category(f), f)
        farm_doc_ids.append(res["id"])
        if f.name == "land_and_crop_record_specimen.pdf":
            land_doc_id = res["id"]
    for f in sorted((farm_dir / "follow_up").glob("*.pdf")):
        res = _upload_and_extract(hdr_farm, cid_farm, case_farm, _infer_upload_category(f), f)
        farm_doc_ids.append(res["id"])

    for did in farm_doc_ids:
        assert client_http.patch(
            f"/api/documents/{did}/status",
            json={"ca_review_status": "VERIFIED", "review_notes": "V3 Farmer verified"},
            headers=hdr_farm,
        ).status_code == 200

    rec_farm = client_http.post(f"/api/reconcile/client/{cid_farm}/run", json={"case_id": case_farm, "assessment_year": "2026-27"}, headers=hdr_farm)
    assert rec_farm.status_code == 200, rec_farm.text
    farm_rows = {r["id"]: r for r in rec_farm.json().get("rows", [])}
    assert "row-farmer-crop-sales" in farm_rows
    assert "row-farmer-bank-classification" in farm_rows
    assert farm_rows["row-farmer-crop-sales"]["form_26as_value"] == 600000.0
    assert farm_rows["row-farmer-crop-sales"]["ais_value"] == 384000.0

    tax_farm = client_http.get(f"/api/calculate/client/{cid_farm}?case_id={case_farm}", headers=hdr_farm)
    assert tax_farm.status_code == 200, tax_farm.text
    tc_farm = tax_farm.json()
    agri_fin = tc_farm.get("agricultural_financials") or {}
    assert agri_fin.get("net_agricultural_income") == 384000.0
    assert tc_farm["new_regime"]["gross_total_income"] == 36000.0
    assert agri_fin.get("partial_integration_applicable") is False

    itr_farm = client_http.post(f"/api/itr/client/{cid_farm}/evaluate", json={"case_id": case_farm}, headers=hdr_farm)
    assert itr_farm.status_code == 200, itr_farm.text
    assert itr_farm.json()["form_code"] == "ITR-2"
    _save_customer_artifacts("05_farmer", hdr_farm, cid_farm, case_farm, land_doc_id)

    qa_farm = json.loads((V3_DIR / "qa_expected" / "05_farmer.json").read_text(encoding="utf-8"))
    _record_comparison("05_farmer", {
        "itr_form": itr_farm.json()["form_code"],
        "qa_itr": qa_farm["itr_candidate"],
        "extracted_agri_gross": agri_fin.get("gross_agricultural_receipts"),
        "qa_agri_gross": qa_farm["agricultural_gross"],
        "extracted_net_agri": agri_fin.get("net_agricultural_income"),
        "qa_net_agri": qa_farm["net_agricultural_income"],
        "taxable_non_agri_gti": tc_farm["new_regime"]["gross_total_income"],
        "qa_interest": qa_farm["interest"],
        "crop_loan_excluded": agri_fin.get("crop_loan_excluded"),
        "qa_crop_loan": qa_farm["crop_loan"],
        "docs_verified": len(farm_doc_ids),
    })
