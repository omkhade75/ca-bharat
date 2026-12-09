"""Phase 11 Targeted Verification: ITR-5 (Firms/LLPs/AOPs), ITR-6 (Companies/MAT), ITR-7 (Trusts/12AB) & Parsers."""

import tempfile
from pathlib import Path

from app.engine.tax_calculator import TaxCalculator
from app.models.tax_models import IncomeHeadDetails
from app.parsers.phase11_entity_parsers import (
    parse_corporate_mat_29b,
    parse_partnership_deed_or_remuneration,
    parse_trust_10b_10bb_or_receipt,
)


def test_itr5_firm_sec40b_ay_split_and_llp_115jc_amt():
    # 1. Sec 40(b) AY 2024-25 vs AY 2026-27 (Finance (No. 2) Act 2024 doubled first tier from 3L to 6L)
    inc = IncomeHeadDetails(
        income_pgbp=1000000.0,
        entity_inputs={
            "book_profit_40b": 1000000.0,
            "total_partner_remuneration": 750000.0,
            "interest_rate_pct": 15.0,
            "total_partner_interest": 150000.0,
            "partners": [
                {"partner_name": "A", "partner_pan": "ABCPA1111A", "profit_share_pct": 50.0, "is_working_partner": True, "remuneration_paid": 400000.0, "interest_paid": 75000.0},
                {"partner_name": "B", "partner_pan": "ABCPB2222B", "profit_share_pct": 50.0, "is_working_partner": True, "remuneration_paid": 350000.0, "interest_paid": 75000.0},
            ],
        },
    )
    res_26 = TaxCalculator.compute_firm_llp_tax(entity_type="PARTNERSHIP_FIRM", income=inc, assessment_year="2026-27")
    s40b_26 = res_26.entity_tax_details["sec_40b"]
    assert s40b_26["max_remuneration_40b"] == 780000.0
    assert s40b_26["allowable_remuneration"] == 750000.0
    assert s40b_26["disallowed_remuneration"] == 0.0
    assert s40b_26["allowable_partner_interest"] == 120000.0
    assert s40b_26["disallowed_partner_interest"] == 30000.0
    # Taxable income = 10,00,000 - 7,50,000 = 2,50,000 -> 30% = 75,000 + 4% = 78,000
    assert res_26.total_taxable_income == 250000.0
    assert res_26.total_tax_liability == 78000.0

    res_24 = TaxCalculator.compute_firm_llp_tax(entity_type="PARTNERSHIP_FIRM", income=inc, assessment_year="2024-25")
    assert res_24.entity_tax_details["sec_40b"]["max_remuneration_40b"] == 690000.0
    assert res_24.entity_tax_details["sec_40b"]["allowable_remuneration"] == 690000.0
    assert res_24.entity_tax_details["sec_40b"]["disallowed_remuneration"] == 60000.0

    # 2. LLP Sec 115JC AMT + LLP presumptive exclusion check
    inc_llp = IncomeHeadDetails(
        income_pgbp=2000000.0,
        presumptive_election="44AD",
        entity_inputs={"book_profit_40b": 2000000.0, "total_partner_remuneration": 0.0},
    )
    res_llp = TaxCalculator.compute_firm_llp_tax(
        entity_type="LLP",
        income=inc_llp,
        assessment_year="2026-27",
        deduction_10aa=800000.0,
    )
    # LLP blocked from 44AD
    assert any("44AD" in b for b in res_llp.entity_tax_details["blockers"])
    # Normal: 12L * 30% * 1.04 = 3,74,400; AMT: 20L * 18.5% * 1.04 = 3,84,800 -> AMT triggers + Rs 10,400 credit
    assert res_llp.amt_115jc_applicable is True
    assert res_llp.total_tax_liability == 384800.0
    assert res_llp.amt_credit_carried_forward_115jd == 10400.0

    # 3. AOP member salary disallowed u/s 40(ba)
    inc_aop = IncomeHeadDetails(
        income_pgbp=500000.0,
        entity_inputs={"total_partner_remuneration": 200000.0, "remuneration_already_debited": True, "interest_already_debited": True, "total_partner_interest": 50000.0},
    )
    res_aop = TaxCalculator.compute_firm_llp_tax(entity_type="AOP", income=inc_aop, assessment_year="2026-27")
    assert res_aop.total_taxable_income == 750000.0


def test_itr6_corporate_regimes_mat_and_marginal_relief():
    # 1. Sec 115BAA: 1 Cr income -> 22% + 10% mandatory surcharge + 4% cess = 25,16,800; MAT waived
    inc_baa = IncomeHeadDetails(income_pgbp=10000000.0)
    res_baa = TaxCalculator.compute_corporate_tax(
        income=inc_baa,
        assessment_year="2026-27",
        corporate_regime="115BAA",
        book_profit_115jb=30000000.0,
    )
    assert res_baa.basic_tax == 2200000.0
    assert res_baa.surcharge == 220000.0
    assert res_baa.total_tax_liability == 2516800.0
    assert res_baa.amt_115jc_applicable is False

    # 2. Sec 115BAB: 50L manufacturing profit -> 15% + 10% + 4% = 8,58,000
    inc_bab = IncomeHeadDetails(income_pgbp=5000000.0)
    res_bab = TaxCalculator.compute_corporate_tax(income=inc_bab, assessment_year="2026-27", corporate_regime="115BAB")
    assert res_bab.total_tax_liability == 858000.0

    # 3. Normal Domestic (<= 400 Cr turnover -> 25%) + MAT u/s 115JB trigger + 115JAA credit
    inc_norm = IncomeHeadDetails(income_pgbp=15000000.0, entity_inputs={"form_29b_udin": "25123456ABCDEF1234"})
    res_norm = TaxCalculator.compute_corporate_tax(
        income=inc_norm,
        assessment_year="2026-27",
        corporate_regime="NORMAL_DOMESTIC",
        gross_turnover_prior_2yr=250000000.0,
        book_profit_115jb=30000000.0,
    )
    # Normal = 1.5Cr*25% = 37.5L + 7% = 40.125L + 4% = 41,73,000
    # MAT = 3Cr*15% = 45L + 7% = 48.15L + 4% = 50,07,600
    assert res_norm.amt_115jc_applicable is True
    assert res_norm.total_tax_liability == 5007600.0
    assert res_norm.amt_credit_carried_forward_115jd == 834600.0

    # 4. Marginal Relief @ Rs 1,01,00,000 Normal Domestic 25% -> tax+surcharge capped at 25,00,000 + 1,00,000 = 26,00,000
    res_mr = TaxCalculator.compute_corporate_tax(
        income=IncomeHeadDetails(income_pgbp=10100000.0),
        assessment_year="2026-27",
        corporate_regime="NORMAL_DOMESTIC",
        gross_turnover_prior_2yr=100000000.0,
    )
    assert res_mr.basic_tax == 2525000.0
    assert res_mr.surcharge == 75000.0

    # 5. Foreign company rate change: 35% AY 2026-27 vs 40% AY 2024-25
    res_f26 = TaxCalculator.compute_corporate_tax(income=IncomeHeadDetails(income_pgbp=5000000.0), assessment_year="2026-27", corporate_regime="FOREIGN")
    res_f24 = TaxCalculator.compute_corporate_tax(income=IncomeHeadDetails(income_pgbp=5000000.0), assessment_year="2024-25", corporate_regime="FOREIGN")
    assert res_f26.entity_tax_details["corporate_base_rate"] == 0.35
    assert res_f24.entity_tax_details["corporate_base_rate"] == 0.40


def test_itr7_trust_exemptions_115bbc_and_audit_blockers():
    # 1. Fully compliant 12AB + Form 10B + Form 10 accumulation >= 85%
    res_ok = TaxCalculator.compute_trust_itr7_tax(
        trust_inputs={
            "registration_section": "12AB",
            "registration_number_12ab": "AAATT1234AE20214",
            "audit_form_type": "10B",
            "audit_udin": "26123456TrustUDIN1",
            "gross_receipts": 5000000.0,
            "corpus_donations_11_1_d": 1000000.0,
            "corpus_invested_11_5_ok": True,
            "revenue_application": 3000000.0,
            "capital_application": 800000.0,
            "form_10_accumulation": 500000.0,
        },
        assessment_year="2026-27",
    )
    assert res_ok.entity_tax_details["blockers"] == []
    assert res_ok.entity_tax_details["unconditional_15pct_accumulation"] == 750000.0
    assert res_ok.entity_tax_details["shortfall_taxable"] == 0.0
    assert res_ok.total_tax_liability == 0.0

    # 2. Sec 115BBC anonymous donations & missing Form 10B blocker
    res_anon = TaxCalculator.compute_trust_itr7_tax(
        trust_inputs={
            "registration_section": "12AB",
            "registration_number_12ab": "AAATT1234AE20214",
            "gross_receipts": 4000000.0,
            "anonymous_donations_115bbc": 500000.0,  # 5% of 40L = 2L exempt -> 3L @ 30% = 90,000
            "revenue_application": 3500000.0,
        },
        assessment_year="2026-27",
    )
    assert res_anon.entity_tax_details["anonymous_donations_115bbc_taxable"] == 300000.0
    assert res_anon.entity_tax_details["tax_115bbc_30pct"] == 90000.0
    assert any("10B" in b for b in res_anon.entity_tax_details["blockers"])


def test_phase11_entity_document_parsers():
    with tempfile.TemporaryDirectory() as td:
        p_deed = Path(td) / "partnership_deed.csv"
        p_deed.write_text(
            "PARTNERSHIP DEED & REMUNERATION SCHEDULE\n"
            "Firm PAN: AABFP1234C\n"
            "Interest on Capital Rate: 12%\n"
            "Ramesh Sharma ABCPA1111A 50% Remuneration Rs. 4,50,000 Interest Rs. 60,000\n"
            "Suresh Verma ABCPB2222B 50% Remuneration Rs. 4,50,000 Interest Rs. 60,000\n",
            encoding="utf-8",
        )
        r_firm = parse_partnership_deed_or_remuneration(str(p_deed), "partnership_deed.csv", ".csv")["extracted_data"]
        assert r_firm["firm_pan"] == "AABFP1234C"
        assert r_firm["total_partner_remuneration"] == 900000.0
        assert r_firm["sec_40b_interest_rate_exceeds_12pct"] is False

        p_mat = Path(td) / "form_29b.csv"
        p_mat.write_text(
            "FORM NO. 29B AUDIT REPORT u/s 115JB\n"
            "CIN: U72900MH2020PTC123456\n"
            "UDIN: 26123456MATUDIN123\n"
            "Profit Before Tax: Rs. 2,10,00,000\n"
            "Adjusted Book Profit u/s 115JB: Rs. 3,00,00,000\n"
            "MAT Credit u/s 115JAA: Rs. 4,50,000\n",
            encoding="utf-8",
        )
        r_mat = parse_corporate_mat_29b(str(p_mat), "form_29b.csv", ".csv")["extracted_data"]
        assert r_mat["cin"] == "U72900MH2020PTC123456"
        assert r_mat["mat_book_profit_115jb"] == 30000000.0
        assert r_mat["mat_base_tax_15pct"] == 4500000.0

        p_tr = Path(td) / "form_10b.csv"
        p_tr.write_text(
            "FORM NO. 10B AUDIT REPORT\n"
            "12AB Registration No: AAATT1234AE20214\n"
            "UDIN: 26123456TRSTUDIN12\n"
            "Gross Receipts: Rs. 50,00,000\n"
            "Corpus Donations u/s 11(1)(d): Rs. 10,00,000\n"
            "Revenue Application: Rs. 38,00,000\n",
            encoding="utf-8",
        )
        r_tr = parse_trust_10b_10bb_or_receipt(str(p_tr), "form_10b.csv", ".csv")["extracted_data"]
        assert r_tr["audit_form_type"] == "10B"
        assert r_tr["registration_number_12ab"] == "AAATT1234AE20214"
        assert r_tr["gross_receipts"] == 5000000.0
        assert r_tr["corpus_donations_11_1_d"] == 1000000.0


def test_itr5_itr6_itr7_end_to_end_deliverables_persistence():
    import json
    import uuid
    import os
    from app.db.session import SessionLocal
    from app.db.models import DBFirm, DBClientProfile, DBTaxCase, DBCanonicalTaxCase
    from app.services.itr_preparation_service import ITRPreparationService

    db = SessionLocal()
    try:
        firm_id = f"firm-{uuid.uuid4().hex[:8]}"
        db.add(DBFirm(id=firm_id, name="Phase 11 CA Firm"))
        db.commit()
        cases = [
            ("ITR-5", "PARTNERSHIP_FIRM", "ABCFM1111A", {"book_profit_40b": 1000000.0, "total_partner_remuneration": 600000.0}),
            ("ITR-6", "COMPANY", "AABCC2222B", {"corporate_regime": "115BAA", "book_profit_115jb": 2000000.0}),
            ("ITR-7", "TRUST", "AAATT3333C", {"registration_number_12ab": "AAATT3333CE20221", "audit_form_type": "10B", "audit_udin": "26111111TRUSTUDIN1", "gross_receipts": 2000000.0, "revenue_application": 1800000.0}),
        ]
        for form_c, legal_t, pan, ent_in in cases:
            cid = f"cli-{uuid.uuid4().hex[:8]}"
            case_id = f"case-{uuid.uuid4().hex[:8]}"
            cli = DBClientProfile(
                id=cid,
                firm_id=firm_id,
                pan=pan,
                name=f"Synthetic {form_c} Entity",
                legal_type=legal_t,
                category=legal_t,
                residential_status="RESIDENT",
            )
            tc = DBTaxCase(id=case_id, firm_id=firm_id, client_id=cid, client_pan=pan, assessment_year="2026-27")
            db.add(cli)
            db.add(tc)
            db.flush()
            canon = DBCanonicalTaxCase(
                id=f"canon-{uuid.uuid4().hex[:8]}",
                firm_id=firm_id,
                client_id=cid,
                client_pan=pan,
                case_id=case_id,
                tax_year="2026-27",
                canonical_payload_json=json.dumps({
                    "business_profession": {"net_pgbp_profit": 1000000.0, "gross_turnover": 5000000.0},
                    "entity_inputs": ent_in,
                }),
                snapshot_version=1,
                snapshot_hash="hash-" + form_c,
            )
            db.add(canon)
            db.commit()

            res = ITRPreparationService.generate_and_persist_preparation(
                db=db,
                firm_id=firm_id,
                client_id=cid,
                case_id=case_id,
                assessment_year="2026-27",
                target_form=form_c,
            )
            assert res["itr_form"] == form_c
            assert res["official_schema_verified"] is False
            assert res["can_mark_ready"] is False
            f_tok = form_c.replace("-", "")
            for kind in (f"{f_tok}_PREPARED_PDF", f"{f_tok}_FILING_WORKSHEET_EXCEL", f"{f_tok}_PREPARATION_JSON", f"{f_tok}_VALIDATION_REPORT_JSON", f"{f_tok}_CA_PREPARATION_REPORT"):
                assert kind in res["artifacts"]
                assert os.path.exists(res["artifacts"][kind]["storage_path"])
    finally:
        db.close()
