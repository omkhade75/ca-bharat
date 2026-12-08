"""
Phase 10 Priority 2 — Complete ITR-2 Statutory, Capital Gains, Loss Set-Off & Deliverable Verification

Tests:
1. Statutory calculations:
   - Multi-property House Property (self-occupied Rs 2L Old vs 0 New + let-out net income + Sec 71(3A) Rs 2L cap + CF)
   - Scrip-wise Sec 112A LTCG with Sec 55(2)(ac) Jan 31, 2018 grandfathering & Rs 1,25,000 exemption
   - CYLA / BFLA / CFL rules: STCL offsets STCG + LTCG; LTCL offsets ONLY LTCG (cannot offset STCG u/s 70(3))
   - Draft-04 Schema validation for Foreign Assets (Schedule FA / FSI), Schedule AL (> Rs 1 Cr), and missing-FA block
2. End-to-End Capital Gains Broker CSV + Multi-Asset Investor -> ITR-2 Official Draft-04 + PDF/Excel/JSON Deliverables
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.engine.itr_selector import ITRSelectionEngine
from app.engine.tax_calculator import TaxCalculator
from app.main import app
from app.models.tax_models import DeductionsDetail, IncomeHeadDetails
from app.registry.itr_schedule_registry import build_complete_itr_field_inventory
from app.services.official_schema_validator import OfficialCBDTPayloadBuilder, OfficialSchemaValidator
from tests.auth_helper import authenticate_test_client


def _base_investor_client() -> dict:
    return {
        "pan": "INVPI2211R",
        "name": "Ananya Iyer",
        "legal_type": "INDIVIDUAL",
        "dob_or_doi": "1988-05-19",
        "father_name": "Subramanian Iyer",
        "address_line": "1204 Palm Meadows, Whitefield",
        "city": "Bengaluru",
        "state_code": "29",
        "pin_code": "560066",
        "email": "ananya.iyer@example.com",
        "mobile": "9900112233",
        "bank_details": {
            "bank_name": "HDFC Bank",
            "ifsc_code": "HDFC0000140",
            "account_number": "50100223344556",
            "account_type": "SB",
        },
    }


def test_phase10_itr2_multi_hp_grandfathering_cyla_bfla_cfl_and_fa_al():
    # 1. Multi-HP + Sec 71(3A) Old vs Sec 115BAC New
    inc_hp_multi = IncomeHeadDetails(
        income_salaries=1800000.0,
        house_properties=[
            {"property_type": "S", "gross_rent": 0.0, "municipal_tax_paid": 0.0, "interest_24b": 250000.0},
            {"property_type": "L", "gross_rent": 420000.0, "municipal_tax_paid": 20000.0, "interest_24b": 350000.0},
        ],
    )
    loss_new = TaxCalculator.evaluate_loss_setoff_and_carryforward(inc_hp_multi, is_new_regime=True, assessment_year="2026-27")
    # New regime: self-occupied interest = 0; let-out = 4,00,000 - 1,20,000 - 3,50,000 = -70,000 (blocked from salary set-off -> CF)
    assert loss_new["effective_hp_head"] == 0.0
    assert loss_new["carry_forward_losses"]["house_property_loss"] == 70000.0

    loss_old = TaxCalculator.evaluate_loss_setoff_and_carryforward(inc_hp_multi, is_new_regime=False, assessment_year="2026-27")
    # Old regime: self-occupied capped -2,00,000 + let-out -70,000 = -2,70,000 -> Sec 71(3A) cap -2,00,000, CF 70,000
    assert loss_old["effective_hp_head"] == -200000.0
    assert loss_old["hp_loss_setoff_other"] == 200000.0
    assert loss_old["carry_forward_losses"]["house_property_loss"] == 70000.0

    # 2. Scrip-wise Sec 112A Grandfathering (Sec 55(2)(ac))
    scrips = [
        {
            "symbol": "INFY",
            "isin": "INE009A01021",
            "buy_date": "2017-06-15",
            "sell_date": "2025-11-10",
            "units": 100,
            "sale_value": 450000.0,
            "cost_without_indexation": 100000.0,
            "fmv_31jan2018": 220000.0,
            "transfer_expenses": 0.0,
        },
        {
            "symbol": "TCS",
            "isin": "INE467B01029",
            "buy_date": "2021-04-01",
            "sell_date": "2025-12-01",
            "units": 50,
            "sale_value": 200000.0,
            "cost_without_indexation": 150000.0,
            "fmv_31jan2018": 0.0,
            "transfer_expenses": 0.0,
        },
    ]
    g_res = TaxCalculator.compute_112a_scrip_taxable(scrips)
    # INFY gain = 4,50,000 - 2,20,000 = 2,30,000; TCS gain = 50,000 -> total 2,80,000
    assert g_res["net_ltcg_112a"] == 280000.0
    assert g_res["rows"][0]["share_on_or_before"] == "BE"
    assert g_res["rows"][0]["grandfathered_cost"] == 220000.0
    assert g_res["rows"][1]["share_on_or_before"] == "AE"

    # 3. LTCL cannot offset STCG (Sec 70(3)), whereas STCL CAN offset LTCG
    inc_ltcl_block = IncomeHeadDetails(stcg_111a=200000.0, ltcg_112a=-90000.0)
    lr_ltcl = TaxCalculator.evaluate_loss_setoff_and_carryforward(inc_ltcl_block, is_new_regime=True, assessment_year="2026-27")
    assert lr_ltcl["post_setoff_stcg_111a"] == 200000.0
    assert lr_ltcl["carry_forward_losses"]["ltcl_loss"] == 90000.0

    inc_stcl_ok = IncomeHeadDetails(stcg_111a=-60000.0, ltcg_112=100000.0)
    lr_stcl = TaxCalculator.evaluate_loss_setoff_and_carryforward(inc_stcl_ok, is_new_regime=True, assessment_year="2026-27")
    assert lr_stcl["post_setoff_ltcg_112"] == 40000.0
    assert lr_stcl["carry_forward_losses"]["stcl_loss"] == 0.0

    # 4. Special CG tax + FA/FSI + AL (> Rs 1 Cr) -> Full ITR-2 Draft-04 Validation
    inc_high = IncomeHeadDetails(
        income_salaries=11500000.0,
        employer_category="OTH",
        house_properties=inc_hp_multi.house_properties,
        stcg_111a=200000.0,
        capital_gains_scrips_112a=scrips,
        ltcg_112a=280000.0,
        ltcg_112=150000.0,
        total_capital_gains=630000.0,
        savings_interest=40000.0,
        dividend_income=80000.0,
        total_other_sources=120000.0,
    )
    comp = TaxCalculator.compare_and_optimize("INVPI2211R", "Ananya Iyer", inc_high, DeductionsDetail(), assessment_year="2026-27")
    assert comp.new_regime.special_rate_income_tax > 0

    canon_high = {
        "disclosures": {"is_director": True, "holds_unlisted_equity": True, "has_foreign_assets": True},
        "salary": {"gross_salary": 11500000.0, "net_salary": 11425000.0},
        "house_property_details": {"properties": inc_hp_multi.house_properties},
        "capital_gains": {
            "stcg_111a": 200000.0,
            "ltcg_112a": 280000.0,
            "ltcg_112": 150000.0,
            "scrips_112a": scrips,
        },
        "other_sources": {"savings_interest": 40000.0, "dividend_income": 80000.0},
        "foreign_assets": {
            "bank_accounts": [{"country_name": "UNITED STATES OF AMERICA", "country_code": "2", "bank_name": "Bank of America", "bank_address": "SF CA", "zip_code": "94105", "account_number": "USBA998811", "owner_status": "OWNER", "open_date": "2021-05-01", "peak_balance_inr": 850000, "closing_balance_inr": 620000, "interest_accrued_inr": 15000}],
            "equity_interests": [{"country_name": "UNITED STATES OF AMERICA", "country_code": "2", "entity_name": "Acme Cloud Corp", "entity_address": "Mountain View CA", "zip_code": "94043", "nature": "RSU Equity", "acquire_date": "2022-03-15", "initial_value_inr": 1200000, "peak_value_inr": 1800000, "closing_value_inr": 1650000, "gross_paid_inr": 25000, "gross_proceeds_inr": 0}],
            "fsi_rows": [{"country_name": "UNITED STATES OF AMERICA", "country_code": "2", "tin": "US99887766", "other_sources_income": 40000, "tax_paid_outside": 6000, "tax_payable_india": 12000, "tax_relief": 6000}],
        },
        "assets_and_liabilities": {
            "bank_deposits": 3500000,
            "shares_securities": 8200000,
            "immovable": [{"description": "Whitefield Apartment", "address": "1204 Palm Meadows", "city": "Bengaluru", "state_code": "29", "pin_code": "560066", "amount": 18500000}],
            "liabilities": 4200000,
        },
    }
    payload = OfficialCBDTPayloadBuilder.build_official_json(
        client_dict=_base_investor_client(),
        tax_comp_dict={
            "recommended_regime": comp.recommended_regime.value,
            "selected_itr_form": "ITR-2",
            "income_summary": {"income_salaries": 11500000.0, "income_house_property": 0.0, "stcg_111a": 200000.0, "ltcg_112a": 280000.0, "ltcg_112": 150000.0, "total_other_sources": 120000.0},
            "new_regime": comp.new_regime.model_dump(),
            "old_regime": comp.old_regime.model_dump(),
        },
        canonical_payload=canon_high,
        assessment_year="2026-27",
        itr_form="ITR-2",
    )
    itr2 = payload["ITR"]["ITR2"]
    assert len(itr2["ScheduleHP"]["PropertyDetails"]) == 2
    assert len(itr2["Schedule112A"]["Schedule112ADtls"]) == 2
    assert itr2["Schedule112A"]["Schedule112ADtls"][0]["ShareOnOrBefore"] == "BE"
    assert "ScheduleFA" in itr2 and "ScheduleFSI" in itr2 and "ScheduleAL" in itr2
    assert itr2["PartB_TTI"]["AssetOutIndiaFlag"] == "YES"
    val_rep = OfficialSchemaValidator.validate_official_payload(payload, itr_form="ITR-2", assessment_year="2026-27")
    assert val_rep.official_schema_verified is True, f"ITR-2 Schema errors: {[i.model_dump() for i in val_rep.issues]}"
    assert val_rep.passed is True, f"ITR-2 Validation failed: {[i.model_dump() for i in val_rep.issues]}"

    # Negative check: Flag foreign assets YES without ScheduleFA/FSI -> statutory block!
    canon_missing_fa = {"disclosures": {"has_foreign_assets": True}, "salary": {"gross_salary": 1200000.0}}
    bad_payload = OfficialCBDTPayloadBuilder.build_official_json(
        client_dict=_base_investor_client(),
        tax_comp_dict={"recommended_regime": "NEW_REGIME_115BAC", "selected_itr_form": "ITR-2", "new_regime": {"total_taxable_income": 1125000.0}},
        canonical_payload=canon_missing_fa,
        assessment_year="2026-27",
        itr_form="ITR-2",
    )
    bad_rep = OfficialSchemaValidator.validate_official_payload(bad_payload, itr_form="ITR-2", assessment_year="2026-27")
    assert any(i.issue_code == "STATUTORY_ITR2_FOREIGN_ASSETS_MISSING" for i in bad_rep.issues)


def test_phase10_itr2_broker_csv_upload_to_deliverables_end_to_end(tmp_path):
    client = TestClient(app)
    hdr = authenticate_test_client(client)

    cr = client.post(
        "/api/clients",
        headers=hdr,
        json={
            "name": "Vikram Equity Investor",
            "pan": "VKMPQ2211L",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "TRADER_INVESTOR",
            "assessment_year": "2026-27",
            "dob_or_doi": "1989-11-04",
            "email": "vikram.eq@example.com",
            "mobile": "9811223344",
            "bank_details": {
                "bank_name": "ICICI Bank",
                "ifsc_code": "ICIC0000021",
                "account_number": "002101556677",
                "account_type": "SB",
            },
        },
    )
    assert cr.status_code == 200, cr.text
    cid, case_id = cr.json()["id"], cr.json()["active_case_id"]

    # Upload Broker Capital Gains Statement CSV (STCG 111A + grandfathered LTCG 112A)
    cg_csv = tmp_path / "zerodha_capital_gains_fy25_26.csv"
    cg_csv.write_text(
        "\n".join([
            "Symbol,ISIN,Buy Date,Sell Date,Quantity,Buy Value,Sell Value,FMV 31 Jan 2018,Term",
            "INFY,INE009A01021,2017-05-10,2025-10-15,100,90000,410000,210000,Long Term Equity",
            "RELIANCE,INE002A01018,2025-04-12,2025-11-20,50,120000,190000,0,Short Term Equity 111A",
        ]),
        encoding="utf-8",
    )
    up_cg = client.post(
        "/api/documents/upload",
        headers=hdr,
        data={"client_id": cid, "case_id": case_id, "category": "CAPITAL_GAINS_STATEMENT"},
        files={"file": ("zerodha_capital_gains_fy25_26.csv", cg_csv.read_bytes(), "text/csv")},
    )
    assert up_cg.status_code == 200, up_cg.text
    ext = up_cg.json().get("extracted_data") or {}
    assert ext["stcg_111a"] == 70000.0
    assert ext["ltcg_112a"] == 200000.0
    assert len(ext.get("schedule_112a_rows") or []) == 1

    # Verify uploaded document & complete mandatory personal KYC fields on workbench
    docs = client.get(f"/api/documents/client/{cid}?case_id={case_id}", headers=hdr).json()
    for d in docs:
        client.patch(f"/api/documents/{d['id']}/status", json={"ca_review_status": "VERIFIED", "review_notes": "Verified broker statement"}, headers=hdr)

    for fp, val, rsn in [
        ("personal_info.father_name", "Raghav Investor", "Verified KYC father name"),
        ("personal_info.address_line", "55 Indiranagar 100ft Rd", "Verified residential address"),
        ("personal_info.city", "Bengaluru", "Verified city"),
        ("personal_info.state_code", "29", "Karnataka state code"),
        ("personal_info.pin_code", "560038", "Verified PIN code"),
        ("salary.salary_17_1", 1600000.0, "Verified Form 16 gross salary"),
    ]:
        ov = client.patch(f"/api/workbench/cases/{case_id}/fields", headers=hdr, json={"field_path": fp, "action": "CORRECT", "value": val, "reason": rsn})
        assert ov.status_code == 200, ov.text

    rec = client.post(f"/api/reconcile/client/{cid}/run", json={"case_id": case_id, "assessment_year": "2026-27"}, headers=hdr)
    assert rec.status_code == 200
    for r in (rec.json().get("rows") or []):
        if not r.get("is_accepted") and r.get("status") != "MATCHED":
            client.patch(f"/api/reconcile/client/{cid}/rows/{r['id']}", headers=hdr, json={"action": "ACCEPT_CLIENT_DOCUMENT", "ca_notes": "Verified broker statement", "case_id": case_id})

    calc = client.post(f"/api/calculate/client/{cid}/tax", json={"case_id": case_id, "assessment_year": "2026-27"}, headers=hdr)
    assert calc.status_code == 200, calc.text

    prep = client.post(f"/api/filing/client/{cid}/prepare", json={"case_id": case_id, "assessment_year": "2026-27", "itr_form": "ITR-2"}, headers=hdr)
    assert prep.status_code == 200, prep.text
    pj = prep.json()
    assert pj["itr_form"] == "ITR-2"
    assert pj["validation_report"]["official_schema_validation"]["official_schema_verified"] is True, pj["validation_report"]["official_schema_validation"]
    assert pj["validation_report"]["official_schema_validation"]["passed"] is True

    off_itr2 = pj["preparation_json"]["official_filing_json"]["ITR"]["ITR2"]
    assert off_itr2["PartB-TI"]["CapGain"]["ShortTerm"]["ShortTerm20Per"] == 70000
    assert off_itr2["Schedule112A"]["TotalBalance112A"] == 200000
    assert off_itr2["ScheduleSI"]["TotSplRateIncTax"] > 0

    pdf_dl = client.get(f"/api/filing/client/{cid}/prepared-pdf?case_id={case_id}&itr_form=ITR-2", headers=hdr)
    assert pdf_dl.status_code == 200 and pdf_dl.content.startswith(b"%PDF")
    xlsx_dl = client.get(f"/api/filing/client/{cid}/filing-worksheet-excel?case_id={case_id}&itr_form=ITR-2", headers=hdr)
    assert xlsx_dl.status_code == 200 and len(xlsx_dl.content) > 5000

    inv2 = build_complete_itr_field_inventory("ITR-2", "2026-27")
    assert inv2["itr_form"] == "ITR-2" and inv2["total_inventory_entries"] > 1000

    client.delete(f"/api/clients/{cid}?confirm_permanent_delete=true", headers=hdr)
