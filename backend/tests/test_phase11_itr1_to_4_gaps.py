"""Phase 11 Targeted Verification: ITR-1 to ITR-4 Statutory Gaps & Official Draft-04 Schema Validation."""

import tempfile
from pathlib import Path

from app.engine.tax_calculator import TaxCalculator
from app.models.tax_models import DeductionsDetail, IncomeHeadDetails
from app.parsers.phase11_entity_parsers import parse_donation_80g_receipt, parse_vda_crypto_file
from app.services.official_schema_validator import OfficialCBDTPayloadBuilder, OfficialSchemaValidator


_KYC_CLIENT = {
    "pan": "ABCPK1234F",
    "name": "Test Citizen",
    "dob_or_doi": "1985-05-10",
    "father_name": "Ramesh Kumar",
    "address_line": "12, MG Road, Mumbai",
    "pin_code": "400001",
    "state_code": "27",
    "mobile": "9876543210",
    "email": "ca.test@example.com",
    "bank_details": {
        "ifsc_code": "HDFC0000001",
        "bank_name": "HDFC Bank",
        "account_number": "123456789012",
        "account_type": "SB",
    },
}


def test_sec_80dd_fixed_deduction_old_vs_new_and_schema():
    inc = IncomeHeadDetails(income_salaries=1000000.0, total_other_sources=20000.0, savings_interest=20000.0)
    ded = DeductionsDetail(sec_80dd_claim=True, sec_80dd_severe=True, sec_80dd_dependent_type="4", sec_80dd_udid="UDID123456")
    cmp = TaxCalculator.compare_and_optimize("ABCDE1234F", "Test 80DD", inc, deductions=ded, assessment_year="2026-27")
    assert cmp.new_regime.deduction_80dd_eligible == 0.0
    assert cmp.old_regime.deduction_80dd_eligible == 125000.0

    # Mild disability (40%-79%) -> flat 75,000
    ded_mild = DeductionsDetail(sec_80dd_claim=True, sec_80dd_severe=False, sec_80dd_dependent_type="1")
    old_mild = TaxCalculator.compute_old_regime(inc, ded_mild, assessment_year="2026-27")
    assert old_mild.deduction_80dd_eligible == 75000.0

    # Validate ITR-1 AY 2026-27 Draft-04 JSON with Schedule80DD
    calc_dict = cmp.model_dump(mode="json")
    calc_dict["recommended_regime"] = "OLD_REGIME"
    calc_dict["income_summary"] = {"salary": 1000000.0, "other_sources": 20000.0, "savings_interest": 20000.0}
    calc_dict["deductions_summary"] = {"sec_80dd_claim": True, "sec_80dd_severe": True, "sec_80dd_dependent_type": "4", "sec_80dd_udid": "UDID123456"}
    payload = OfficialCBDTPayloadBuilder.build_official_json(
        dict(_KYC_CLIENT),
        calc_dict,
        {},
        "2026-27",
        "ITR-1",
    )
    assert payload["ITR"]["ITR1"]["Schedule80DD"]["DeductionAmount"] == 125000
    res = OfficialSchemaValidator.validate_official_payload(payload, "ITR-1", "2026-27")
    assert res.schema_compliance_passed is True, res.issues


def test_sec_80g_cash_limit_and_qualifying_limit_allocation():
    # GTI = 10,00,000 + 2,00,000 LTCG112A = 12,00,000; AGTI excludes 112A and std ded -> 10L - 50k = 9,50,000 -> 10% QL = 95,000
    inc = IncomeHeadDetails(income_salaries=1000000.0, ltcg_112a=200000.0, total_capital_gains=200000.0)
    ded = DeductionsDetail(
        sec_80g_entries=[
            {"donee_name": "PM CARES", "donee_pan": "AABCT1001A", "bucket": "DON_100_NO_LIMIT", "amount_cash": 0, "amount_other_mode": 20000},
            {"donee_name": "Approved Family Planning", "donee_pan": "AABCT1002B", "bucket": "DON_100_WITH_LIMIT", "amount_cash": 0, "amount_other_mode": 60000},
            {"donee_name": "Charitable Trust Cash+Bank", "donee_pan": "AABCT1003C", "bucket": "DON_50_WITH_LIMIT", "amount_cash": 5000, "amount_other_mode": 50000},
        ]
    )
    old_res = TaxCalculator.compute_old_regime(inc, ded, assessment_year="2026-27")
    # QL = 95,000 -> 60,000 absorbed by 100% bucket -> 35,000 left -> 50% of 35,000 = 17,500
    # Cash Rs 5,000 (> Rs 2,000) is disallowed u/s 80G(5D), leaving 50,000 in 50% bucket (capped at rem 35,000)
    # Expected 80G = 20,000 + 60,000 + 17,500 = 97,500
    assert old_res.deduction_80g_eligible == 97500.0
    assert old_res.itr3_business_summary["sec_80g_detail"]["disallowed_cash_80g_5d"] == 5000.0

    # Verify ITR-2 Draft-04 validation with Schedule80G
    cmp = TaxCalculator.compare_and_optimize("ABCPK1234F", "Test Donor", inc, deductions=ded, assessment_year="2026-27")
    calc_d2 = cmp.model_dump(mode="json")
    calc_d2["recommended_regime"] = "OLD_REGIME"
    calc_d2["income_summary"] = {"salary": 1000000.0, "ltcg_112a": 200000.0, "total_capital_gains": 200000.0}
    calc_d2["deductions_summary"] = {"sec_80g_entries": ded.sec_80g_entries}
    payload = OfficialCBDTPayloadBuilder.build_official_json(
        {**_KYC_CLIENT, "name": "Test Donor"},
        calc_d2,
        {"deductions": {"sec_80g_entries": ded.sec_80g_entries}},
        "2026-27",
        "ITR-2",
    )
    assert payload["ITR"]["ITR2"]["Schedule80G"]["TotalEligibleDonationsUs80G"] == 97500
    val = OfficialSchemaValidator.validate_official_payload(payload, "ITR-2", "2026-27")
    assert val.schema_compliance_passed is True, val.issues


def test_sec_80gga_pgbp_blocker_and_cash_cap():
    ded = DeductionsDetail(
        sec_80gga_entries=[
            {"donee_name": "Science Inst", "donee_pan": "AABCS1001K", "amount_cash": 3000, "amount_other_mode": 40000, "clause": "80GGA(2)(a)"}
        ]
    )
    inc_sal = IncomeHeadDetails(income_salaries=800000.0)
    res_sal = TaxCalculator.compute_old_regime(inc_sal, ded, assessment_year="2026-27")
    # Cash 3,000 (>2,000) disallowed, 40,000 allowed
    assert res_sal.deduction_80gga_eligible == 40000.0

    inc_biz = IncomeHeadDetails(income_pgbp=800000.0)
    res_biz = TaxCalculator.compute_old_regime(inc_biz, ded, assessment_year="2026-27")
    # Ineligible when PGBP income exists
    assert res_biz.deduction_80gga_eligible == 0.0


def test_vda_115bbh_no_loss_setoff_and_draft04_schedule_vda():
    inc = IncomeHeadDetails(
        income_salaries=400000.0,
        vda_transactions=[
            {"asset_name": "BTC", "date_of_acquisition": "2024-05-01", "date_of_transfer": "2025-11-10", "acquisition_cost": 100000.0, "sale_consideration": 250000.0, "tds_194s": 2500.0},
            {"asset_name": "ETH", "date_of_acquisition": "2025-01-01", "date_of_transfer": "2025-12-01", "acquisition_cost": 120000.0, "sale_consideration": 70000.0, "tds_194s": 700.0},
        ],
    )
    cmp = TaxCalculator.compare_and_optimize("ABCDE1234F", "Crypto Trader", inc, assessment_year="2026-27")
    # Positive gain on BTC (1,50,000) taxed @ 30% = 45,000; ETH loss (50,000) CANNOT offset BTC gain!
    # 87A rebate MUST NOT offset 115BBH 30% VDA tax (45,000 preserved in full).
    for reg in (cmp.new_regime, cmp.old_regime):
        assert reg.vda_taxable_income == 150000.0
        assert reg.vda_disallowed_loss == 50000.0
        assert reg.vda_tax_115bbh == 45000.0
        assert reg.tax_after_rebate == 45000.0

    calc_vda = cmp.model_dump(mode="json")
    calc_vda["recommended_regime"] = "NEW_REGIME_115BAC"
    calc_vda["income_summary"] = {"salary": 400000.0}
    payload = OfficialCBDTPayloadBuilder.build_official_json(
        {**_KYC_CLIENT, "name": "Crypto Trader", "dob_or_doi": "1990-01-01"},
        calc_vda,
        {"vda_transactions": inc.vda_transactions},
        "2026-27",
        "ITR-2",
    )
    assert payload["ITR"]["ITR2"]["ScheduleVDA"]["TotIncCapGain"] == 150000
    val = OfficialSchemaValidator.validate_official_payload(payload, "ITR-2", "2026-27")
    assert val.schema_compliance_passed is True, val.issues


def test_sec_115ad_and_itr3_manufacturing_account_draft04():
    inc = IncomeHeadDetails(
        income_pgbp=1500000.0,
        gross_turnover=8000000.0,
        manufacturing_account={
            "opening_raw_material": 200000.0,
            "opening_wip": 50000.0,
            "purchases": 3500000.0,
            "direct_wages": 600000.0,
            "power_and_fuel": 150000.0,
            "factory_rent": 180000.0,
            "closing_raw_material": 300000.0,
            "closing_wip": 80000.0,
        },
        sec_115ad_details={
            "interest_dividend_income": 100000.0,
            "stcg_111a": 50000.0,
            "stcg_other": 40000.0,
            "ltcg_112a": 225000.0,
            "ltcg_112a_sale": 500000.0,
            "ltcg_112a_cost": 275000.0,
            "ltcg_112": 80000.0,
        },
    )
    cmp = TaxCalculator.compare_and_optimize("ABCDE1234F", "Mfg Trader", inc, assessment_year="2026-27")
    mfg = cmp.new_regime.itr3_business_summary["manufacturing_account"]
    # 2.5L + 35L + 7.5L + 1.8L - 3.8L = 43.0L
    assert mfg["cost_of_goods_produced"] == 4300000.0
    # 115AD tax: 20k (int/div 20%) + 10k (111A 20%) + 12k (stcg other 30%) + 12.5k ((225k-125k)*12.5%) + 10k (80k*12.5%) = 64,500
    assert cmp.new_regime.sec_115ad_tax == 64500.0

    calc_3 = cmp.model_dump(mode="json")
    calc_3["recommended_regime"] = "NEW_REGIME_115BAC"
    calc_3["income_summary"] = {"pgbp": 1500000.0, "gross_turnover": 8000000.0}
    payload = OfficialCBDTPayloadBuilder.build_official_json(
        {**_KYC_CLIENT, "name": "Mfg Trader", "dob_or_doi": "1982-03-15"},
        calc_3,
        {"sec_115ad_details": inc.sec_115ad_details, "manufacturing_account": inc.manufacturing_account},
        "2026-27",
        "ITR-3",
    )
    assert payload["ITR"]["ITR3"]["ManufacturingAccount"]["CostOfGoodsPrdcd"] == 4300000
    assert payload["ITR"]["ITR3"]["Schedule115AD"]["Balance115AD"] == 225000
    val = OfficialSchemaValidator.validate_official_payload(payload, "ITR-3", "2026-27")
    assert val.schema_compliance_passed is True, val.issues


def test_phase11_vda_csv_and_80g_parsers():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "vda_trades.csv"
        p.write_text(
            "asset,date_of_acquisition,date_of_transfer,acquisition_cost,sale_consideration,tds_194s\n"
            "BTC,2024-06-01,2025-10-15,50000,120000,1200\n"
            "SOL,2025-01-10,2025-11-20,30000,20000,200\n",
            encoding="utf-8",
        )
        res = parse_vda_crypto_file(str(p), "vda_trades.csv", ".csv")
        ed = res["extracted_data"]
        assert ed["vda_taxable_income"] == 70000.0
        assert ed["vda_disallowed_loss"] == 10000.0
        assert ed["vda_tax_115bbh"] == 21000.0
        assert ed["tds_194s"] == 1400.0

        r80 = Path(td) / "donation_80g.csv"
        r80.write_text(
            "Donee Name: Seva Foundation Trust\nDonee PAN: AABTS1234E\nReceipt No: REC-99\nDonation Amount: Rs. 5,000\nPayment Mode: Cash\n80G Reg No: URN123456\n",
            encoding="utf-8",
        )
        res80 = parse_donation_80g_receipt(str(r80), "donation_80g.csv", ".csv")
        assert res80["extracted_data"]["donee_pan"] == "AABTS1234E"
        assert res80["extracted_data"]["cash_disallowed_80g_5d"] is True
        assert res80["extracted_data"]["amount_cash"] == 5000.0
