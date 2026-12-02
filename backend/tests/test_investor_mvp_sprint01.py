"""
Sprint 01 Investor MVP Automated Integration, E2E, Excel/PDF & Mutation Test Suite.

Exercises ALL four demo journeys end-to-end against real backend parsers,
financial validators, 3-way reconciliation engine, canonical ITR workbench,
19+7 sheet Excel workpaper generator, Final CA Preparation PDF generator,
and mutates PDF/CSV/XLSX inputs dynamically to guarantee zero hardcoding.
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
QA_EXPECTED = DEMO_ROOT / "qa_expected"


def _hdr(token: str, ip: str = "10.88.1.1") -> dict:
    return {"Authorization": f"Bearer {token}", "X-Forwarded-For": ip}


def _register_partner(suffix: str) -> tuple[str, str, str]:
    ip = f"10.89.{int(suffix[:2], 16) % 200}.{int(suffix[2:4], 16) % 200}"
    reg = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": ip},
        json={
            "firm_name": f"Sprint01 Advisory {suffix}",
            "partner_name": "CA Vikram Partner",
            "email": f"partner.{suffix}@sprint01.in",
            "password": "StrongPartnerPassword!2026",
        },
    )
    assert reg.status_code == 200, reg.text
    return reg.json()["access_token"], reg.json()["firm_id"], ip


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


def _upload_demo_rel(token: str, ip: str, client_obj: dict, rel_path: str, filename_override: str | None = None):
    fpath = DEMO_ROOT / rel_path
    assert fpath.is_file(), f"Missing demo fixture {fpath}"
    fname = filename_override or fpath.name
    resp = client.post(
        "/api/documents/upload",
        headers=_hdr(token, ip),
        data={
            "client_id": client_obj["id"],
            "case_id": client_obj["active_case_id"],
            "assessment_year": client_obj.get("assessment_year") or "2026-27",
            "category": _infer_category(rel_path),
        },
        files={"file": (fname, fpath.read_bytes(), "application/octet-stream")},
    )
    assert resp.status_code == 200, f"Upload failed for {rel_path}: {resp.status_code} {resp.text}"
    return resp.json()


def _upload_bytes(token: str, ip: str, client_id: str, case_id: str, filename: str, raw: bytes, category: str, ay: str = "2026-27"):
    return client.post(
        "/api/documents/upload",
        headers=_hdr(token, ip),
        data={
            "client_id": client_id,
            "case_id": case_id,
            "assessment_year": ay,
            "category": category,
        },
        files={"file": (filename, raw, "application/octet-stream")},
    )


def _find_row(matrix: dict, row_id: str) -> dict:
    for r in matrix.get("rows", []):
        if r.get("id") == row_id:
            return r
    raise AssertionError(f"Expected reconciliation row '{row_id}' not found. Present: {[r.get('id') for r in matrix.get('rows', [])]}")


# ---------------------------------------------------------------------------
# 1. PAN Regex Preservation & Demo Sandbox Isolation
# ---------------------------------------------------------------------------
def test_pan_regex_preserved_and_demo_sandbox_isolated():
    suffix = uuid.uuid4().hex[:6]
    tok, _, ip = _register_partner(suffix)

    # Real client endpoint MUST still reject non-10-char PAN like DEMO-01
    bad_real = client.post(
        "/api/clients",
        headers=_hdr(tok, ip),
        json={
            "pan": "DEMO-01",
            "name": "Invalid Short PAN User",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
        },
    )
    assert bad_real.status_code == 422

    # Manifest excludes qa_expected and sample-file blocks qa_expected traversal
    manifest_resp = client.get("/api/demo/manifest", headers=_hdr(tok, ip))
    assert manifest_resp.status_code == 200
    mfiles = [f["file"] for f in manifest_resp.json()["files"]]
    assert all("qa_expected" not in f for f in mfiles)

    blocked_sample = client.get(
        "/api/demo/sample-file",
        params={"relative_path": "qa_expected/01_salary.json"},
        headers=_hdr(tok, ip),
    )
    assert blocked_sample.status_code == 403

    # Bootstrap isolated synthetic demo clients
    boot = client.post("/api/demo/bootstrap", headers=_hdr(tok, ip))
    assert boot.status_code == 200, boot.text
    by_key = {c["synthetic_case_key"]: c for c in boot.json()}
    assert set(by_key.keys()) == {"01_salary", "02_shopkeeper", "03_company", "04_student"}
    assert all(c["is_synthetic_demo"] is True for c in by_key.values())

    # Initial cases have zero preloaded docs, zero recon items, zero financial figures
    sal = by_key["01_salary"]
    assert client.get(f"/api/documents/client/{sal['id']}", headers=_hdr(tok, ip)).json() == []
    calc_empty = client.post(
        f"/api/calculate/client/{sal['id']}/tax",
        headers=_hdr(tok, ip),
        json={"case_id": sal["active_case_id"], "assessment_year": "2026-27"},
    )
    assert calc_empty.status_code == 200
    assert calc_empty.json()["income_summary"]["gross_total_income"] == 0.0

    # Synthetic demo clients are strictly blocked from official CBDT government JSON download
    blocked_json = client.get(
        f"/api/export/cbdt-json/{sal['pan']}",
        params={"case_id": sal["active_case_id"], "official": True},
        headers=_hdr(tok, ip),
    )
    assert blocked_json.status_code == 403

    # Upload one doc, then reset and confirm clean empty state is restored
    _upload_demo_rel(tok, ip, sal, "01_salary/upload_first/form16_part_b.pdf")
    assert len(client.get(f"/api/documents/client/{sal['id']}", headers=_hdr(tok, ip)).json()) == 1

    reset_resp = client.post("/api/demo/reset", headers=_hdr(tok, ip))
    assert reset_resp.status_code == 200
    by_key_after = {c["synthetic_case_key"]: c for c in reset_resp.json()}
    assert client.get(f"/api/documents/client/{by_key_after['01_salary']['id']}", headers=_hdr(tok, ip)).json() == []


# ---------------------------------------------------------------------------
# 2. All Four Customer Journeys (E2E vs qa_expected Assertions)
# ---------------------------------------------------------------------------
def test_journey_01_salary_end_to_end():
    expected = json.loads((QA_EXPECTED / "01_salary.json").read_text(encoding="utf-8"))
    suffix = uuid.uuid4().hex[:6]
    tok, _, ip = _register_partner(suffix)
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}
    sal = boot["01_salary"]

    for rel in [
        "01_salary/upload_first/form16_part_b.pdf",
        "01_salary/upload_first/form16_part_a.pdf",
        "01_salary/upload_first/form26as.pdf",
        "01_salary/upload_first/ais.pdf",
        "01_salary/upload_first/tis.pdf",
    ]:
        _upload_demo_rel(tok, ip, sal, rel)

    recon1 = client.post(
        f"/api/reconcile/client/{sal['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": sal["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    tds_row = _find_row(recon1, "row-tds-192")
    assert tds_row["source_a_value"] == expected["initial_values"]["form16_tds"]
    assert tds_row["source_b_value"] == expected["initial_values"]["form26as_tds"]
    assert tds_row["signed_difference"] == expected["expected_review_items"][0]["difference_b_minus_a"]
    assert tds_row["is_resolved"] is False

    # Upload corrected Form 26AS & resolve
    _upload_demo_rel(tok, ip, sal, "01_salary/follow_up/corrected_form26as.pdf")
    client.post(
        f"/api/reconcile/client/{sal['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": sal["active_case_id"], "assessment_year": "2026-27"},
    )
    resolved = client.patch(
        f"/api/reconcile/client/{sal['id']}/rows/row-tds-192",
        headers=_hdr(tok, ip),
        json={
            "action": "ACCEPT_SOURCE",
            "ca_notes": "Verified corrected TRACES Form 26AS showing full 48000 credit.",
            "resolved_value": 48000.0,
            "case_id": sal["active_case_id"],
        },
    ).json()
    assert _find_row(resolved, "row-tds-192")["is_resolved"] is True

    calc = client.post(
        f"/api/calculate/client/{sal['id']}/tax",
        headers=_hdr(tok, ip),
        json={"case_id": sal["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    assert calc["income_summary"]["income_salaries"] == expected["after_ca_resolution"]["gross_salary"]
    assert calc["new_regime"]["tds_tcs_credit"] == expected["after_ca_resolution"]["tds_credit"]
    assert "ITR-1" in (calc["selected_itr_form"] or "")

    # Verify Workbench + Prep PDF + 19+7 Excel Workpaper
    wb = client.get(f"/api/workbench/client/{sal['id']}", params={"case_id": sal["active_case_id"]}, headers=_hdr(tok, ip)).json()
    assert "ITR-1" in wb["selected_itr_form"]
    assert wb["computation_summary"]["income_summary"]["gross_total_income"] > 0

    pdf_resp = client.get(f"/api/workbench/cases/{sal['active_case_id']}/preparation-pdf", headers=_hdr(tok, ip))
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    doc = fitz.open(stream=pdf_resp.content, filetype="pdf")
    full_pdf_text = "\n".join(page.get_text("text") for page in doc)
    doc.close()
    assert "INTERNAL CA PREPARATION REFERENCE" in full_pdf_text
    assert sal["pan"] in full_pdf_text

    xl_resp = client.get(f"/api/export/workpaper/{sal['pan']}", params={"case_id": sal["active_case_id"]}, headers=_hdr(tok, ip))
    assert xl_resp.status_code == 200
    book = openpyxl.load_workbook(io.BytesIO(xl_resp.content), data_only=False)
    for required_sheet in [
        "Executive Summary",
        "Customer Information",
        "Document Register",
        "Extracted Financial Data",
        "Salary Income",
        "House Property",
        "Business Revenue",
        "Business Expenses",
        "Profit and Loss",
        "Balance Sheet",
        "Other Income",
        "Deductions",
        "Tax Credits and Payments",
        "Tax Computation",
        "Validation Findings",
        "Reconciliation",
        "ITR Field Mapping",
        "Source Evidence",
        "CA Corrections",
        # Legacy sheets preserved
        "Taxpayer_Profile",
        "Form_16_Salary_TDS",
        "Form_26AS_Tax_Credits",
        "AIS_TIS_Financials",
        "3Way_Reconciliation",
        "Tax_Computation",
        "Audit_Trail",
    ]:
        assert required_sheet in book.sheetnames, f"Missing sheet {required_sheet}"
    # Verify Sprint-01 live Excel formulas and preserved legacy Tax_Computation sheet values
    tc_legacy_vals = [c for r in book["Tax_Computation"].iter_rows(values_only=True) for c in r if c is not None]
    assert "New Regime u/s 115BAC (₹)" in tc_legacy_vals
    assert book["Tax_Computation"].cell(row=4, column=3).value == 960000
    exec_formulas = [c for r in book["Executive Summary"].iter_rows(values_only=True) for c in r if isinstance(c, str) and c.startswith("=")]
    comp_formulas = [c for r in book["Tax Computation"].iter_rows(values_only=True) for c in r if isinstance(c, str) and c.startswith("=")]
    assert len(exec_formulas) >= 2 and len(comp_formulas) >= 2


def test_journey_02_shopkeeper_end_to_end():
    expected = json.loads((QA_EXPECTED / "02_shopkeeper.json").read_text(encoding="utf-8"))
    suffix = uuid.uuid4().hex[:6]
    tok, _, ip = _register_partner(suffix)
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}
    shop = boot["02_shopkeeper"]

    for rel in [
        "02_shopkeeper/upload_first/profit_loss.pdf",
        "02_shopkeeper/upload_first/sales_register.csv",
        "02_shopkeeper/upload_first/expense_ledger.csv",
        "02_shopkeeper/upload_first/bank_receipts.pdf",
        "02_shopkeeper/upload_first/declared_income.pdf",
        "02_shopkeeper/upload_first/ais.pdf",
        "02_shopkeeper/upload_first/rent_statement.pdf",
    ]:
        _upload_demo_rel(tok, ip, shop, rel)

    recon1 = client.post(
        f"/api/reconcile/client/{shop['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": shop["active_case_id"], "assessment_year": "2026-27"},
    ).json()

    r_int = _find_row(recon1, "row-shop-interest")
    assert r_int["source_a_value"] == expected["expected_review_items"][0]["source_a"]
    assert r_int["source_b_value"] == expected["expected_review_items"][0]["source_b"]
    assert r_int["signed_difference"] == expected["expected_review_items"][0]["difference_b_minus_a"]

    r_bank = _find_row(recon1, "row-shop-bank-credits")
    assert r_bank["source_a_value"] == expected["expected_review_items"][1]["source_a"]
    assert r_bank["source_b_value"] == expected["expected_review_items"][1]["source_b"]
    assert r_bank["signed_difference"] == expected["expected_review_items"][1]["difference_b_minus_a"]

    r_muni = _find_row(recon1, "row-shop-municipal-tax")
    assert r_muni["is_resolved"] is False
    # Municipal tax MUST remain None (missing), never fabricated as 0 prior to evidence
    wb_pre = client.get(f"/api/workbench/client/{shop['id']}", params={"case_id": shop["active_case_id"]}, headers=_hdr(tok, ip)).json()
    assert wb_pre["canonical_payload"]["income_summary"]["municipal_tax_paid"] is None
    assert wb_pre["canonical_payload"]["income_summary"]["gross_rent_received"] == expected["initial_values"]["gross_rent"]
    sched_pre = {s["schedule_id"]: s for s in wb_pre["schedules"]}
    muni_fld = next(f for f in sched_pre["Schedule_HP"]["fields"] if f["field_path"] == "house_property.municipal_tax_paid")
    assert muni_fld["preparation_state"] == "MISSING" and muni_fld["effective_value"] is None

    # Upload follow-up documents and resolve all three
    for rel in [
        "02_shopkeeper/follow_up/municipal_tax_receipt.pdf",
        "02_shopkeeper/follow_up/interest_certificate.pdf",
        "02_shopkeeper/follow_up/loan_confirmation.pdf",
    ]:
        _upload_demo_rel(tok, ip, shop, rel)

    client.post(
        f"/api/reconcile/client/{shop['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": shop["active_case_id"], "assessment_year": "2026-27"},
    )
    client.patch(
        f"/api/reconcile/client/{shop['id']}/rows/row-shop-interest",
        headers=_hdr(tok, ip),
        json={"action": "ACCEPT_SOURCE", "ca_notes": "Confirmed bank interest certificate 18000.", "resolved_value": 18000.0, "case_id": shop["active_case_id"]},
    )
    client.patch(
        f"/api/reconcile/client/{shop['id']}/rows/row-shop-bank-credits",
        headers=_hdr(tok, ip),
        json={"action": "CLASSIFY_TRANSACTION", "ca_notes": "50000 term loan excluded from sales; 18000 savings interest booked under OS.", "resolved_value": 4200000.0, "case_id": shop["active_case_id"]},
    )
    client.patch(
        f"/api/reconcile/client/{shop['id']}/rows/row-shop-municipal-tax",
        headers=_hdr(tok, ip),
        json={"action": "ACCEPT_SOURCE", "ca_notes": "Verified paid municipal tax receipt 12000.", "resolved_value": 12000.0, "case_id": shop["active_case_id"]},
    )

    calc = client.post(
        f"/api/calculate/client/{shop['id']}/tax",
        headers=_hdr(tok, ip),
        json={"case_id": shop["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    assert calc["business_financials"]["gross_revenue"] == expected["after_ca_resolution"]["sales"]
    assert calc["business_financials"]["total_expenses"] == expected["after_ca_resolution"]["expenses"]
    assert calc["business_financials"]["book_profit"] == expected["after_ca_resolution"]["book_profit"]
    assert calc["income_summary"]["total_other_sources"] == expected["after_ca_resolution"]["interest"]

    wb_post = client.get(f"/api/workbench/client/{shop['id']}", params={"case_id": shop["active_case_id"]}, headers=_hdr(tok, ip)).json()
    assert any(code in wb_post["selected_itr_form"] for code in ("ITR-3", "ITR-4"))
    hp_inc = wb_post["canonical_payload"]["income_summary"]
    assert hp_inc["gross_rent_received"] == expected["after_ca_resolution"]["gross_rent"]
    assert hp_inc["municipal_tax_paid"] == expected["after_ca_resolution"]["municipal_tax_paid"]
    assert wb_post["computation_summary"]["house_property_details"]["net_annual_value_before_std_ded"] == expected["after_ca_resolution"]["net_annual_value_before_statutory_deduction"]
    assert hp_inc["income_house_property"] == round(expected["after_ca_resolution"]["net_annual_value_before_statutory_deduction"] * 0.70, 2)


def test_journey_03_company_itr6_preview_end_to_end():
    expected = json.loads((QA_EXPECTED / "03_company.json").read_text(encoding="utf-8"))
    suffix = uuid.uuid4().hex[:6]
    tok, _, ip = _register_partner(suffix)
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}
    co = boot["03_company"]

    for rel in [
        "03_company/upload_first/profit_loss.pdf",
        "03_company/upload_first/expense_ledger.csv",
        "03_company/upload_first/balance_sheet.pdf",
        "03_company/upload_first/gst_summary.pdf",
        "03_company/upload_first/invoice_register.csv",
    ]:
        _upload_demo_rel(tok, ip, co, rel)

    recon1 = client.post(
        f"/api/reconcile/client/{co['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": co["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    r_co = _find_row(recon1, "row-company-revenue")
    assert r_co["source_a_value"] == expected["initial_values"]["book_revenue"]
    assert r_co["source_b_value"] == expected["initial_values"]["gst_taxable_supplies"]
    assert r_co["signed_difference"] == expected["expected_review_items"][0]["difference_b_minus_a"]

    _upload_demo_rel(tok, ip, co, "03_company/follow_up/missing_invoice.pdf")
    client.post(
        f"/api/reconcile/client/{co['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": co["active_case_id"], "assessment_year": "2026-27"},
    )
    client.patch(
        f"/api/reconcile/client/{co['id']}/rows/row-company-revenue",
        headers=_hdr(tok, ip),
        json={"action": "ACCEPT_SOURCE", "ca_notes": "Posted unbilled service invoice 150000 per GST & invoice evidence.", "resolved_value": 8650000.0, "case_id": co["active_case_id"]},
    )

    calc = client.post(
        f"/api/calculate/client/{co['id']}/tax",
        headers=_hdr(tok, ip),
        json={"case_id": co["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    assert calc["is_corporate_preview"] is True
    assert "ITR-6" in calc["selected_itr_form"]
    assert calc["new_regime"] is None and calc["old_regime"] is None
    assert calc["business_financials"]["gross_revenue"] == expected["after_ca_resolution"]["revenue"]
    assert calc["business_financials"]["total_expenses"] == expected["after_ca_resolution"]["expenses"]
    assert calc["business_financials"]["book_profit"] == expected["after_ca_resolution"]["profit_before_tax"]

    wb = client.get(f"/api/workbench/client/{co['id']}", params={"case_id": co["active_case_id"]}, headers=_hdr(tok, ip)).json()
    assert "ITR-6" in wb["selected_itr_form"]
    assert wb["official_schema_verified"] is False
    # Corporate unsupported schedules explicitly tagged UNSUPPORTED at field preparation_state
    sched_map = {s["schedule_id"]: s for s in wb["schedules"]}
    assert "ITR6_StatutoryPending" in sched_map
    assert all(f["preparation_state"] == "UNSUPPORTED" for f in sched_map["ITR6_StatutoryPending"]["fields"])
    bs = wb["computation_summary"]["balance_sheet_financials"]
    assert bs["total_assets"] == expected["after_ca_resolution"]["assets_pre_tax"]
    assert bs["receivables"] == expected["after_ca_resolution"]["receivables"]

    xl_resp = client.get(f"/api/export/workpaper/{co['pan']}", params={"case_id": co["active_case_id"]}, headers=_hdr(tok, ip))
    assert xl_resp.status_code == 200
    book = openpyxl.load_workbook(io.BytesIO(xl_resp.content), data_only=False)
    exec_text = "\n".join(str(c) for r in book["Executive Summary"].iter_rows(values_only=True) for c in r if c is not None)
    assert "ITR-6" in exec_text
    assert "PENDING_CA_CORPORATE_COMPUTATION" in exec_text


def test_journey_04_student_end_to_end():
    expected = json.loads((QA_EXPECTED / "04_student.json").read_text(encoding="utf-8"))
    suffix = uuid.uuid4().hex[:6]
    tok, _, ip = _register_partner(suffix)
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}
    stu = boot["04_student"]

    for rel in [
        "04_student/upload_first/freelance_invoices.pdf",
        "04_student/upload_first/bank_transactions.csv",
        "04_student/upload_first/bank_summary.pdf",
        "04_student/upload_first/declaration.pdf",
    ]:
        _upload_demo_rel(tok, ip, stu, rel)

    recon1 = client.post(
        f"/api/reconcile/client/{stu['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": stu["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    r_rec = _find_row(recon1, "row-student-receipts")
    assert r_rec["source_a_value"] == expected["expected_review_items"][0]["source_a"]
    assert r_rec["source_b_value"] == expected["expected_review_items"][0]["source_b"]
    assert r_rec["signed_difference"] == expected["expected_review_items"][0]["difference_b_minus_a"]

    r_bank = _find_row(recon1, "row-student-bank-credits")
    assert r_bank["source_a_value"] == expected["expected_review_items"][1]["source_a"]
    assert r_bank["source_b_value"] == expected["expected_review_items"][1]["source_b"]
    assert r_bank["signed_difference"] == expected["expected_review_items"][1]["difference_b_minus_a"]

    _upload_demo_rel(tok, ip, stu, "04_student/follow_up/family_transfer_confirmation.pdf")
    client.post(
        f"/api/reconcile/client/{stu['id']}/run",
        headers=_hdr(tok, ip),
        json={"case_id": stu["active_case_id"], "assessment_year": "2026-27"},
    )
    client.patch(
        f"/api/reconcile/client/{stu['id']}/rows/row-student-receipts",
        headers=_hdr(tok, ip),
        json={"action": "ACCEPT_SOURCE", "ca_notes": "Confirmed full 320000 freelance receipts per invoice register.", "resolved_value": 320000.0, "case_id": stu["active_case_id"]},
    )
    client.patch(
        f"/api/reconcile/client/{stu['id']}/rows/row-student-bank-credits",
        headers=_hdr(tok, ip),
        json={"action": "CLASSIFY_TRANSACTION", "ca_notes": "20000 family maintenance transfer + 8000 bank interest excluded from freelance turnover.", "resolved_value": 320000.0, "case_id": stu["active_case_id"]},
    )

    calc = client.post(
        f"/api/calculate/client/{stu['id']}/tax",
        headers=_hdr(tok, ip),
        json={"case_id": stu["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    assert calc["income_summary"]["gross_professional_receipts"] == expected["after_ca_resolution"]["professional_receipts"]
    assert calc["income_summary"]["income_pgbp"] == expected["after_ca_resolution"]["professional_receipts"]
    assert calc["income_summary"]["total_other_sources"] == expected["after_ca_resolution"]["interest"]
    # No silent presumptive override if not elected by CA
    assert calc["income_summary"]["is_presumptive_44ada"] is False
    assert calc["business_financials"].get("is_44ada_elected_and_confirmed") is False


# ---------------------------------------------------------------------------
# 3. CSV/XLSX Deduplication, Malformed CSV 422 & Excel Formula Injection Defense
# ---------------------------------------------------------------------------
def test_duplicate_spreadsheet_fingerprint_malformed_csv_and_formula_injection():
    suffix = uuid.uuid4().hex[:6]
    tok, _, ip = _register_partner(suffix)
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}
    shop = boot["02_shopkeeper"]

    csv_doc = _upload_demo_rel(tok, ip, shop, "02_shopkeeper/upload_first/sales_register.csv")
    xlsx_doc = _upload_demo_rel(tok, ip, shop, "02_shopkeeper/upload_first/sales_register.xlsx")
    assert csv_doc["extracted_data"].get("ledger_fingerprint")
    assert csv_doc["extracted_data"]["ledger_fingerprint"] == xlsx_doc["extracted_data"]["ledger_fingerprint"]

    # Sales total must NOT double when equivalent CSV & XLSX exist
    calc = client.post(
        f"/api/calculate/client/{shop['id']}/tax",
        headers=_hdr(tok, ip),
        json={"case_id": shop["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    assert calc["business_financials"]["gross_revenue"] == 4200000.0

    # Malformed / unparseable CSV (empty or non-tabular garbage without numeric headers) -> 422
    bad_csv = _upload_bytes(
        tok,
        ip,
        shop["id"],
        shop["active_case_id"],
        "corrupted_ledger.csv",
        b"just_one_column_no_commas_or_numbers",
        "BUSINESS_RECORD",
    )
    assert bad_csv.status_code == 422

    # Formula injection payload in CSV must be sanitized in preview & Excel workpaper
    inj_csv = (
        "date,invoice_no,customer,amount\n"
        "2026-01-10,INV-99,=CMD|' /C calc'!A0,50000\n"
        "2026-01-11,INV-100,+SUM(1+1),25000\n"
    ).encode("utf-8")
    up_inj = _upload_bytes(
        tok,
        ip,
        shop["id"],
        shop["active_case_id"],
        "invoice_injection_test.csv",
        inj_csv,
        "BUSINESS_RECORD",
    )
    assert up_inj.status_code == 200
    preview = client.get(f"/api/documents/{up_inj.json()['id']}/preview", headers=_hdr(tok, ip)).json()
    flat_cells = [str(c) for row in (preview.get("rows") or []) for c in row]
    assert any(c.startswith("'=") for c in flat_cells)
    assert not any(c.startswith("=CMD") for c in flat_cells)

    xl_resp = client.get(f"/api/export/workpaper/{shop['pan']}", params={"case_id": shop["active_case_id"]}, headers=_hdr(tok, ip))
    assert xl_resp.status_code == 200
    book = openpyxl.load_workbook(io.BytesIO(xl_resp.content), data_only=False)
    for ws in book.worksheets:
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str):
                    assert not val.startswith("=CMD"), f"Unsafe formula leaked into {ws.title}: {val}"


# ---------------------------------------------------------------------------
# 4. Programmatic Input Mutation Tests (PDF, CSV, XLSX) — Proves Zero Hardcoding
# ---------------------------------------------------------------------------
def test_mutation_pdf_csv_xlsx_changes_extracted_and_tax_values():
    suffix = uuid.uuid4().hex[:6]
    tok, _, ip = _register_partner(suffix)
    boot = {c["synthetic_case_key"]: c for c in client.post("/api/demo/bootstrap", headers=_hdr(tok, ip)).json()}
    sal = boot["01_salary"]
    shop = boot["02_shopkeeper"]

    # Mutate Salary PDF (960,000 -> 1,350,000 and TDS 48,000 -> 62,000)
    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text((45, 60), "FORM 16 PART B - SYNTHETIC MUTATION TEST", fontsize=11)
    page.insert_text((45, 90), "Salary as per provisions contained in section 17(1): INR 13,50,000", fontsize=10)
    page.insert_text((45, 115), "Total tax deducted: INR 62,000", fontsize=10)
    mutated_pdf = pdf_doc.tobytes()
    pdf_doc.close()

    res_pdf = _upload_bytes(tok, ip, sal["id"], sal["active_case_id"], "mutated_f16.pdf", mutated_pdf, "FORM_16")
    assert res_pdf.status_code == 200
    assert res_pdf.json()["extracted_data"]["part_b"]["gross_salary"] == 1350000.0
    assert res_pdf.json()["extracted_data"]["part_a"]["total_tax_deducted"] == 62000.0

    calc_sal = client.post(
        f"/api/calculate/client/{sal['id']}/tax",
        headers=_hdr(tok, ip),
        json={"case_id": sal["active_case_id"], "assessment_year": "2026-27"},
    ).json()
    assert calc_sal["income_summary"]["income_salaries"] == 1350000.0

    # Mutate shopkeeper CSV (+250,000 extra quarter/period row matching 2-column schema)
    orig_csv_lines = (DEMO_ROOT / "02_shopkeeper/upload_first/sales_register.csv").read_text(encoding="utf-8").splitlines()
    mutated_csv = "\n".join(orig_csv_lines + ["Extra-Adj,250000"]) + "\n"
    res_csv = _upload_bytes(
        tok,
        ip,
        shop["id"],
        shop["active_case_id"],
        "sales_register_mutated.csv",
        mutated_csv.encode("utf-8"),
        "BUSINESS_RECORD",
    )
    assert res_csv.status_code == 200
    assert res_csv.json()["extracted_data"]["sales_turnover"] == 4450000.0

    # Mutate shopkeeper XLSX programmatically (+300,000 via openpyxl)
    wb = openpyxl.load_workbook(DEMO_ROOT / "02_shopkeeper/upload_first/sales_register.xlsx")
    ws = wb.active
    headers = [str(cell.value or "").strip().lower() for cell in ws[1]]
    row_vals = []
    for h in headers:
        if "date" in h or "quarter" in h:
            row_vals.append("Extra-Adj")
        elif "amount" in h or "total" in h or "sale" in h:
            row_vals.append(300000)
        elif "mode" in h:
            row_vals.append("UPI")
        else:
            row_vals.append("MUT-XLSX-01")
    ws.append(row_vals)
    bio = io.BytesIO()
    wb.save(bio)
    res_xlsx = _upload_bytes(
        tok,
        ip,
        shop["id"],
        shop["active_case_id"],
        "sales_register_mutated.xlsx",
        bio.getvalue(),
        "BUSINESS_RECORD",
    )
    assert res_xlsx.status_code == 200
    assert res_xlsx.json()["extracted_data"]["sales_turnover"] == 4500000.0
