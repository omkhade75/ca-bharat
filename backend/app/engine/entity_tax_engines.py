"""
Phase 11 Entity Taxation Engines (ITR-5 Firms/LLPs/AOPs, ITR-6 Companies, ITR-7 Trusts)
All rules derived deterministically from the Income-tax Act, 1961 (as amended through Finance Act, 2025).

Official CBDT Draft-04 JSON schemas for ITR-5, ITR-6, and ITR-7 are NOT bundled locally in
backend/app/schemas/official_cbdt/, so these engines produce full statutory tax computations,
schedule breakdowns, and CA-reviewable workpapers while marking portal JSON schema status honestly.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from ..models.tax_models import IncomeHeadDetails, TaxComputationResult, TaxRegimeEnum
from ..registry.statutory_versions import assert_statutory_period_supported, get_statutory_version


def _round_10(val: float) -> float:
    if val >= 0:
        return float(int((val + 5.0) // 10) * 10)
    return -float(int((abs(val) + 5.0) // 10) * 10)


def _flat_surcharge_with_marginal_relief(
    taxable_income: float,
    basic_tax: float,
    surcharge_tiers: List[Tuple[float, float]],
    tax_rate_for_excess: float,
) -> float:
    """
    Exact marginal relief for flat-rate entities (Firms/LLPs 12% @ 1 Cr; Companies 7%/12% @ 1 Cr / 10 Cr; Foreign 2%/5%).
    Tax + Surcharge at TI must not exceed (Tax on Threshold + Previous Surcharge) + (TI - Threshold).
    """
    if taxable_income <= 0 or basic_tax <= 0 or not surcharge_tiers:
        return 0.0
    applied_rate = 0.0
    crossed_threshold = 0.0
    prev_rate = 0.0
    for thresh, rate in sorted(surcharge_tiers, key=lambda x: x[0]):
        if taxable_income > thresh:
            prev_rate = applied_rate
            applied_rate = rate
            crossed_threshold = thresh
    if applied_rate <= 0.0:
        return 0.0

    raw_surcharge = round(basic_tax * applied_rate, 2)
    total_with_raw = basic_tax + raw_surcharge

    # Base tax at threshold (proportionate approximation + exact flat excess check)
    excess_income = taxable_income - crossed_threshold
    # Tax at threshold = (total basic tax - incremental tax on excess slab/flat income)
    tax_at_thresh = max(0.0, basic_tax - (excess_income * tax_rate_for_excess))
    cap_at_thresh = tax_at_thresh * (1.0 + prev_rate) + excess_income
    if total_with_raw > cap_at_thresh:
        return round(max(0.0, cap_at_thresh - basic_tax), 2)
    return raw_surcharge


def compute_itr5_firm_llp_aop_tax(
    *,
    entity_type: str,
    income: IncomeHeadDetails,
    assessment_year: str = "2026-27",
    prepaid_tax: float = 0.0,
    advance_tax: float = 0.0,
    self_assessment_tax: float = 0.0,
    deductions_vi_a_profit_linked: float = 0.0,
    deduction_35ad: float = 0.0,
    deduction_10aa: float = 0.0,
    amt_credit_bf_115jd: float = 0.0,
) -> TaxComputationResult:
    """
    Computes ITR-5 statutory tax for Partnership Firms, LLPs, AOPs, BOIs, and AJPs:
    - Enforces Sec 44AD(6) / 44ADA(1) LLP presumptive exclusion
    - Computes Book Profit & Sec 40(b)(iv) interest <= 12% and Sec 40(b)(v) tiered remuneration ceiling
      (AY 2024-25: 90%/1.5L on first 3L; AY 2025-26/2026-27: 90%/3L on first 6L, 60% on balance)
    - Computes Normal Tax (30% + 12% surcharge > 1 Cr w/ marginal relief + 4% cess)
    - Computes AMT u/s 115JC (18.5% or 9% IFSC) & Sec 115JD credit carry-forward / set-off
    """
    law = assert_statutory_period_supported(assessment_year)
    norm_ay = law.assessment_year
    ent_up = str(entity_type or "PARTNERSHIP_FIRM").upper().strip()
    ent = dict(income.entity_inputs or {})

    # 1. Presumptive LLP restriction check
    warnings: List[str] = []
    blockers: List[str] = []
    if ent_up == "LLP" and str(income.presumptive_election or "").upper() in ("44AD", "44ADA"):
        blockers.append(f"LLPs are statutorily excluded from Section {income.presumptive_election} presumptive taxation u/s 44AD(6)/44ADA(1).")

    # 2. PGBP Book Profit & Section 40(b) Partner Interest / Remuneration
    partners = list(ent.get("partners") or [])
    raw_pgbp = float(income.income_pgbp or 0.0)
    int_rate_pct = float(ent.get("interest_rate_pct") if ent.get("interest_rate_pct") is not None else 12.0)
    actual_int_paid = float(
        ent.get("total_partner_interest")
        if ent.get("total_partner_interest") is not None
        else sum(float(p.get("interest_paid") or 0.0) for p in partners)
    )
    deed_authorizes_int = bool(ent.get("deed_authorizes_interest", True))
    if not deed_authorizes_int:
        allowable_int = 0.0
    elif int_rate_pct > 12.0 and actual_int_paid > 0:
        allowable_int = round(actual_int_paid * (12.0 / int_rate_pct), 2)
        warnings.append(f"Partner interest @ {int_rate_pct}% exceeds Sec 40(b)(iv) 12% limit; excess disallowed.")
    else:
        allowable_int = round(max(0.0, actual_int_paid), 2)
    disallowed_int = round(max(0.0, actual_int_paid - allowable_int), 2)

    actual_rem_paid = float(
        ent.get("total_partner_remuneration")
        if ent.get("total_partner_remuneration") is not None
        else sum(float(p.get("remuneration_paid") or 0.0) for p in partners if p.get("is_working_partner", True))
    )
    deed_authorizes_rem = bool(ent.get("deed_authorizes_remuneration", True))
    # Explicit book_profit u/s 40(b) when provided, else PGBP + disallowed excess interest (assumes remuneration not already deducted unless flagged)
    rem_already_debited = bool(ent.get("remuneration_already_debited", False))
    int_already_debited = bool(ent.get("interest_already_debited", False))
    if ent.get("book_profit_40b") is not None:
        book_profit_40b = float(ent["book_profit_40b"])
    else:
        bp_base = raw_pgbp + (actual_rem_paid if rem_already_debited else 0.0) - (allowable_int if not int_already_debited else -disallowed_int)
        book_profit_40b = round(bp_base, 2)

    # Sec 40(b)(v) tiered ceiling by AY (Finance (No. 2) Act 2024 doubled limits from AY 2025-26)
    first_tier_cap = 300000.0 if norm_ay == "2024-25" else 600000.0
    min_loss_floor = 150000.0 if norm_ay == "2024-25" else 300000.0
    if book_profit_40b <= 0:
        max_rem_40b = min_loss_floor
    else:
        tier1 = min(book_profit_40b, first_tier_cap)
        tier2 = max(0.0, book_profit_40b - first_tier_cap)
        max_rem_40b = round(max(min_loss_floor, tier1 * 0.90) + tier2 * 0.60, 2)

    allowable_rem = round(min(max(0.0, actual_rem_paid), max_rem_40b), 2) if deed_authorizes_rem else 0.0
    disallowed_rem = round(max(0.0, actual_rem_paid - allowable_rem), 2)

    if ent_up in ("AOP", "BOI", "AJP"):
        # Sec 40(ba) disallows salary/interest paid to members of AOP/BOI completely
        allowable_int = 0.0
        allowable_rem = 0.0
        net_pgbp = round(raw_pgbp + (actual_int_paid if int_already_debited else 0.0) + (actual_rem_paid if rem_already_debited else 0.0), 2)
    else:
        net_pgbp = round(book_profit_40b - allowable_rem, 2)

    # 3. Aggregate GTI across heads (Firm/LLP has no Salary head)
    eff_hp = float(income.income_house_property or 0.0)
    eff_cg = max(0.0, float(income.total_capital_gains or 0.0))
    eff_os = max(
        0.0,
        float(income.total_other_sources or 0.0),
        float(income.savings_interest + income.fd_interest + income.dividend_income + income.other_sources_misc),
    )
    from .tax_calculator import TaxCalculator
    vda_res = TaxCalculator.evaluate_vda_115bbh(income)
    gross_income = round(max(0.0, net_pgbp) + eff_hp + eff_cg + eff_os + vda_res["taxable_vda_income"], 2)
    tot_ded_via = round(max(0.0, float(deductions_vi_a_profit_linked or 0.0)) + max(0.0, float(deduction_10aa or 0.0)), 2)
    taxable_income = _round_10(max(0.0, gross_income - tot_ded_via))

    # 4. Compute Special Rate CG & VDA + Flat 30% Normal Tax (or AOP 167B check)
    spec_cg_tot, spec_cg_tax = TaxCalculator._compute_special_cg_tax(income, norm_ay)
    special_tot = round(spec_cg_tot + vda_res["taxable_vda_income"], 2)
    special_tax = round(spec_cg_tax + vda_res["vda_tax_115bbh_30pct"], 2)
    normal_taxable = max(0.0, taxable_income - special_tot)

    aop_mode = str(ent.get("aop_167b_mode") or ("INDETERMINATE_MMR" if ent_up in ("AOP", "BOI", "AJP") else "FIRM_FLAT_30")).upper()
    if ent_up in ("AOP", "BOI", "AJP") and aop_mode == "SLAB_DETERMINATE":
        normal_basic_tax, slab_trace = TaxCalculator.calculate_basic_tax_slabs_with_trace(normal_taxable, law.new_regime_slabs)
        nominal_rate = 0.30
    else:
        normal_basic_tax = round(normal_taxable * 0.30, 2)
        slab_trace = [{"slab_min": 0, "slab_max": "Flat 30%", "rate": 0.30, "taxable_amount": normal_taxable, "tax_amount": normal_basic_tax}]
        nominal_rate = 0.30

    basic_tax = round(normal_basic_tax + special_tax, 2)
    surcharge = _flat_surcharge_with_marginal_relief(
        taxable_income=taxable_income,
        basic_tax=basic_tax,
        surcharge_tiers=[(10000000.0, 0.12)],
        tax_rate_for_excess=nominal_rate,
    )
    cess = round((basic_tax + surcharge) * law.cess_rate, 2)
    normal_total_tax = round(basic_tax + surcharge + cess, 2)

    # 5. AMT u/s 115JC (18.5%, 9% for IFSC) on Adjusted Total Income
    amt_rate = 0.09 if ent.get("is_ifsc_unit") else 0.185
    ati = _round_10(max(0.0, taxable_income + tot_ded_via + max(0.0, float(deduction_35ad or 0.0))))
    amt_triggered = False
    if ent_up in ("PARTNERSHIP_FIRM", "LLP"):
        amt_triggered = (tot_ded_via + float(deduction_35ad or 0.0)) > 0.0
    else:
        amt_triggered = (tot_ded_via + float(deduction_35ad or 0.0)) > 0.0 and ati > 2000000.0

    amt_basic = round(ati * amt_rate, 2) if amt_triggered else 0.0
    amt_sur = _flat_surcharge_with_marginal_relief(ati, amt_basic, [(10000000.0, 0.12)], amt_rate) if amt_triggered else 0.0
    amt_cess = round((amt_basic + amt_sur) * law.cess_rate, 2) if amt_triggered else 0.0
    amt_total_tax = round(amt_basic + amt_sur + amt_cess, 2)

    amt_credit_used = 0.0
    amt_credit_cf = float(amt_credit_bf_115jd or 0.0)
    if amt_triggered and amt_total_tax > normal_total_tax:
        gross_liability = amt_total_tax
        amt_credit_cf = round(amt_credit_cf + (amt_total_tax - normal_total_tax), 2)
    else:
        if normal_total_tax > amt_total_tax and amt_credit_cf > 0:
            amt_credit_used = min(amt_credit_cf, round(normal_total_tax - amt_total_tax, 2))
            amt_credit_cf = round(amt_credit_cf - amt_credit_used, 2)
        gross_liability = round(normal_total_tax - amt_credit_used, 2)

    rounded_liab = round(gross_liability)
    total_prepaid = round(prepaid_tax + advance_tax + self_assessment_tax, 2)
    net_bal = _round_10(rounded_liab - total_prepaid)

    # Partner split table
    partner_schedule = []
    divisible_profit = max(0.0, round(book_profit_40b - allowable_rem - gross_liability, 2))
    for p in partners:
        share_pct = float(p.get("profit_share_pct") or 0.0)
        partner_schedule.append({
            "partner_name": p.get("partner_name"),
            "partner_pan": p.get("partner_pan"),
            "profit_share_pct": share_pct,
            "exempt_profit_share_10_2a": round(divisible_profit * share_pct / 100.0, 2),
            "remuneration_paid": float(p.get("remuneration_paid") or 0.0),
            "interest_paid": float(p.get("interest_paid") or 0.0),
        })

    return TaxComputationResult(
        regime=TaxRegimeEnum.OLD_REGIME,
        assessment_year=assessment_year,
        statutory_version_id=law.statutory_version_id,
        gross_total_income=gross_income,
        total_deductions=tot_ded_via,
        total_taxable_income=taxable_income,
        basic_tax=basic_tax,
        rebate_87a=0.0,
        tax_after_rebate=basic_tax,
        surcharge=surcharge,
        health_and_education_cess=cess,
        total_tax_liability=float(rounded_liab),
        tax_before_rounding=gross_liability,
        rounded_base_tax_liability=float(rounded_liab),
        base_tax_payable_before_interest_fees=float(_round_10(max(0.0, rounded_liab - total_prepaid))),
        tds_tcs_credit=prepaid_tax,
        advance_tax_paid=advance_tax,
        self_assessment_tax_paid=self_assessment_tax,
        total_prepaid_tax=total_prepaid,
        net_tax_payable_or_refund=float(net_bal),
        effective_tax_rate=round((rounded_liab / gross_income * 100.0), 2) if gross_income > 0 else 0.0,
        is_refund=net_bal < 0,
        refund_amount=abs(net_bal) if net_bal < 0 else 0.0,
        tax_due_amount=net_bal if net_bal >= 0 else 0.0,
        slab_trace=slab_trace,
        special_rate_income_tax=special_tax,
        vda_taxable_income=vda_res["taxable_vda_income"],
        vda_tax_115bbh=vda_res["vda_tax_115bbh_30pct"],
        vda_disallowed_loss=vda_res["disallowed_loss"],
        amt_115jc_tax=amt_total_tax,
        amt_115jc_applicable=amt_triggered and (amt_total_tax > normal_total_tax),
        amt_credit_carried_forward_115jd=amt_credit_cf,
        entity_tax_details={
            "itr_form": "ITR-5",
            "entity_type": ent_up,
            "aop_167b_mode": aop_mode if ent_up in ("AOP", "BOI", "AJP") else None,
            "sec_40b": {
                "book_profit_40b": book_profit_40b,
                "first_tier_cap": first_tier_cap,
                "max_remuneration_40b": max_rem_40b,
                "actual_remuneration_paid": actual_rem_paid,
                "allowable_remuneration": allowable_rem,
                "disallowed_remuneration": disallowed_rem,
                "actual_partner_interest": actual_int_paid,
                "allowable_partner_interest": allowable_int,
                "disallowed_partner_interest": disallowed_int,
            },
            "amt_115jc": {
                "adjusted_total_income": ati,
                "amt_rate": amt_rate,
                "amt_tax_liability": amt_total_tax,
                "normal_tax_liability": normal_total_tax,
                "amt_credit_utilized_115jd": amt_credit_used,
                "amt_credit_cf_115jd": amt_credit_cf,
            },
            "partner_schedule": partner_schedule,
            "warnings": warnings,
            "blockers": blockers,
            "official_cbdt_schema_bundled": False,
        },
    )


def compute_itr6_corporate_tax(
    *,
    income: IncomeHeadDetails,
    assessment_year: str = "2026-27",
    corporate_regime: str = "115BAA",  # 115BAA | 115BAB | NORMAL_DOMESTIC | FOREIGN
    gross_turnover_prior_2yr: float = 0.0,
    book_profit_115jb: Optional[float] = None,
    mat_credit_bf_115jaa: float = 0.0,
    prepaid_tax: float = 0.0,
    advance_tax: float = 0.0,
    self_assessment_tax: float = 0.0,
    deduction_80jjiaa_or_80m: float = 0.0,
) -> TaxComputationResult:
    """
    Computes ITR-6 Corporate Tax — NEVER applies individual taxpayer slabs.
    Supports:
    - Sec 115BAA (22% + 10% mandatory surcharge + 4% cess = 25.168%; MAT u/s 115JB waived; 32(1)(iia) disallowed)
    - Sec 115BAB (15% + 10% mandatory surcharge + 4% cess = 17.16%; MAT waived)
    - Normal Domestic (25% if gross turnover <= Rs 400 Cr in prior specified FY else 30%; 7%/12% surcharge w/ MR)
    - Foreign Company (35% AY 2025-26/2026-27 per Finance (No. 2) Act 2024 vs 40% AY 2024-25; 2%/5% surcharge w/ MR)
    - MAT u/s 115JB (15% of Adjusted Book Profit) + Sec 115JAA MAT credit carry-forward / utilization
    """
    law = assert_statutory_period_supported(assessment_year)
    norm_ay = law.assessment_year
    reg_up = str(corporate_regime or "115BAA").upper().strip()
    ent = dict(income.entity_inputs or {})

    # 1. Depreciation disallowance check for 115BAA / 115BAB (additional dep u/s 32(1)(iia) blocked)
    from .tax_calculator import TaxCalculator
    is_new_like = reg_up in ("115BAA", "115BAB")
    itr3_eval = TaxCalculator.evaluate_itr3_business_and_depreciation(income, is_new_regime=is_new_like, assessment_year=norm_ay)
    eff_pgbp = itr3_eval["adjusted_pgbp_profit"] if (income.depreciation_blocks or income.business_adjustments_oi) else float(income.income_pgbp or 0.0)
    vda_res = TaxCalculator.evaluate_vda_115bbh(income)
    eff_os = max(
        0.0,
        float(income.total_other_sources or 0.0),
        float(income.savings_interest + income.fd_interest + income.dividend_income + income.other_sources_misc),
    )
    eff_cg = max(0.0, float(income.total_capital_gains or 0.0))
    gross_income = round(eff_pgbp + float(income.income_house_property or 0.0) + eff_cg + eff_os + vda_res["taxable_vda_income"], 2)

    # Under 115BAA/115BAB only Sec 80JJAA / Sec 80M inter-corporate dividend deductions are permitted
    ded_val = round(max(0.0, float(deduction_80jjiaa_or_80m or 0.0)), 2)
    taxable_income = _round_10(max(0.0, gross_income - ded_val))

    spec_cg_tot, spec_cg_tax = TaxCalculator._compute_special_cg_tax(income, norm_ay)
    special_tot = round(spec_cg_tot + vda_res["taxable_vda_income"], 2)
    special_tax = round(spec_cg_tax + vda_res["vda_tax_115bbh_30pct"], 2)
    normal_taxable = max(0.0, taxable_income - special_tot)

    # 2. Corporate Tax Rate & Surcharge Table
    if reg_up == "115BAA":
        corp_rate = 0.22
        normal_basic_tax = round(normal_taxable * corp_rate, 2)
        basic_tax = round(normal_basic_tax + special_tax, 2)
        surcharge = round(basic_tax * 0.10, 2)  # Flat 10% mandatory surcharge u/s 115BAA (zero threshold)
        mat_applicable = False
    elif reg_up == "115BAB":
        corp_rate = 0.15
        non_mfg_income = round(float(income.income_house_property or 0.0) + eff_os, 2)
        mfg_income = max(0.0, normal_taxable - non_mfg_income)
        normal_basic_tax = round(mfg_income * 0.15 + non_mfg_income * 0.22, 2)
        basic_tax = round(normal_basic_tax + special_tax, 2)
        surcharge = round(basic_tax * 0.10, 2)  # Flat 10% mandatory surcharge u/s 115BAB
        mat_applicable = False
    elif reg_up == "FOREIGN":
        corp_rate = 0.35 if norm_ay in ("2025-26", "2026-27") else 0.40
        normal_basic_tax = round(normal_taxable * corp_rate, 2)
        basic_tax = round(normal_basic_tax + special_tax, 2)
        surcharge = _flat_surcharge_with_marginal_relief(
            taxable_income, basic_tax, [(10000000.0, 0.02), (100000000.0, 0.05)], corp_rate
        )
        mat_applicable = book_profit_115jb is not None and not bool(ent.get("foreign_no_pe_115jb_exempt", False))
    else:
        reg_up = "NORMAL_DOMESTIC"
        corp_rate = 0.25 if (gross_turnover_prior_2yr <= 4000000000.0) else 0.30
        normal_basic_tax = round(normal_taxable * corp_rate, 2)
        basic_tax = round(normal_basic_tax + special_tax, 2)
        surcharge = _flat_surcharge_with_marginal_relief(
            taxable_income, basic_tax, [(10000000.0, 0.07), (100000000.0, 0.12)], corp_rate
        )
        mat_applicable = book_profit_115jb is not None and float(book_profit_115jb or 0.0) > 0.0

    cess = round((basic_tax + surcharge) * law.cess_rate, 2)
    normal_corp_tax = round(basic_tax + surcharge + cess, 2)

    # 3. MAT u/s 115JB (15% of Book Profit + Surcharge + 4% Cess; waived under 115BAA/115BAB)
    bp_val = round(max(0.0, float(book_profit_115jb or 0.0)), 2) if mat_applicable else 0.0
    mat_rate = 0.09 if ent.get("is_ifsc_unit") else 0.15
    mat_basic = round(bp_val * mat_rate, 2) if mat_applicable else 0.0
    if mat_applicable:
        mat_tiers = [(10000000.0, 0.02), (100000000.0, 0.05)] if reg_up == "FOREIGN" else [(10000000.0, 0.07), (100000000.0, 0.12)]
        mat_sur = _flat_surcharge_with_marginal_relief(bp_val, mat_basic, mat_tiers, mat_rate)
    else:
        mat_sur = 0.0
    mat_cess = round((mat_basic + mat_sur) * law.cess_rate, 2) if mat_applicable else 0.0
    mat_total_tax = round(mat_basic + mat_sur + mat_cess, 2)

    # MAT Credit u/s 115JAA (cannot be utilized after opting into 115BAA/115BAB per CBDT Circular 29/2019!)
    mat_credit_used = 0.0
    mat_credit_cf = 0.0 if reg_up in ("115BAA", "115BAB") else float(mat_credit_bf_115jaa or 0.0)
    if mat_applicable and mat_total_tax > normal_corp_tax:
        final_liab_exact = mat_total_tax
        mat_credit_cf = round(mat_credit_cf + (mat_total_tax - normal_corp_tax), 2)
        mat_triggered = True
    else:
        mat_triggered = False
        if normal_corp_tax > mat_total_tax and mat_credit_cf > 0 and reg_up not in ("115BAA", "115BAB"):
            mat_credit_used = min(mat_credit_cf, round(normal_corp_tax - mat_total_tax, 2))
            mat_credit_cf = round(mat_credit_cf - mat_credit_used, 2)
        final_liab_exact = round(normal_corp_tax - mat_credit_used, 2)

    rounded_liab = round(final_liab_exact)
    total_prepaid = round(prepaid_tax + advance_tax + self_assessment_tax, 2)
    net_bal = _round_10(rounded_liab - total_prepaid)

    blockers = []
    if mat_applicable and not ent.get("form_29b_udin"):
        blockers.append("MAT u/s 115JB is applicable; CA Form 29B report & UDIN verification required before filing finalization.")

    return TaxComputationResult(
        regime=TaxRegimeEnum.OLD_REGIME if reg_up in ("NORMAL_DOMESTIC", "FOREIGN") else TaxRegimeEnum.NEW_REGIME_115BAC,
        assessment_year=assessment_year,
        statutory_version_id=law.statutory_version_id,
        gross_total_income=gross_income,
        total_deductions=ded_val,
        total_taxable_income=taxable_income,
        basic_tax=basic_tax,
        rebate_87a=0.0,
        tax_after_rebate=basic_tax,
        surcharge=surcharge,
        health_and_education_cess=cess,
        total_tax_liability=float(rounded_liab),
        tax_before_rounding=final_liab_exact,
        rounded_base_tax_liability=float(rounded_liab),
        base_tax_payable_before_interest_fees=float(_round_10(max(0.0, rounded_liab - total_prepaid))),
        tds_tcs_credit=prepaid_tax,
        advance_tax_paid=advance_tax,
        self_assessment_tax_paid=self_assessment_tax,
        total_prepaid_tax=total_prepaid,
        net_tax_payable_or_refund=float(net_bal),
        effective_tax_rate=round((rounded_liab / gross_income * 100.0), 2) if gross_income > 0 else 0.0,
        is_refund=net_bal < 0,
        refund_amount=abs(net_bal) if net_bal < 0 else 0.0,
        tax_due_amount=net_bal if net_bal >= 0 else 0.0,
        slab_trace=[{"slab_min": 0, "slab_max": f"Corporate {reg_up}", "rate": corp_rate, "taxable_amount": normal_taxable, "tax_amount": normal_basic_tax}],
        special_rate_income_tax=special_tax,
        vda_taxable_income=vda_res["taxable_vda_income"],
        vda_tax_115bbh=vda_res["vda_tax_115bbh_30pct"],
        vda_disallowed_loss=vda_res["disallowed_loss"],
        amt_115jc_tax=mat_total_tax,
        amt_115jc_applicable=mat_triggered,
        amt_credit_carried_forward_115jd=mat_credit_cf,
        itr3_business_summary=itr3_eval,
        entity_tax_details={
            "itr_form": "ITR-6",
            "corporate_regime": reg_up,
            "corporate_base_rate": corp_rate,
            "gross_turnover_prior_2yr": gross_turnover_prior_2yr,
            "normal_corporate_tax": normal_corp_tax,
            "mat_115jb": {
                "applicable": mat_applicable,
                "book_profit_115jb": bp_val,
                "mat_rate": mat_rate,
                "mat_total_tax": mat_total_tax,
                "mat_triggered": mat_triggered,
                "mat_credit_utilized_115jaa": mat_credit_used,
                "mat_credit_cf_115jaa": mat_credit_cf,
                "form_29b_udin": ent.get("form_29b_udin"),
            },
            "blockers": blockers,
            "official_cbdt_schema_bundled": False,
        },
    )


def compute_itr7_trust_tax(
    *,
    trust_inputs: Dict[str, Any],
    assessment_year: str = "2026-27",
    prepaid_tax: float = 0.0,
    advance_tax: float = 0.0,
    self_assessment_tax: float = 0.0,
) -> TaxComputationResult:
    """
    Computes ITR-7 Trust / Charitable Institution Tax u/s 11, 12, 12AB, 10(23C), 115BBC & 115BBI.
    Strictly preserves finalization blockers for missing Sec 12AB/10(23C) registration, mandatory
    Form 10B/10BB audit report, Sec 13(1)(c)/(d) violations, or exit tax u/s 115TD.
    """
    law = assert_statutory_period_supported(assessment_year)
    t = dict(trust_inputs or {})
    reg_no = str(t.get("registration_number_12ab") or t.get("registration_number") or "").strip()
    reg_sec = str(t.get("registration_section") or "12AB").upper().strip()
    audit_form = str(t.get("audit_form_type") or "").upper().strip()
    audit_udin = str(t.get("audit_udin") or "").strip()

    gross_rec = max(0.0, float(t.get("gross_receipts") or 0.0))
    corpus = max(0.0, float(t.get("corpus_donations_11_1_d") or 0.0))
    corpus_11_5_ok = bool(t.get("corpus_invested_11_5_ok", True))
    anon_raw = max(0.0, float(t.get("anonymous_donations_115bbc") or 0.0))
    rev_app = max(0.0, float(t.get("revenue_application") or 0.0))
    cap_app = max(0.0, float(t.get("capital_application") or 0.0))
    form_9a = max(0.0, float(t.get("form_9a_deemed_application") or 0.0))
    form_10 = max(0.0, float(t.get("form_10_accumulation") or 0.0))
    specified_115bbi = max(0.0, float(t.get("specified_income_115bbi") or 0.0))

    blockers: List[str] = []
    warnings: List[str] = []
    if not reg_no:
        blockers.append("ITR-7 requires active Section 12AB / 10(23C) registration details before filing finalization.")
    if t.get("sec_13_violation_flagged") or t.get("sec_115td_exit_tax_triggered"):
        blockers.append("Section 13 forfeiture or Section 115TD accreted-income exit tax flagged; requires specialized CA determination.")

    # Sec 115BBC Anonymous Donations: taxable excess above max(1,00,000, 5% of total donations) @ 30%
    tot_donations_base = max(gross_rec, anon_raw)
    anon_exempt_cap = max(100000.0, round(tot_donations_base * 0.05, 2)) if anon_raw > 0 else 0.0
    anon_taxable_115bbc = max(0.0, round(anon_raw - anon_exempt_cap, 2))
    tax_115bbc = round(anon_taxable_115bbc * 0.30, 2)
    tax_115bbi = round(specified_115bbi * 0.30, 2)

    # Income available for Sec 11(1)(a) 85% / 15% test (excludes corpus if 11(5) compliant, excludes 115BBC/115BBI)
    corpus_exempt = corpus if corpus_11_5_ok else 0.0
    eligible_income = max(0.0, round(gross_rec - anon_taxable_115bbc - specified_115bbi, 2))
    if eligible_income > 250000.0 and not (audit_form in ("10B", "10BB") and audit_udin):
        blockers.append("Trust income before Sec 11/12 exemption exceeds ₹2,50,000; Form 10B / Form 10BB audit report & UDIN mandatory.")

    # Sec 11(1)(a): 15% unconditional accumulation
    accum_15pct = round(eligible_income * 0.15, 2)
    required_85pct = round(eligible_income - accum_15pct, 2)
    total_applied = round(rev_app + cap_app + form_9a + form_10, 2)
    shortfall_taxable = max(0.0, round(required_85pct - total_applied, 2))

    # Residual taxable income (shortfall + disallowed corpus if 11(5) failed)
    residual_slab_income = _round_10(shortfall_taxable + (corpus if not corpus_11_5_ok else 0.0))
    from .tax_calculator import TaxCalculator
    slab_tax, slab_trace = TaxCalculator.calculate_basic_tax_slabs_with_trace(residual_slab_income, law.old_regime_slabs) if reg_no else (round(residual_slab_income * 0.30, 2), [])
    basic_tax = round(slab_tax + tax_115bbc + tax_115bbi, 2)
    total_taxable_income = _round_10(residual_slab_income + anon_taxable_115bbc + specified_115bbi)
    cess = round(basic_tax * law.cess_rate, 2)
    rounded_liab = round(basic_tax + cess)

    total_prepaid = round(prepaid_tax + advance_tax + self_assessment_tax, 2)
    net_bal = _round_10(rounded_liab - total_prepaid)

    return TaxComputationResult(
        regime=TaxRegimeEnum.OLD_REGIME,
        assessment_year=assessment_year,
        statutory_version_id=law.statutory_version_id,
        gross_total_income=round(gross_rec + corpus, 2),
        total_deductions=round(corpus_exempt + accum_15pct + min(total_applied, required_85pct), 2),
        total_taxable_income=total_taxable_income,
        basic_tax=basic_tax,
        rebate_87a=0.0,
        tax_after_rebate=basic_tax,
        surcharge=0.0,
        health_and_education_cess=cess,
        total_tax_liability=float(rounded_liab),
        tax_before_rounding=round(basic_tax + cess, 2),
        rounded_base_tax_liability=float(rounded_liab),
        base_tax_payable_before_interest_fees=float(_round_10(max(0.0, rounded_liab - total_prepaid))),
        tds_tcs_credit=prepaid_tax,
        advance_tax_paid=advance_tax,
        self_assessment_tax_paid=self_assessment_tax,
        total_prepaid_tax=total_prepaid,
        net_tax_payable_or_refund=float(net_bal),
        effective_tax_rate=round((rounded_liab / max(1.0, gross_rec) * 100.0), 2) if gross_rec > 0 else 0.0,
        is_refund=net_bal < 0,
        refund_amount=abs(net_bal) if net_bal < 0 else 0.0,
        tax_due_amount=net_bal if net_bal >= 0 else 0.0,
        slab_trace=slab_trace,
        special_rate_income_tax=round(tax_115bbc + tax_115bbi, 2),
        entity_tax_details={
            "itr_form": "ITR-7",
            "registration_section": reg_sec,
            "registration_number": reg_no or None,
            "audit_form_type": audit_form or None,
            "audit_udin": audit_udin or None,
            "gross_receipts": gross_rec,
            "corpus_donations_11_1_d": corpus,
            "corpus_exempt": corpus_exempt,
            "eligible_income_for_application": eligible_income,
            "unconditional_15pct_accumulation": accum_15pct,
            "required_85pct_application": required_85pct,
            "revenue_application": rev_app,
            "capital_application": cap_app,
            "form_9a_deemed_application": form_9a,
            "form_10_accumulation": form_10,
            "total_applied_and_accumulated": total_applied,
            "shortfall_taxable": shortfall_taxable,
            "anonymous_donations_115bbc_taxable": anon_taxable_115bbc,
            "tax_115bbc_30pct": tax_115bbc,
            "specified_income_115bbi": specified_115bbi,
            "tax_115bbi_30pct": tax_115bbi,
            "warnings": warnings,
            "blockers": blockers,
            "official_cbdt_schema_bundled": False,
        },
    )
