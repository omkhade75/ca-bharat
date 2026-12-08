"""
Phase 10 Priority 3 — Complete ITR-3 (Business & Profession — Books of Account, Depreciation & Tax Audit)

Tests:
1. Statutory calculations:
   - Section 32 WDV block depreciation (>= 180 days full rate, < 180 days half rate) across 15% & 40% blocks
   - PartA_OI adjustments (add back book dep & Sec 40A(3)/43B disallowances, deduct IT Act Sec 32 dep & 43B paid)
   - Sec 44AB Tax Audit threshold + Official Draft-04 ITR-3 schema validation (TradingAccount, PARTA_PL, PARTA_BS,
     PARTA_OI, ScheduleDPM, ScheduleDEP, ITR3ScheduleBP, ScheduleGST, PartA_GEN2.AuditInfo)
   - Negative statutory gates: Balance Sheet imbalance & missing Sec 44AB auditor info
2. End-to-End Business Proprietor Books (P&L + Balance Sheet + GST) -> ITR-3 Draft-04 + PDF/Excel/JSON Deliverables
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz
from fastapi.testclient import TestClient

from app.engine.tax_calculator import TaxCalculator
from app.main import app
from app.models.tax_models import DeductionsDetail, IncomeHeadDetails
from app.registry.itr_schedule_registry import build_complete_itr_field_inventory
from app.services.official_schema_validator import OfficialCBDTPayloadBuilder, OfficialSchemaValidator
from tests.auth_helper import authenticate_test_client


def _make_pdf(path: Path, lines: list[str]) -> None:
    doc = fitz.open()
    pg = doc.new_page()
    y = 55
    for ln in lines:
        pg.insert_text((42, y), ln, fontsize=9.5, fontname="cour")
        y += 15
    doc.save(str(path))
    doc.close()


def _base_proprietor_client() -> dict:
    return {
        "pan": "PROPB3311K",
        "name": "Karan Mehta Enterprises",
        "legal_type": "INDIVIDUAL",
        "dob_or_doi": "1983-09-12",
        "father_name": "Harish Mehta",
        "address_line": "82 Industrial Estate, Okhla Phase II",
        "city": "New Delhi",
        "state_code": "07",
        "pin_code": "110020",
        "email": "karan.mehta@example.com",
        "mobile": "9810098100",
        "gstin": "07PROPB3311K1Z8",
        "bank_details": {
            "bank_name": "HDFC Bank",
            "ifsc_code": "HDFC0000003",
            "account_number": "50200044556677",
            "account_type": "CA",
        },
    }


def test_phase10_itr3_depreciation_oi_audit_bs_and_negative_gates():
    dep_blocks = [
        {"asset_class": "PM_15", "rate_pct": 15.0, "opening_wdv": 1000000.0, "additions_gt_180": 200000.0, "additions_lt_180": 400000.0, "realization_gt_180": 0.0, "realization_lt_180": 0.0},
        {"asset_class": "PM_40", "rate_pct": 40.0, "opening_wdv": 200000.0, "additions_gt_180": 0.0, "additions_lt_180": 100000.0, "realization_gt_180": 0.0, "realization_lt_180": 0.0},
    ]
    oi = {
        "accounting_method": "MERC",
        "book_profit": 1800000.0,
        "book_depreciation": 250000.0,
        "disallowed_40a": 40000.0,
        "disallowed_43b": 60000.0,
        "allowable_43b_paid": 30000.0,
    }
    ta = {
        "liable_44aa": True,
        "liable_44ab": True,
        "cash_within_5pct": False,
        "audit_condition": "bi",
        "form_type": "3CB-3CD",
        "auditor_firm_name": "S. Kulkarni & Associates Chartered Accountants",
        "auditor_pan": "AABFK1234C",
        "audit_report_date": "2026-09-25",
        "ack_no_44ab": "123456789012345",
    }
    inc = IncomeHeadDetails(
        income_pgbp=1800000.0,
        gross_turnover=18000000.0,
        business_financials={"has_actual_books": True, "gross_revenue": 18000000.0, "total_expenses": 15950000.0, "purchases": 12000000.0, "book_profit": 1800000.0},
        depreciation_blocks=dep_blocks,
        business_adjustments_oi=oi,
        tax_audit_44ab=ta,
        gst_reconciliation=[{"gstin": "07PROPB3311K1Z8", "turnover_reported": 18000000.0, "gst_supplies": 18000000.0}],
    )
    eval_3 = TaxCalculator.evaluate_itr3_business_and_depreciation(inc, is_new_regime=True, assessment_year="2026-27")
    # Sec 32 Dep: PM_15 = 12L*15% + 4L*7.5% = 1,80,000 + 30,000 = 2,10,000; PM_40 = 2L*40% + 1L*20% = 1,00,000 -> Total 3,10,000
    assert eval_3["it_act_depreciation_total"] == 310000.0
    # Adjusted PGBP: 18,00,000 + 2,50,000 + 40,000 + 60,000 - 3,10,000 - 30,000 = 18,10,000
    assert eval_3["adjusted_pgbp_profit"] == 1810000.0
    assert eval_3["tax_audit"]["liable_44ab"] is True

    comp = TaxCalculator.compare_and_optimize("PROPB3311K", "Karan Mehta Enterprises", inc, DeductionsDetail(), assessment_year="2026-27")
    canon_ok = {
        "business_profession": {"gross_turnover": 18000000.0, "net_pgbp_profit": 1810000.0, "gstin": "07PROPB3311K1Z8"},
        "business_financials": inc.business_financials,
        "balance_sheet_financials": {"fixed_assets": 1390000.0, "receivables": 2200000.0, "bank_balance": 910000.0, "total_assets": 4500000.0, "share_capital": 2500000.0, "borrowings": 1200000.0, "payables": 800000.0, "total_liabilities_and_equity": 4500000.0},
        "depreciation_blocks": dep_blocks,
        "business_adjustments_oi": oi,
        "tax_audit_44ab": ta,
        "gst_reconciliation": inc.gst_reconciliation,
    }
    payload = OfficialCBDTPayloadBuilder.build_official_json(
        client_dict=_base_proprietor_client(),
        tax_comp_dict={
            "recommended_regime": comp.recommended_regime.value,
            "selected_itr_form": "ITR-3",
            "income_summary": {"gross_turnover": 18000000.0, "income_pgbp": 1810000.0},
            "new_regime": comp.new_regime.model_dump(),
            "old_regime": comp.old_regime.model_dump(),
        },
        canonical_payload=canon_ok,
        assessment_year="2026-27",
        itr_form="ITR-3",
    )
    itr3 = payload["ITR"]["ITR3"]
    assert itr3["PartA_GEN1"]["FilingStatus"]["ItrFilingDueDate"] == "2026-10-31"
    assert itr3["PartA_GEN2"]["AuditInfo"]["LiableSec44ABflg"] == "Y"
    assert itr3["ScheduleDEP"]["SummaryFromDeprSch"]["TotalDepreciation"] == 310000
    assert itr3["ITR3ScheduleBP"]["IncChrgUnHdProftGain"] == 1810000
    assert itr3["ScheduleGST"]["TurnoverGrsRcptForGSTIN"][0]["AmtTurnGrossRcptGSTIN"] == 18000000

    val_rep = OfficialSchemaValidator.validate_official_payload(payload, itr_form="ITR-3", assessment_year="2026-27")
    assert val_rep.official_schema_verified is True, f"ITR-3 Schema issues: {[i.model_dump() for i in val_rep.issues]}"
    assert val_rep.passed is True, f"ITR-3 Validation failed: {[i.model_dump() for i in val_rep.issues]}"

    # Negative Gate 1: Balance Sheet Imbalance & Missing 44AB Auditor Info
    canon_bad = {
        **canon_ok,
        "balance_sheet_financials": {"fixed_assets": 1390000.0, "total_assets": 4500000.0, "share_capital": 2500000.0, "borrowings": 1000000.0, "payables": 800000.0, "total_liabilities_and_equity": 4300000.0},
        "tax_audit_44ab": {"liable_44ab": True, "audit_condition": "bi"},
    }
    bad_payload = OfficialCBDTPayloadBuilder.build_official_json(
        client_dict=_base_proprietor_client(),
        tax_comp_dict={"recommended_regime": comp.recommended_regime.value, "selected_itr_form": "ITR-3", "new_regime": comp.new_regime.model_dump()},
        canonical_payload=canon_bad,
        assessment_year="2026-27",
        itr_form="ITR-3",
    )
    bad_rep = OfficialSchemaValidator.validate_official_payload(bad_payload, itr_form="ITR-3", assessment_year="2026-27")
    codes = {i.issue_code for i in bad_rep.issues}
    assert "STATUTORY_ITR3_BS_IMBALANCE" in codes
    assert "STATUTORY_ITR3_AUDIT_DETAILS_MISSING" in codes


def test_phase10_itr3_end_to_end_books_to_deliverables(tmp_path):
    client = TestClient(app)
    hdr = authenticate_test_client(client)

    cr = client.post(
        "/api/clients",
        headers=hdr,
        json={
            "name": "Arjun Manufacturing Works",
            "pan": "ARJPM3311M",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "BUSINESS_OWNER",
            "assessment_year": "2026-27",
            "dob_or_doi": "1981-02-18",
            "email": "arjun.mfg@example.com",
            "mobile": "9811445566",
            "bank_details": {
                "bank_name": "State Bank of India",
                "ifsc_code": "SBIN0000691",
                "account_number": "30221144556",
                "account_type": "CA",
            },
            "intake_discovery": {
                "businessProfession": {"accountingBasis": "ACTUAL_BOOKS", "gstin": "27ARJPM3311M1Z2"},
                "depreciationBlocks": [
                    {"asset_class": "PM_15", "rate_pct": 15.0, "opening_wdv": 600000.0, "additions_gt_180": 200000.0, "additions_lt_180": 0.0}
                ],
                "businessAdjustmentsOI": {
                    "accounting_method": "MERC",
                    "book_profit": 1450000.0,
                    "book_depreciation": 120000.0,
                    "disallowed_43b": 50000.0,
                    "allowable_43b_paid": 0.0,
                },
                "gstReconciliation": [{"gstin": "27ARJPM3311M1Z2", "turnover_reported": 8500000.0, "gst_supplies": 8500000.0}],
            },
        },
    )
    assert cr.status_code == 200, cr.text
    cid, case_id = cr.json()["id"], cr.json()["active_case_id"]

    # Upload P&L + Balance Sheet documents
    pnl_pdf = tmp_path / "profit_and_loss.pdf"
    _make_pdf(pnl_pdf, [
        "STATEMENT OF PROFIT AND LOSS FOR FY 2025-26",
        "M/s Arjun Manufacturing Works | PAN: ARJPM3311M",
        "Revenue from Operations (Gross Sales) : Rs. 85,00,000.00",
        "Purchases & Direct Cost : Rs. 58,00,000.00",
        "Operating Expenses & Salaries : Rs. 11,30,000.00",
        "Depreciation (Books) : Rs. 1,20,000.00",
        "Net Profit Before Tax : Rs. 14,50,000.00",
    ])
    bs_pdf = tmp_path / "balance_sheet.pdf"
    _make_pdf(bs_pdf, [
        "BALANCE SHEET AS AT 31 MARCH 2026",
        "Proprietor Capital : Rs. 20,00,000.00",
        "Secured Term Loans : Rs. 8,00,000.00",
        "Trade Payables : Rs. 4,00,000.00",
        "Total Liabilities & Equity : Rs. 32,00,000.00",
        "Fixed Assets (Net Block) : Rs. 6,80,000.00",
        "Trade Receivables : Rs. 15,20,000.00",
        "Cash and Bank Balance : Rs. 10,00,000.00",
        "Total Assets : Rs. 32,00,000.00",
    ])
    for path, cat in [(pnl_pdf, "BUSINESS_RECORD"), (bs_pdf, "BUSINESS_RECORD")]:
        up = client.post("/api/documents/upload", headers=hdr, data={"client_id": cid, "case_id": case_id, "category": cat}, files={"file": (path.name, path.read_bytes(), "application/pdf")})
        assert up.status_code == 200, up.text

    docs = client.get(f"/api/documents/client/{cid}?case_id={case_id}", headers=hdr).json()
    for d in docs:
        client.patch(f"/api/documents/{d['id']}/status", json={"ca_review_status": "VERIFIED", "review_notes": "Verified books of account"}, headers=hdr)

    for fp, val, rsn in [
        ("personal_info.father_name", "Mahesh Mehta", "Verified KYC father name"),
        ("personal_info.address_line", "Plot 12 MIDC Bhosari, Pune", "Verified factory address"),
        ("personal_info.city", "Pune", "Verified city"),
        ("personal_info.state_code", "27", "Maharashtra state code"),
        ("personal_info.pin_code", "411026", "Verified PIN code"),
        ("business_profession.accounting_basis", "ACTUAL_BOOKS", "Books maintained u/s 44AA"),
        ("business_profession.gross_turnover", 8500000.0, "Verified P&L turnover"),
        ("business_profession.total_expenses", 7050000.0, "Verified P&L expenses"),
        ("business_profession.net_pgbp_profit", 1500000.0, "Adjusted taxable PGBP after Sec 32 dep"),
    ]:
        ov = client.patch(f"/api/workbench/cases/{case_id}/fields", headers=hdr, json={"field_path": fp, "action": "CORRECT", "value": val, "reason": rsn})
        assert ov.status_code == 200, ov.text

    rec = client.post(f"/api/reconcile/client/{cid}/run", json={"case_id": case_id, "assessment_year": "2026-27"}, headers=hdr)
    assert rec.status_code == 200
    for r in (rec.json().get("rows") or []):
        if not r.get("is_accepted") and r.get("status") != "MATCHED":
            client.patch(f"/api/reconcile/client/{cid}/rows/{r['id']}", headers=hdr, json={"action": "ACCEPT_CLIENT_DOCUMENT", "ca_notes": "Verified audited books", "case_id": case_id})

    calc = client.post(f"/api/calculate/client/{cid}/tax", json={"case_id": case_id, "assessment_year": "2026-27"}, headers=hdr)
    assert calc.status_code == 200, calc.text

    prep = client.post(f"/api/filing/client/{cid}/prepare", json={"case_id": case_id, "assessment_year": "2026-27", "itr_form": "ITR-3"}, headers=hdr)
    assert prep.status_code == 200, prep.text
    pj = prep.json()
    assert pj["itr_form"] == "ITR-3"
    assert pj["validation_report"]["official_schema_validation"]["official_schema_verified"] is True, pj["validation_report"]["official_schema_validation"]
    assert pj["validation_report"]["official_schema_validation"]["passed"] is True

    off_itr3 = pj["preparation_json"]["official_filing_json"]["ITR"]["ITR3"]
    assert off_itr3["ScheduleDEP"]["SummaryFromDeprSch"]["TotalDepreciation"] == 120000
    assert off_itr3["ScheduleGST"]["TurnoverGrsRcptForGSTIN"][0]["AmtTurnGrossRcptGSTIN"] == 8500000

    pdf_dl = client.get(f"/api/filing/client/{cid}/prepared-pdf?case_id={case_id}&itr_form=ITR-3", headers=hdr)
    assert pdf_dl.status_code == 200 and pdf_dl.content.startswith(b"%PDF")
    xlsx_dl = client.get(f"/api/filing/client/{cid}/filing-worksheet-excel?case_id={case_id}&itr_form=ITR-3", headers=hdr)
    assert xlsx_dl.status_code == 200 and len(xlsx_dl.content) > 5000

    inv3 = build_complete_itr_field_inventory("ITR-3", "2026-27")
    assert inv3["itr_form"] == "ITR-3" and inv3["total_inventory_entries"] > 1500

    client.delete(f"/api/clients/{cid}?confirm_permanent_delete=true", headers=hdr)
